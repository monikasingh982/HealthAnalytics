"""Explicit method selection, complete-case calculations and held-out model evaluation."""

import math
import warnings
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import pdist
from threadpoolctl import threadpool_limits

from analytics.statistical_analysis import distribution
from .data import require, potential_id

METHODS = {
    "Distribution and association": [
        "Summary",
        "Shapiro-Wilk",
        "Pearson",
        "Spearman",
        "Kendall",
        "Bootstrap mean",
    ],
    "Independent groups": [
        "Student t",
        "Welch t",
        "Mann-Whitney",
        "ANOVA",
        "Welch ANOVA",
        "Kruskal-Wallis",
        "Tukey",
        "Dunn",
    ],
    "Paired observations": ["Paired t", "Wilcoxon"],
    "Categorical": ["Chi-square", "Fisher exact", "Risk and odds"],
    "Regression": ["Linear", "Logistic", "Poisson", "Negative binomial"],
    "Time to event": ["Kaplan-Meier", "Log-rank", "Cox"],
    "Multivariate": ["PCA", "Factor analysis", "K-means", "Hierarchical", "DBSCAN", "Isolation forest"],
    "Held-out prediction": ["Binary classification", "Continuous prediction"],
    "Study planning": ["Two-sample power"],
    "Cohort design": ["Matched comparison"],
}


def valid_name(df, name):
    require(
        isinstance(name, str) and name in df and not potential_id(name),
        "Choose a non-identifying analytical field.",
    )
    return name


def numeric(df, names):
    return df[names].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)


def clean(df, names, as_numbers):
    data = df[list(dict.fromkeys(names))].copy()
    if as_numbers:
        data[as_numbers] = numeric(data, as_numbers)
    return data.dropna()


def binary(x):
    require(set(x.unique()) == {0, 1}, "This method needs both 0 and 1 as the only observed levels.")


def split_groups(df, target, group, minimum=2):
    data = clean(df, [target, group], [target])
    groups = [(str(k), v.to_numpy(float)) for k, v in data.groupby(group, observed=True)[target]]
    require(
        2 <= len(groups) <= 30 and all(len(v) >= minimum for _, v in groups),
        "Use 2–30 groups, each with at least two complete observations.",
    )
    return groups


def result_test(test, **extra):
    return dict(statistic=float(test.statistic), p_value=float(test.pvalue), **extra)


def effect_t(x, y, test, confidence):
    n, m = len(x), len(y)
    scale = np.sqrt(((n - 1) * x.var(ddof=1) + (m - 1) * y.var(ddof=1)) / (n + m - 2))
    require(scale > 0, "Both groups are constant.")
    d = (x.mean() - y.mean()) / scale
    return result_test(
        test,
        mean_difference=x.mean() - y.mean(),
        ci=list(test.confidence_interval(confidence)),
        cohens_d=d,
        hedges_g=d * (1 - 3 / (4 * (n + m) - 9)),
    )


