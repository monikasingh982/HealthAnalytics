import csv
import io
import json
import zipfile

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import app as backend
from analytics.preprocessing import INPUT_FILE
from analytics.statistical_analysis import adjust_p_values, analyze_correlations

ANALYSIS = "/api/analytics/custom-statistics"
EXPORT = "/api/reports/custom-statistics/"
NUMERIC = ["age", "length_of_stay", "treatment_cost", "readmitted"]
GROUPS = ["gender", "diagnosis", "department", "admission_type", "readmitted", "outcome"]
CONFIG = {"numeric_variables": NUMERIC, "group_variables": GROUPS, "confidence": 0.95}


@pytest.fixture
def client():
    return backend.app.test_client()


def test_variable_roles():
    frame = pd.DataFrame({
        "id": [1, 2, 3], "patient_id": ["one", "two", "three"],
        "admission_date": ["1", "2", "3"], "timestamp": pd.date_range("2024-01-01", periods=3),
        "category": pd.Categorical([1, 2, 3]),
        "text": pd.Series(["a", "b", None], dtype="string"),
        "object": pd.Series(["a", None, "b"], dtype="object"),
        "flag": pd.Series([True, False, None], dtype="boolean"),
        "binary": pd.Series([0, 1, None], dtype="Int64"),
        "value": [0.25, 1.5, 2.5],
    })
    assert backend.get_custom_variables(frame) == (
        ["binary", "value"], ["category", "text", "object", "flag", "binary"]
    )


def test_dashboard_request_and_statistics(client):
    choices = client.get(ANALYSIS + "/variables").get_json()
    assert choices["numeric_variables"] == NUMERIC
    assert choices["categorical_variables"] == GROUPS
    response = client.post(ANALYSIS, json=CONFIG)
    assert response.status_code == 200
    result = response.get_json()
    assert result["records_analysed"] == choices["records"] == 1500
    assert result["confidence_level"] == 0.95
    assert result["selected_numeric_variables"] == NUMERIC
    assert result["selected_group_variables"] == GROUPS
    pairs = result["correlation_analysis"]["correlations"]
    assert len(pairs) == 6
    frame = pd.read_csv(INPUT_FILE)
    for item in pairs:
        a, b = frame[item["variable_1"]], frame[item["variable_2"]]
        assert item["pearson"] == pytest.approx(stats.pearsonr(a, b).statistic, abs=1e-6)
        assert item["spearman"] == pytest.approx(stats.spearmanr(a, b).statistic, abs=1e-6)
        assert item["pearson_ci"][0] <= item["pearson"] <= item["pearson_ci"][1]
        assert 0 <= item["pearson_p_value"] <= item["pearson_fdr_p_value"] <= 1
    comparisons = result["group_comparisons"]["comparisons"]
    assert {(c["numeric_variable"], c["group_variable"]) for c in comparisons} == {
        (n, g) for n in NUMERIC for g in GROUPS if n != g
    }
    assert len(comparisons) == 23
    for c in comparisons:
        assert c["status"] == "completed"
        analysis = c["analysis"]
        k = c["number_of_groups"]
        assert sum(g["sample_size"] for g in analysis["groups"]) == 1500
        assert all(sum(g["counts"]) == g["sample_size"] for g in analysis["groups"])
        assert all(0 <= t["fdr_p_value"] <= 1 for t in analysis["tests"].values())
        if k == 2:
            assert "welch_t_test" in analysis["tests"]
            assert len(analysis["mean_difference_ci"]) == 2
        else:
            assert len(analysis["post_hoc"]) == k * (k-1) // 2
            assert "one_way_anova" in analysis["tests"]


@pytest.mark.parametrize("invalid", [
    [], None, {"group_variables": ["gender"]}, {"numeric_variables": "age"},
    {"numeric_variables": ["age", "age"]}, {"numeric_variables": ["gender"]},
    {"numeric_variables": ["patient_id"]}, {"numeric_variables": ["admission_date"]},
    {"numeric_variables": [{}]}, {"numeric_variables": [None]},
    {"numeric_variables": ["age"], "group_variables": ["gender", "gender"]},
    {"numeric_variables": ["age"], "group_variables": ["treatment_cost"]},
    {"numeric_variables": ["age"], "group_variables": [["gender"]]},
    {"numeric_variables": ["age"], "confidence": 95},
    {"numeric_variables": ["age"], "confidence": "NaN"},
])
def test_bad_configuration(client, invalid):
    for path in (ANALYSIS, EXPORT + "json"):
        r = client.post(path, json=invalid)
        assert r.status_code == 400
        assert r.json["error"] == r.json["message"]


