import json
import time

import pandas as pd
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from cryptography.fernet import Fernet
from backend.data import Invalid, read_table, read_sql_table
from backend.datasets import sample_study
from backend.experiments import population, plan_workflow
from backend.science import run_method
from backend.store import Base
from app import app
from manage import local_backup, restore
from test_platform import setup, post


def test_migration(tmp_path, monkeypatch):
    url = "sqlite:///" + (tmp_path / "migration.db").as_posix()
    monkeypatch.setenv("HA_DATABASE_URL", url)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_engine(url)
    assert set(Base.metadata.tables) <= set(inspect(engine).get_table_names())
    command.check(config)
    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()


def test_snapshot(client, tmp_path, monkeypatch):
    _, rid = setup(client)
    storage = app.extensions["workspace"]["root"]
    key = Fernet.generate_key()
    monkeypatch.setenv("HA_BACKUP_KEY", key.decode())
    local_backup(storage, tmp_path / "snapshot.zip")
    assert b"lead@example.test" not in (tmp_path / "snapshot.zip").read_bytes()
    recovered = tmp_path / "recovered"
    restore(tmp_path / "snapshot.zip", recovered)
    assert not (recovered / "storage.key").exists()
    assert (recovered / (rid + ".bin")).read_bytes() == (storage / (rid + ".bin")).read_bytes()


def test_fhir_and_sql(tmp_path, monkeypatch):
    sample = {
        "resourceType": "Bundle",
        "entry": [
            {"resource": {"resourceType": "Observation", "valueQuantity": {"value": 4, "unit": "mm"}}}
        ],
    }
    df = read_table("example.json", json.dumps(sample).encode())
    assert df["valueQuantity.value"].iloc[0] == 4
    url = "sqlite:///" + (tmp_path / "source.sqlite").as_posix()
    engine = create_engine(url)
    df.to_sql("observations", engine, index=False)
    engine.dispose()
    monkeypatch.setenv("HA_SOURCE_DATABASE", url)
    monkeypatch.setenv("HA_SOURCE_TABLES", "observations")
    assert read_sql_table("observations").equals(df)
    with pytest.raises(Invalid):
        read_sql_table("private")


def test_longitudinal_and_pairs():
    df = pd.DataFrame(
        dict(
            subject_id=[1, 1, 2, 2, 3, 3],
            time=["2020-01-01", "2020-01-11"] * 3,
            score=[2, 5, 4, 7, 6, 9],
            condition=["A", "B", "B", "A", "C", "A"],
        )
    )
    result = population(
        df, dict(indicator="Longitudinal change", subject="subject_id", field="score", time="time")
    )
    assert result["mean_change"] == 3 and result["median_days"] == 10
    result = population(
        df, dict(indicator="Disease co-occurrence", subject="subject_id", field="condition")
    )
    assert result["pairs"][0]["subjects"] == 2
    with pytest.raises(Invalid):
        population(df, dict(indicator="Incidence", cases="score", denominator="condition"))


def test_rates_and_capacity():
    rates = pd.DataFrame(dict(events=[1, 3], people=[100, 200], weight=[0.6, 0.4]))
    data = population(
        rates,
        dict(
            indicator="Standardized rate",
            cases="events",
            denominator="people",
            weight="weight",
            confirmed=True,
        ),
    )
    assert data["per_100000"] == pytest.approx(1200)
    events = pd.DataFrame(
        dict(admission_date=["2020-01-01", "2020-01-03"], discharge_date=["2020-01-04", "2020-01-05"])
    )
    result = population(
        events, dict(indicator="Capacity", beds=2, start="2020-01-02", end="2020-01-05")
    )
    assert result["bed_days_used"] == 4 and result["available_bed_days"] == 6
    r = population(sample_study(), dict(indicator="Event rates", field="event", row="site", value="1"))
    assert sum(v["records"] for v in r["groups"]) == 480


def test_strata_and_prediction_controls():
    study = sample_study()
    r = run_method(study, dict(method="Pearson", target="age", predictors=["visits"], stratify="site"))
    assert len(r["strata"]) == 4 and all(v["holm_p"] >= v["p_value"] for v in r["strata"])
    with pytest.raises(Invalid):
        plan_workflow(
            study,
            dict(
                stages=["Clean", "Analysis"],
                steps=[dict(column="age", method="standardize")],
                analysis=dict(method="Binary classification", target="event", predictors=["age"]),
            ),
            "v",
            lambda *args: None,
        )
    study.loc[1, "subject_id"] = study.loc[0, "subject_id"]
    with pytest.raises(Invalid):
        run_method(study, dict(method="Binary classification", target="event", predictors=["age"]))


def test_assistant_agreement():
    c = app.test_client()
    config = post(
        c,
        "compute",
        dict(op="suggest", question="Which variables are associated with longer hospital stays?"),
    )["results"]["config"]
    assert config["target"] == "length_of_stay"
    output = post(c, "compute", dict(analysis=config, draft=True))["results"]
    assert "1,500" in output["draft_summary"] and output["method"] == "Linear"


def test_retention_and_access(client):
    from backend.accounts import purge_expired
    from backend.store import connection, Resource

    _, rid = setup(client)
    post(client, "projects/retention", dict(days=15))
    with app.app_context():
        with connection() as db:
            db.get(Resource, rid).created = "2002-10-10"
        assert purge_expired() == 1
    assert client.get("/api/resources/" + rid).status_code == 404


@pytest.mark.parametrize(
    "extension,signature", [("svg", b"<?xml"), ("pdf", b"%PDF"), ("png", b"\x89PNG"), ("tiff", b"II")]
)
def test_figure_download(extension, signature):
    r = app.test_client().post(
        "/api/figures/" + extension,
        json=dict(figure=dict(kind="Histogram", x="age", width=5, height=4)),
    )
    assert r.status_code == 200 and r.data.startswith(signature)


def test_job_bad_dependency(client):
    key = post(client, "runs", dict(stages=["Report", "Analysis"]), 202)["id"]
    for _ in range(50):
        state = client.get("/api/runs/" + key).json["run"]
        if state["status"] == "failed":
            break
        time.sleep(0.05)
    assert state["status"] == "failed" and "final stage" in state["message"]


def test_quality_review_and_explicit_consent(client):
    from backend.data import generic_quality

    raw = b"age,admission_date,discharge_date\n-1,2024-01-03,2024-01-01\nNA,invalid,2024-01-04"
    df = read_table("sample.csv", raw)
    _, _, summary = generic_quality(df, "sample")
    assert summary["total_issues"] == 4
    with pytest.raises(Invalid):
        read_table("sample.csv", b"age,age\n20,40")
    setup(client)
    item = client.get("/api/workspace").json["current"]["history"][-1]
    assert post(client, "datasets/version", dict(id=item["id"], approve="false"))["preview"]


def test_custom_project_save_and_version(client):
    _, rid = setup(client)
    body = dict(numeric_variables=["age"], group_variables=["site"], confidence_level=0.90, save=True)
    post(client, "analytics/custom-statistics", dict(body, version="wrong"), 400)
    result = post(client, "analytics/custom-statistics", dict(body, version=rid))
    assert result["confidence_level"] == 0.90
    item = client.get("/api/workspace").json["current"]["history"][0]
    saved = client.get("/api/resources/" + item["id"] + "?view=1").json["item"]
    assert saved["settings"]["application"] == "HealthAnalytics"
    assert saved["results"]["records_analysed"] == 480
    assert client.get("/api/explorer?version=other").status_code == 400