def group_test(df, settings, target, group, method, confidence):
    groups = split_groups(df, target, group)
    labels, samples = zip(*groups)
    counts = np.array([len(a) for a in samples])
    n = int(counts.sum())
    require(
        all(np.ptp(v) > 0 for v in samples) or method in {"Kruskal-Wallis", "Mann-Whitney", "Dunn"},
        "This test requires variation within the groups.",
    )
    out = {
        "n": n,
        "levels": [
            {"group": k, "n": len(a), "mean": a.mean(), "median": np.median(a)} for k, a in groups
        ],
    }
    if method in ("Student t", "Welch t", "Mann-Whitney"):
        require(len(groups) == 2, "Choose a grouping variable with exactly two levels.")
        x, y = samples
        out["order"] = f"{labels[0]} minus {labels[1]}"
        if method == "Mann-Whitney":
            test = stats.mannwhitneyu(x, y, alternative="two-sided")
            out.update(result_test(test, rank_biserial=2 * test.statistic / (len(x) * len(y)) - 1))
        else:
            out.update(
                effect_t(x, y, stats.ttest_ind(x, y, equal_var=method == "Student t"), confidence)
            )
    elif method in ("ANOVA", "Welch ANOVA", "Kruskal-Wallis"):
        test = (
            stats.kruskal(*samples)
            if method == "Kruskal-Wallis"
            else stats.f_oneway(*samples, equal_var=method == "ANOVA")
        )
        out.update(result_test(test))
        if method == "ANOVA":
            values = np.concatenate(samples)
            out["eta_squared"] = (
                sum(len(a) * (a.mean() - values.mean()) ** 2 for a in samples)
                / ((values - values.mean()) ** 2).sum()
            )
    else:
        pairs = list(combinations(range(len(groups)), 2))
        if method == "Tukey":
            t = stats.tukey_hsd(*samples)
            bounds = t.confidence_interval(confidence)
            out["pairs"] = [
                dict(
                    first=labels[i],
                    second=labels[j],
                    difference=t.statistic[i, j],
                    adjusted_p=t.pvalue[i, j],
                    ci=[bounds.low[i, j], bounds.high[i, j]],
                )
                for i, j in pairs
            ]
        else:
            from statsmodels.stats.multitest import multipletests

            values = np.concatenate(samples)
            ranks = stats.rankdata(values)
            means = [a.mean() for a in np.split(ranks, counts.cumsum()[:-1])]
            variance = n * (n + 1) / 12 * stats.tiecorrect(ranks)
            require(variance > 0, "All ranks are tied.")
            z = [
                (means[i] - means[j]) / np.sqrt(variance * (1 / counts[i] + 1 / counts[j]))
                for i, j in pairs
            ]
            p = stats.norm.sf(np.abs(z)) * 2
            adjustment = settings.get("adjust", "holm")
            require(adjustment in ("bonferroni", "holm", "fdr_bh"), "Choose a correction method.")
            adj = multipletests(p, method=adjustment)[1]
            out["adjustment"] = adjustment
            out["pairs"] = [
                dict(first=labels[i], second=labels[j], statistic=z[k], p_value=p[k], adjusted_p=adj[k])
                for k, (i, j) in enumerate(pairs)
            ]
    return out


def survival_data(df, duration, event, extra):
    names = [duration, event, *extra]
    require(len(names) == len(set(names)), "Duration, event and covariates must be distinct.")
    d = clean(df, names, [duration, event])
    require(
        len(d) >= 5 and (d[duration] > 0).all(), "Use at least five observed positive follow-up times."
    )
    require(
        set(d[event].unique()) <= {0, 1} and d[event].sum() > 0,
        "Event status must be 1 for an event or 0 for censoring.",
    )
    return d


def survival_curves(data, duration, event, group=None):
    from statsmodels.duration.survfunc import SurvfuncRight

    split = data.groupby(group, observed=True) if group else [("All", data)]
    require(len(split) <= 12, "Choose at most 12 survival groups.")
    curves = []
    for label, frame in split:
        fit = SurvfuncRight(frame[duration].to_numpy(float), frame[event].to_numpy(int))
        times = np.r_[0, fit.surv_times, frame[duration].max()]
        probabilities = np.r_[1, fit.surv_prob, fit.surv_prob[-1] if len(fit.surv_prob) else 1]
        median = times[probabilities <= 0.5]
        curves.append(
            dict(
                group=str(label),
                n=len(frame),
                events=int(frame[event].sum()),
                median=float(median[0]) if len(median) else None,
                time=times.tolist(),
                probability=probabilities.tolist(),
            )
        )
    return curves