def test_bad_json_and_format(client):
    assert client.post(ANALYSIS, data="{", content_type="application/json").status_code == 400
    assert client.post(EXPORT + "txt", json=CONFIG).status_code == 400


def test_single_measurement_and_reuse(client):
    settings = dict(numeric_variables=["age"], group_variables=["readmitted"], confidence=0.99)
    saved = client.post(EXPORT + "json", json=settings).json
    assert saved["confidence"] == 0.99
    analysis = client.post(ANALYSIS, json=saved).json
    assert analysis["correlation_analysis"] is None
    assert analysis["group_comparisons"]["comparisons_performed"] == 1
    r = client.post(ANALYSIS, json={"numeric_variables": ["age"]}).json
    assert r["group_comparisons"] is None
    assert sum(r["distributions"]["age"]["counts"]) == 1500


def test_downloads(client):
    config = client.post(EXPORT + "json", json=CONFIG).json
    assert all(config[k] == v for k, v in CONFIG.items())
    for kind in ("pdf", "csv"):
        for custom in (True, False):
            r = client.post(EXPORT + kind, json=config) if custom else client.get("/api/reports/statistics/" + kind)
            assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
            if kind == "pdf":
                assert r.data.startswith(b"%PDF") and r.data.rstrip().endswith(b"%%EOF")
                continue
            with zipfile.ZipFile(io.BytesIO(r.data)) as z:
                assert z.testzip() is None
                rows = list(csv.DictReader(io.StringIO(z.read("correlations.csv").decode("utf-8-sig"))))
                assert len(rows) == (6 if custom else 3)
                if custom:
                    assert "descriptive_statistics.csv" in z.namelist()
                    assert json.loads(z.read("complete_results.json"))["selected_group_variables"] == GROUPS


def test_corrections_and_missing_values():
    assert adjust_p_values([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.04, 0.04])
    assert adjust_p_values([0.04, 0.01, 0.03], "holm") == pytest.approx([0.06, 0.03, 0.06])
    df = pd.DataFrame({"a": [1, 1, 1, np.inf], "b": [1, 2, 3, 4]})
    pair = analyze_correlations(df, ["a", "b"])["correlations"][0]
    assert pair["sample_size"] == 3 and pair["pearson"] is None


@pytest.mark.parametrize("route", [
    "health", "dataset", "datasets/active", "records?page=2&per_page=10",
    "analytics/overview", "analytics/hospital", "analytics/patients", "analytics/diseases",
    "analytics/outcomes", "analytics/research", "analytics/statistics", "analytics/data-quality",
])
def test_existing_routes(client, route):
    res = client.get("/api/" + route)
    assert res.status_code == 200
    assert res.headers["Cache-Control"] == "no-store"
    assert res.json["status"] in {"success", "running"}
    if route.startswith("records"):
        assert res.json["total_pages"] == 150 and len(res.json["records"]) == 10


def test_public_demo(client):
    assert not backend.app.debug
    assert not client.get("/api/dataset").json["uploads_enabled"]
    assert client.post("/api/datasets/upload").status_code == 403
    assert client.post("/api/datasets/reset").status_code == 403
    assert client.get("/api/unknown").status_code == 404
    assert client.get("/api/health").headers["X-Content-Type-Options"] == "nosniff"


def test_local_upload_isolation_and_reset(client, monkeypatch, tmp_path):
    monkeypatch.setitem(backend.app.config, "ALLOW_UPLOADS", True)
    monkeypatch.setattr(backend, "UPLOAD_DIR", tmp_path)
    other = backend.app.test_client()
    url = "/api/datasets/upload"
    bad = client.post(url, data={"file": (io.BytesIO(b"bad\n1\n"), "bad.csv")})
    assert bad.status_code == 400
    payload = pd.read_csv(INPUT_FILE).head(30).to_csv(index=False).encode()
    response = client.post(url, data={"file": (io.BytesIO(payload), "sample.csv")})
    assert response.status_code == 201
    assert client.get("/api/dataset").json["records"] == 30
    assert other.get("/api/dataset").json["records"] == 1500
    assert client.post(ANALYSIS, json={"numeric_variables": ["age"]}).json["records_analysed"] == 30
    assert client.post("/api/datasets/reset").status_code == 200
    assert client.get("/api/dataset").json["records"] == 1500
