import pandas as pd
import numpy as np
import pytest
from backend.science import METHODS, run_method
from backend.data import Invalid


@pytest.fixture
def study():
    rng = np.random.default_rng(123)
    n = 180
    x, y = rng.normal(size=(2, n))
    return pd.DataFrame(
        dict(
            x=x,
            y=y,
            z=rng.normal(size=n),
            event=rng.binomial(1, 0.4, n),
            count=rng.negative_binomial(2, 0.5, n),
            duration=rng.exponential(8, n),
            group=rng.binomial(1, 0.5, n),
            category=np.arange(n) % 3,
        )
    )


@pytest.mark.parametrize("method", [m for group in METHODS.values() for m in group])
def test_methods(study, method):
    config = dict(
        method=method, target="x", group="group", predictors=["y", "z"], event="event", seed=1
    )
    if method in ["Kendall", "Pearson", "Spearman", "Wilcoxon", "Paired t"]:
        config.update(predictors=["y"])
    if method in ["Poisson", "Negative binomial"]:
        config.update(target="count")
    if method in ["Logistic", "Binary classification", *METHODS["Categorical"]]:
        config.update(target="event")
    if method in METHODS["Time to event"]:
        config.update(target="duration")
    if method in ["Dunn", "Tukey", "ANOVA", "Welch ANOVA", "Kruskal-Wallis"]:
        config.update(group="category")
    result = run_method(study, config)
    assert result["method"] == method
    if "p_value" in result:
        assert 0 <= result["p_value"] <= 1
    if "holdout" in result:
        assert result["training"] + result["holdout"] == len(study)
        assert result["importance"] and result["calibration"]
    if "curves" in result:
        assert all(np.all(np.diff(curve["probability"]) <= 0) for curve in result["curves"])
    if "pairs" in result and isinstance(result["pairs"], list):
        assert len(result["pairs"]) == 3
    if method == "Linear":
        X = np.column_stack([np.ones(len(study)), study.y, study.z])
        expected = np.linalg.lstsq(X, study.x, rcond=None)[0]
        assert [r["coefficient"] for r in result["terms"]] == pytest.approx(expected)


def test_prediction_target_guard(study):
    with pytest.raises(Invalid):
        run_method(
            study, {"method": "Binary classification", "target": "event", "predictors": ["event"]}
        )


from backend.figures import KINDS, stream


@pytest.mark.parametrize("kind", KINDS)
def test_figure(study, kind):
    spec = dict(kind=kind, x="x", y=None, features=["y", "z"])
    if kind in ("Donut", "Stacked bar", "Horizontal bar", "Line"):
        spec.update(x="category")
        if kind == "Stacked bar":
            spec["group"] = "group"
    if kind in ("Scatter", "Regression", "Coordinate map"):
        spec["y"] = "y"
    if kind == "Kaplan-Meier":
        spec.update(x="duration", y="event")
    if kind in ("ROC", "Precision-recall"):
        spec.update(x="event")
    if kind == "Sankey":
        spec.update(x="category", y="group")
    image = stream(study, spec, "png", True)
    assert image.read(4) == bytes([137, 80, 78, 71])