def survival(df, method, duration, event, group, predictors, confidence):
    from statsmodels.duration.survfunc import survdiff

    if method == "Cox":
        from statsmodels.duration.hazard_regression import PHReg

        require(predictors, "Choose covariates for the Cox model.")
        data = survival_data(df, duration, event, predictors)
        data = numeric(data, list(data)).dropna()
        require(data[event].sum() > len(predictors), "Too few events to fit this model.")
        fit = PHReg(
            data[duration].to_numpy(float),
            data[predictors].to_numpy(float),
            status=data[event].to_numpy(int),
            ties="efron",
        ).fit()
        return dict(
            n=len(data),
            events=int(data[event].sum()),
            terms=[
                dict(
                    term=p,
                    coefficient=b,
                    hazard_ratio=np.exp(b),
                    p_value=v,
                    ratio_ci=np.exp(interval).tolist(),
                )
                for p, b, v, interval in zip(
                    predictors, fit.params, fit.pvalues, fit.conf_int(1 - confidence)
                )
            ],
        )
    data = survival_data(df, duration, event, [group] if group else [])
    out = dict(n=len(data), curves=survival_curves(data, duration, event, group))
    if method == "Log-rank":
        require(group and 2 <= data[group].nunique() <= 12, "Choose two or more comparison groups.")
        t, p = survdiff(
            data[duration].to_numpy(float),
            data[event].to_numpy(int),
            data[group].astype(str).to_numpy(),
        )
        out.update(statistic=t, p_value=p)
    return out


def regression(df, method, target, predictors, confidence):
    import statsmodels.api as sm

    data = numeric(df, [target, *predictors]).dropna().astype(float)
    x = sm.add_constant(data[predictors], has_constant="add")
    require(
        len(data) > len(predictors) + 2 and np.linalg.matrix_rank(x) == len(x.columns),
        "Use independent predictors and more complete observations.",
    )
    y = data[target]
    if method == "Linear":
        fit = sm.OLS(y, x).fit()
    elif method == "Logistic":
        binary(y)
        fit = sm.Logit(y, x).fit(disp=0)
    else:
        require(
            (y >= 0).all() and (y == np.floor(y)).all(),
            "Count regression needs nonnegative integer values.",
        )
        model = sm.Poisson if method == "Poisson" else sm.NegativeBinomial
        fit = model(y, x).fit(disp=0)
    require(
        getattr(fit, "mle_retvals", {}).get("converged", True) and np.isfinite(fit.bse).all(),
        "The model did not converge. Check scaling, separation and sample size.",
    )
    ci = fit.conf_int(1 - confidence)
    diagnostics = {"design_condition_number": float(np.linalg.cond(x))}
    if method == "Linear":
        from statsmodels.stats.diagnostic import het_breuschpagan
        from statsmodels.stats.stattools import durbin_watson

        diagnostics.update(
            r_squared=fit.rsquared,
            adjusted_r_squared=fit.rsquared_adj,
            residual_sd=np.sqrt(fit.mse_resid),
            breusch_pagan_p=het_breuschpagan(fit.resid, x)[1],
            durbin_watson=durbin_watson(fit.resid),
        )
    else:
        diagnostics.update(log_likelihood=fit.llf, bic=fit.bic, converged=True)
    return dict(
        n=len(data),
        aic=fit.aic,
        diagnostics=diagnostics,
        terms=[
            dict(
                term=str(name),
                coefficient=fit.params[name],
                std_error=fit.bse[name],
                statistic=fit.tvalues[name],
                p_value=fit.pvalues[name],
                ci=ci.loc[name].tolist(),
            )
            for name in fit.params.index
        ],
    )


def multivariate(df, columns, method, seed, k):
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA, FactorAnalysis
    from sklearn.cluster import KMeans, DBSCAN
    from sklearn.ensemble import IsolationForest
    from sklearn.metrics import silhouette_score

    data = numeric(df, columns).dropna().astype(float)
    require(
        len(columns) >= 2 and len(data) > max(5, k) and (data.std() > 0).all(),
        "Choose at least two varying numerical features and enough complete rows.",
    )
    x = StandardScaler().fit_transform(data)
    result = {"n": len(data)}
    if method in ("PCA", "Factor analysis"):
        model = (PCA if method == "PCA" else FactorAnalysis)(n_components=2, random_state=seed).fit(x)
        result["loadings"] = [
            dict(feature=c, axis_1=a, axis_2=b) for c, a, b in zip(columns, *model.components_)
        ]
        if method == "PCA":
            result["variance_fraction"] = model.explained_variance_ratio_.tolist()
        else:
            result["noise_variances"] = model.noise_variance_.tolist()
    else:
        if method == "K-means":
            labels = KMeans(n_clusters=k, random_state=seed, n_init=10).fit_predict(x)
        elif method == "Isolation forest":
            labels = IsolationForest(random_state=seed, n_jobs=1).fit_predict(x)
            result["outliers"] = int((labels == -1).sum())
        else:
            require(len(data) <= 5000, "Limit distance-based analysis to 5,000 complete rows.")
            labels = (
                DBSCAN(eps=0.5, min_samples=5).fit_predict(x)
                if method == "DBSCAN"
                else fcluster(linkage(pdist(x), method="ward"), k, criterion="maxclust")
            )
        result["clusters"] = [
            dict(
                label=int(g),
                n=int((labels == g).sum()),
                **{c: float(v) for c, v in zip(columns, data.loc[labels == g].mean())},
            )
            for g in np.unique(labels)
        ]
        if method != "Isolation forest" and 1 < len(set(labels)) < len(data):
            result["silhouette"] = silhouette_score(
                x, labels, sample_size=min(len(data), 2000), random_state=seed
            )
    return result


def predict(df, target, predictors, group, classification, seed, curve=False):
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import make_pipeline
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import (
        roc_auc_score,
        average_precision_score,
        accuracy_score,
        mean_absolute_error,
        mean_squared_error,
        r2_score,
        brier_score_loss,
        roc_curve,
        precision_recall_curve,
    )
    from sklearn.calibration import calibration_curve
    from sklearn.inspection import permutation_importance

    data = numeric(df, [target, *predictors]).dropna().astype(float)
    require(
        len(data) >= 40 and data[target].nunique() >= 2,
        "Prediction needs at least 40 complete observations and a varying target.",
    )
    require(
        all(not data[target].equals(data[c]) for c in predictors),
        "Remove predictors that duplicate the target.",
    )
    for key in ("patient_id", "subject_id", "participant_id"):
        if key not in df:
            continue
        require(
            not df.loc[data.index, key].dropna().duplicated().any(),
            "Repeated patients need a patient-level split. Select one observation per person.",
        )
    if classification:
        binary(data[target])
        require(
            data[target].value_counts().min() >= 10, "Both outcome classes need at least ten examples."
        )
    train, test = train_test_split(
        data, test_size=0.25, random_state=seed, stratify=data[target] if classification else None
    )
    model = make_pipeline(
        StandardScaler(), LogisticRegression(max_iter=500) if classification else Ridge()
    )
    model.fit(train[predictors], train[target])
    x, y = test[predictors], test[target]
    yhat = model.predict(x)
    out = dict(
        n=len(data),
        training=len(train),
        holdout=len(test),
        validation="Seeded 75/25 held-out split",
        model="Standardized logistic regression" if classification else "Standardized ridge regression",
    )
    if classification:
        scores = model.predict_proba(x)[:, 1]
        if curve:
            return roc_curve(y, scores), precision_recall_curve(y, scores)
        base = np.full(len(y), train[target].mean())
        observed, predicted = calibration_curve(y, scores, n_bins=5, strategy="quantile")
        out.update(
            auc=roc_auc_score(y, scores),
            average_precision=average_precision_score(y, scores),
            accuracy=accuracy_score(y, yhat),
            brier=brier_score_loss(y, scores),
            baseline_brier=brier_score_loss(y, base),
            baseline_auc=0.5,
            calibration=[dict(predicted=p, observed=o) for p, o in zip(predicted, observed)],
        )
    else:
        base = np.full(len(y), train[target].mean())
        out.update(
            mae=mean_absolute_error(y, yhat),
            rmse=np.sqrt(mean_squared_error(y, yhat)),
            r_squared=r2_score(y, yhat),
            baseline_mae=mean_absolute_error(y, base),
        )
        out["calibration"] = [
            dict(predicted=yhat[ids].mean(), observed=y.iloc[ids].mean())
            for ids in np.array_split(np.argsort(yhat), 5)
        ]
    importance = permutation_importance(
        model,
        x,
        y,
        n_repeats=5,
        random_state=seed,
        scoring="roc_auc" if classification else "neg_mean_absolute_error",
    )
    out["importance"] = [
        dict(feature=c, mean_change=m, sd=s)
        for c, m, s in zip(predictors, importance.importances_mean, importance.importances_std)
    ]
    out["subgroups"] = []
    if group:
        strata = df.loc[test.index, group].astype("string").fillna("Missing")
        require(strata.nunique() <= 20, "Use a subgroup with 20 levels or fewer.")
        for label in strata.unique():
            mask = strata.eq(label).to_numpy(bool)
            if mask.sum() < 10:
                continue
            out["subgroups"].append(
                dict(
                    group=str(label),
                    n=int(mask.sum()),
                    error=float(np.mean(np.abs(y.to_numpy()[mask] - yhat[mask]))),
                )
            )
        out["subgroup_note"] = (
            "Error is the misclassification rate or MAE. Holdout groups below ten rows are omitted."
        )
    return out


def run_method(frame, s):
    method = s.get("method")
    family = next((name for name, methods in METHODS.items() if method in methods), None)
    require(family, "Choose a supported method.")
    confidence, seed = float(s.get("confidence", 0.95)), int(s.get("seed", 42))
    require(
        confidence in (0.9, 0.95, 0.99) and 0 <= seed <= 2**32 - 1, "Invalid confidence or random seed."
    )
    alpha = 1 - confidence
    p = s.get("predictors", [])
    require(
        isinstance(p, list) and len(p) <= 20 and len(set(p)) == len(p),
        "Select up to 20 distinct predictors.",
    )
    for key in p:
        valid_name(frame, key)
    group = s.get("group") or None
    if group:
        valid_name(frame, group)
    target = s.get("target")
    if family not in ("Multivariate", "Study planning"):
        valid_name(frame, target)
        require(
            target not in p and target != group,
            "Choose distinct predictors, grouping and outcome fields.",
        )
    require(0 < len(frame), "No records matched this cohort.")
    out = dict(method=method, cohort_size=len(frame), seed=seed, confidence=confidence)
    note = "Missing or nonfinite observations are excluded per analysis. Observations should be independent."
    with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        if family == "Study planning":
            from statsmodels.stats.power import TTestIndPower

            d, power = float(s.get("effect", 0.5)), float(s.get("power", 0.8))
            require(
                0.01 <= d <= 5 and 0.5 <= power < 1,
                "Use an effect size from 0.01 to 5 and power from 0.5 to below 1.",
            )
            n = TTestIndPower().solve_power(effect_size=d, power=power, alpha=alpha, ratio=1)
            out.update(
                per_group=math.ceil(n), total=2 * math.ceil(n), power=power, standardized_difference=d
            )
            note = "Two-sided equal-size independent groups, a common variance and no attrition are assumed."
        elif family == "Independent groups":
            valid_name(frame, group)
            out.update(group_test(frame, s, target, group, method, confidence))
            note += " Parametric tests assume suitable residual distributions. Student, ANOVA and Tukey assume equal variances."
        elif family == "Categorical":
            valid_name(frame, group)
            d = frame[[target, group]].dropna()
            require(
                2 <= d[target].nunique() <= 20 and 2 <= d[group].nunique() <= 20,
                "Use categories with 2–20 levels.",
            )
            table = pd.crosstab(d[group], d[target])
            a = table.to_numpy()
            out.update(
                n=int(a.sum()),
                rows=table.index.astype(str).tolist(),
                columns=table.columns.astype(str).tolist(),
                counts=a.tolist(),
            )
            if method == "Chi-square":
                t = stats.chi2_contingency(a, correction=False)
                out.update(
                    result_test(t),
                    cramers_v=np.sqrt(t.statistic / (a.sum() * (min(a.shape) - 1))),
                    expected_below_five=int((t.expected_freq < 5).sum()),
                )
                note += " Small expected counts can undermine the approximation."
            else:
                require(a.shape == (2, 2), "Choose two binary variables.")
                out.update(result_test(stats.fisher_exact(a)))
                if method == "Risk and odds":
                    binary(d[group])
                    binary(d[target])
                    require((a > 0).all(), "Risk and odds intervals need all four cells populated.")
                    rr = stats.contingency.relative_risk(
                        int(a[1, 1]), int(a[1].sum()), int(a[0, 1]), int(a[0].sum())
                    )
                    odds = stats.contingency.odds_ratio(a, kind="sample")
                    out.update(
                        relative_risk=rr.relative_risk,
                        risk_ci=list(rr.confidence_interval(confidence)),
                        odds_ratio=odds.statistic,
                        odds_ci=list(odds.confidence_interval(confidence_level=confidence)),
                    )
                    note += " Event and exposure are coded 1. A risk ratio requires a suitable cohort design."
        elif family == "Time to event":
            event = valid_name(frame, s.get("event"))
            out.update(survival(frame, method, target, event, group, p, confidence))
            note = "Duration must measure follow-up to the specified event or censoring. Assume independent censoring. Cox and log-rank interpretations depend on proportional hazards."
        elif family == "Regression":
            require(p, "Select model predictors.")
            out.update(regression(frame, method, target, p, confidence))
            note += " Check the link, dispersion, residuals, confounding and collinearity. Coefficients are on the model scale."
        elif family == "Multivariate":
            k = int(s.get("clusters", 3))
            require(2 <= k <= 10, "Select 2 to 10 clusters.")
            out.update(multivariate(frame, p, method, seed, k))
            note += " Features are standardized. Exploratory structure and anomaly flags require independent validation."
        elif family == "Held-out prediction":
            require(p, "Select at least one predictor.")
            out.update(predict(frame, target, p, group, method == "Binary classification", seed))
            note += " Exploratory holdout scores only. Check feature timing and leakage, selection bias, calibration and subgroup errors before any external validation."
        elif family == "Cohort design":
            from sklearn.preprocessing import StandardScaler
            from scipy.spatial.distance import cdist
            from scipy.optimize import linear_sum_assignment

            valid_name(frame, group)
            require(p and group not in p, "Choose independent matching covariates.")
            d = clean(frame, [target, group, *p], [target, *p])
            require(
                len(d) <= 4000 and d[group].nunique() == 2,
                "Select two levels and at most 4,000 observations.",
            )
            z = StandardScaler().fit_transform(d[p])
            labels = d[group].unique()
            mask = d[group].eq(labels[0]).to_numpy(bool)
            distances = cdist(z[mask], z[~mask])
            i, j = linear_sum_assignment(distances)
            require(len(i) >= 3, "Matching needs at least three pairs.")
            x, y = d.loc[mask, target].to_numpy()[i], d.loc[~mask, target].to_numpy()[j]
            t = stats.ttest_rel(x, y)
            out.update(
                result_test(t),
                pairs=len(i),
                n=2 * len(i),
                mean_difference=(x - y).mean(),
                mean_distance=distances[i, j].mean(),
                ci=list(t.confidence_interval(confidence)),
                order=f"{labels[0]} minus {labels[1]}",
            )
            note = "Optimal one-to-one matching on standardized Euclidean distance without replacement. Check covariate balance. Paired inference is exploratory and ignores matching uncertainty."
        elif family == "Paired observations" or method in ("Pearson", "Spearman", "Kendall"):
            require(len(p) == 1, "Choose exactly one second measurement.")
            d = numeric(frame, [target, p[0]]).dropna().astype(float)
            x, y = d[target], d[p[0]]
            require(
                len(d) >= 3 and min(x.nunique(), y.nunique()) > 1,
                "Use at least three complete, varying pairs.",
            )
            test = {
                "Pearson": stats.pearsonr,
                "Spearman": stats.spearmanr,
                "Kendall": stats.kendalltau,
                "Paired t": stats.ttest_rel,
                "Wilcoxon": stats.wilcoxon,
            }[method](x, y)
            out.update(result_test(test), n=len(d))
            if method in ("Paired t", "Pearson"):
                out["ci"] = list(test.confidence_interval(confidence))
            if family == "Paired observations":
                out["mean_difference"] = float((x - y).mean())
                note = "Rows must be matched observations in comparable units. Check the difference distribution and independence across pairs."
        else:
            data = numeric(frame, [target]).dropna()[target].to_numpy(float)
            require(len(data) >= 2, "Select a variable with at least two numerical observations.")
            summary = distribution(data)
            out.update(
                {k: v for k, v in summary.items() if k not in {"counts", "edges"}},
                n=len(data),
                variance=data.var(ddof=1),
                iqr=summary["q3"] - summary["q1"],
            )
            if method == "Shapiro-Wilk":
                require(
                    3 <= len(data) <= 5000 and np.ptp(data) > 0,
                    "Shapiro-Wilk requires 3–5,000 varying observations.",
                )
                out.update(result_test(stats.shapiro(data)))
                note += " A large p-value does not establish normality. Inspect a Q-Q plot."
            if method == "Bootstrap mean":
                boot = stats.bootstrap(
                    (data,),
                    np.mean,
                    method="percentile",
                    batch=16,
                    n_resamples=1000,
                    confidence_level=confidence,
                    rng=np.random.default_rng(seed),
                )
                out["ci"] = list(boot.confidence_interval)
                out["resamples"] = 1000
        if captured:
            out["warnings"] = sorted(set(w.category.__name__ for w in captured))
        if "p_value" in out:
            require(np.isfinite(out["p_value"]), "The test is undefined for these values.")
    if "n" in out:
        out["excluded_records"] = len(frame) - out["n"]
    out["limitations"] = note
    stratify = s.get("stratify")
    if stratify:
        valid_name(frame, stratify)
        require(
            family
            in {"Regression", "Distribution and association", "Independent groups", "Categorical"},
            "Choose a descriptive, association, regression or group method for stratification.",
        )
        require(
            2 <= frame[stratify].nunique() <= 8 and stratify not in [target, group, *p],
            "Choose a separate stratification variable with 2–8 observed levels.",
        )
        strata = []
        for key, part in frame.groupby(stratify, observed=True):
            try:
                r = run_method(part, {**s, "stratify": None})
                strata.append(dict(stratum=str(key), **r))
            except (ValueError, ArithmeticError, np.linalg.LinAlgError):
                strata.append(
                    dict(
                        stratum=str(key), cohort_size=len(part), status="Insufficient data or variation"
                    )
                )
        tests = [v for v in strata if "p_value" in v]
        if tests:
            from statsmodels.stats.multitest import multipletests

            for row, adjusted in zip(
                tests, multipletests([v["p_value"] for v in tests], method="holm")[1]
            ):
                row["holm_p"] = adjusted
        out["strata"] = strata
        out["stratification_note"] = (
            "Missing strata excluded. Holm adjusts available primary tests across strata. Regression coefficient tests are unadjusted."
        )
    return out
