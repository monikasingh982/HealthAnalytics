"""Cohort workflows and an offline, approval-based research assistant."""

from collections import Counter

import numpy as np
import pandas as pd

from .data import cohort, transform, profile, require, potential_id
from .science import run_method, METHODS
from . import VERSION


def recommend(df, s):
    measurement = s.get("target")
    group = s.get("group")
    features = s.get("predictors", [])
    design = s.get("design", "independent")
    require(measurement in df, "Select a measurement.")
    num = pd.api.types.is_numeric_dtype(df[measurement])
    reason = "Summarize the observed measurement and inspect its distribution first."
    method = "Summary"
    if design == "paired":
        method = "Paired t" if s.get("parametric", True) else "Wilcoxon"
        reason = (
            "Two measurements from each subject must be compared using their within-row differences."
        )
    elif design == "survival":
        method = "Cox" if features else "Log-rank" if group else "Kaplan-Meier"
        reason = "This design needs a follow-up time and an event or censoring indicator."
    elif design == "adjusted" and features:
        method = "Logistic" if set(df[measurement].dropna().unique()) == {0, 1} else "Linear"
        reason = "Covariates permit conditional associations. Check model assumptions and confounding."
    elif group in df:
        k = df[group].nunique()
        if not num or df[measurement].nunique() == 2:
            table = (
                pd.crosstab(df[measurement], df[group])
                if k <= 20 and df[measurement].nunique() <= 20
                else None
            )
            method = (
                "Fisher exact"
                if table is not None and table.shape == (2, 2) and table.min().min() < 5
                else "Chi-square"
            )
            reason = "Both fields describe categories. Inspect expected counts and the sampling design."
        else:
            method = (
                ("Welch t" if k == 2 else "Welch ANOVA")
                if s.get("parametric", True)
                else ("Mann-Whitney" if k == 2 else "Kruskal-Wallis")
            )
            reason = f"The selected measurement is numeric and the grouping field has {k} levels. Check independence."
    elif features:
        method = "Spearman" if not s.get("parametric", True) else "Pearson"
        reason = "Assess a pair of numerical measurements. Check for outliers and whether a linear or monotonic association is appropriate."
    return {"method": method, "reason": reason}


def suggest(df, question):
    """Local retrieval ranks a reviewed intent list. The resulting plan runs only on confirmation."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    require(isinstance(question, str) and 3 <= len(question) <= 500, "Enter a short research question.")
    intents = [
        (
            "What variables are associated with longer hospital stays or duration of admission? factors linked to length of stay",
            "Linear",
            "length_of_stay",
        ),
        (
            "Predict the probability of readmission readmitted validation accuracy",
            "Binary classification",
            "readmitted",
        ),
        (
            "How do treatment costs vary between departments or diagnosis groups?",
            "Welch ANOVA",
            "treatment_cost",
        ),
        ("What is the correlation relationship association between measures?", "Spearman", "age"),
        ("Compare two groups of readmitted patients with different ages", "Welch t", "age"),
        ("Estimate survival over time with censoring", "Kaplan-Meier", "duration"),
        ("Which patient groups or clusters appear in the population?", "K-means", "age"),
        ("Average median describe distribution summary mean", "Summary", "age"),
    ]
    tf = TfidfVectorizer(ngram_range=(1, 2), stop_words="english").fit_transform(
        [t[0] for t in intents] + [question]
    )
    scores = (tf[:-1] @ tf[-1].T).toarray().ravel()
    nums = [
        n
        for n in df
        if pd.api.types.is_numeric_dtype(df[n]) and not potential_id(n) and df[n].nunique() > 1
    ]
    groups = [
        n
        for n in df
        if not potential_id(n)
        and 2 <= df[n].nunique() <= 15
        and (n not in nums or df[n].nunique() == 2)
    ]
    require(nums, "Choose a dataset with numerical measures.")
    q = question.lower().replace("_", " ")

    def names(cols):
        return sorted(
            [n for n in cols if n.lower().replace("_", " ") in q],
            key=lambda n: q.find(n.lower().replace("_", " ")),
        )

    _, method, target = intents[int(scores.argmax())] if scores.max() > 0.01 else intents[-1]
    chosen = names(nums)
    if chosen:
        target = chosen[0]
    if target not in nums:
        target = nums[0]
    others = [n for n in chosen + [k for k in nums if k not in chosen] if n != target]
    category = next((n for n in names(groups) + groups if n != target), None)
    if method in ("Welch t", "Welch ANOVA"):
        method = (
            ("Welch t" if df[category].nunique() == 2 else "Welch ANOVA") if category else "Summary"
        )
    if method == "Kaplan-Meier" and not {"duration", "event"} <= set(df):
        method = "Summary"
    if method == "Binary classification" and set(df[target].dropna()) != {0, 1}:
        method = "Continuous prediction"
    if (
        method in ("Spearman", "Linear", "Continuous prediction", "Binary classification", "K-means")
        and not others
    ):
        method = "Summary"
    spec = dict(
        method=method,
        target=target,
        confidence=0.95,
        seed=42,
        group=category if method.startswith("Welch") else "",
        event="event" if method == "Kaplan-Meier" else "",
        predictors=(
            others[:1]
            if method == "Spearman"
            else nums[:4]
            if method == "K-means"
            else others[:3]
            if method in ("Linear", "Binary classification", "Continuous prediction")
            else []
        ),
    )
    return dict(
        config=spec,
        rationale="Local text matching selected a candidate method. Verify the study design, measurements, timing and potential confounders. No calculations have run yet.",
    )


def population(df, s):
    """Only compute population rates with user-supplied matching denominators."""
    mode = s.get("indicator", "Admissions")
    if mode in {"Admissions", "Capacity", "Forecast"}:
        require(
            {"admission_date", "discharge_date"} <= set(df),
            "Map admission and discharge dates for this indicator.",
        )
        admission = pd.to_datetime(df["admission_date"], errors="coerce", format="mixed")
        discharge = pd.to_datetime(df["discharge_date"], errors="coerce", format="mixed")
        require(
            admission.notna().all() and discharge.notna().all() and (admission <= discharge).all(),
            "Review missing dates, invalid dates and discharge before admission for this cohort.",
        )
        df = df.assign(admission_date=admission, discharge_date=discharge)
    if mode in ("Longitudinal change", "Disease co-occurrence"):
        subject = s.get("subject")
        field = s.get("field")
        require(
            subject in df and field in df and subject != field and not potential_id(field),
            "Select a subject key and a separate measurement.",
        )
        d = df.dropna(subset=[subject, field]).copy()
        if mode == "Disease co-occurrence":
            from itertools import combinations

            require(
                2 <= d[field].nunique() <= 50, "Choose a diagnosis field with 2–50 distinct conditions."
            )
            groups = d.groupby(subject, observed=True)[field]
            pairs = Counter()
            for _, values in groups:
                pairs.update(combinations(sorted(set(map(str, values))), 2))
            require(pairs, "Multiple distinct diagnoses per subject are required.")
            return dict(
                subjects=groups.ngroups,
                pairs=[dict(first=a, second=b, subjects=n) for (a, b), n in pairs.most_common()],
                limitations="Each distinct pair counts once per subject across the selected observation window.",
            )
        date = s.get("time")
        require(date in d and date not in (field, subject), "Select a separate visit date.")
        d[date] = pd.to_datetime(d[date], errors="coerce", format="mixed")
        d[field] = pd.to_numeric(d[field], errors="coerce")
        d = d.dropna(subset=[field, date]).sort_values(date)
        require(
            not d.duplicated([subject, date]).any(),
            "Resolve multiple readings for the same subject and date.",
        )
        g = d.groupby(subject, observed=True)
        kept = g.size().loc[lambda x: x >= 2].index
        require(len(kept) >= 3, "Use at least three subjects with two or more visits each.")
        delta = (g[field].last() - g[field].first()).loc[kept]
        days = (g[date].last() - g[date].first()).loc[kept].dt.total_seconds() / 86400
        return dict(
            subjects=len(kept),
            eligible_visits=g.size().loc[kept].sum(),
            median_days=days.median(),
            first_mean=g[field].first().loc[kept].mean(),
            last_mean=g[field].last().loc[kept].mean(),
            mean_change=delta.mean(),
            median_change=delta.median(),
            sd_change=delta.std(),
            limitations="First to last observed measurement per subject. Follow-up lengths vary. Missing keys, times and readings are excluded.",
        )
    if mode == "Event rates":
        from statsmodels.stats.proportion import proportion_confint

        field, group = s.get("field"), s.get("row")
        require(
            field in df and group in df and field != group and df[group].nunique() <= 40,
            "Select the recorded outcome and a separate grouping field with up to 40 levels.",
        )
        d = df[[field, group]].dropna()
        flag = str(s.get("value", "")).strip().casefold()
        values = d[field].astype("string").str.strip().str.casefold()
        require(
            flag and (values == flag).any(), "Enter an observed event value, such as Deceased or 1."
        )
        counts = (values == flag).groupby(d[group], observed=True).agg(["sum", "size"])
        return dict(
            event=flag,
            groups=[
                dict(
                    group=str(k),
                    events=int(row["sum"]),
                    records=int(row["size"]),
                    proportion=row["sum"] / row["size"],
                    wilson_95=list(proportion_confint(row["sum"], row["size"], method="wilson")),
                )
                for k, row in counts.iterrows()
            ],
            limitations="Unadjusted proportions among complete records. Intervals assume independent observations.",
        )
    if mode == "Admissions":
        dates = pd.to_datetime(df["admission_date"], errors="coerce")
        freq = s.get("frequency", "M")
        require(freq in ("D", "M", "Y"), "Choose daily, monthly or yearly summaries.")
        discharge = pd.to_datetime(df["discharge_date"], errors="coerce")
        summary = (
            pd.concat(
                [
                    dates.dt.to_period(freq).value_counts().rename("admissions"),
                    discharge.dt.to_period(freq).value_counts().rename("discharges"),
                ],
                axis=1,
            )
            .fillna(0)
            .sort_index()
        )
        rows = [
            dict(period=str(k), admissions=int(v.admissions), discharges=int(v.discharges))
            for k, v in summary.iterrows()
        ]
        return dict(
            periods=rows, basis="Observed hospital records. These are not population incidence rates."
        )
    if mode == "Capacity":
        beds = int(s["beds"])
        require(beds > 0, "Supply the actual bed capacity for this period.")
        start, end = pd.Timestamp(s["start"]), pd.Timestamp(s["end"])
        require(start < end, "Choose the first day and an exclusive end date.")
        a, b = pd.to_datetime(df["admission_date"]), pd.to_datetime(df["discharge_date"])
        days = int((end - start).days)
        require(days > 0, "Select at least one full day.")
        used = (b.clip(upper=end) - a.clip(lower=start)).dt.days.clip(lower=0).sum()
        exits = int(((b >= start) & (b < end)).sum())
        return dict(
            bed_days_used=used,
            available_bed_days=days * beds,
            unused_bed_days=days * beds - used,
            occupancy_percent=100 * used / (days * beds),
            turnover=exits / beds,
            limitations="Fixed bed count and midnight stays. Requires complete admission and discharge capture.",
        )
    if mode == "Forecast":
        from sklearn.linear_model import LinearRegression

        v = pd.to_datetime(df.admission_date).dt.to_period("M").value_counts().sort_index()
        require(len(v) >= 8, "At least eight observed months are required.")
        require(
            len(v) == v.index[-1].ordinal - v.index[0].ordinal + 1,
            "The forecast requires consecutive observed months.",
        )
        t = np.arange(len(v)).reshape(-1, 1)
        fit = LinearRegression().fit(t[:-3], v.to_numpy()[:-3])
        error = np.abs(fit.predict(t[-3:]) - v.to_numpy()[-3:]).mean()
        baseline = np.abs(v.to_numpy()[-3:] - v.iloc[-4]).mean()
        prediction = fit.fit(t, v.to_numpy()).predict([[len(t)]])[0]
        return dict(
            next_observed_month=str(v.index[-1] + 1),
            estimated_admissions=max(0, prediction),
            holdout_mae=error,
            last_value_mae=baseline,
            limitations="Illustrative linear trend for consecutive observed months. No seasonal or operational adjustments.",
        )
    if mode == "Breakdown":
        a, b = s["row"], s["column"]
        require(
            a != b and a in df and b in df and max(df[a].nunique(), df[b].nunique()) <= 40,
            "Choose distinct dimensions with at most 40 levels.",
        )
        table = pd.crosstab(df[a], df[b])
        return dict(
            counts=[
                dict(row=str(k), column=str(c), count=int(v), row_percent=100 * v / row.sum())
                for k, row in table.iterrows()
                for c, v in row.items()
            ],
            limitations="Within-dataset records only. A population denominator has not been supplied.",
        )
    require(
        mode in ("Incidence", "Prevalence", "Standardized rate") and s.get("confirmed"),
        "Confirm that the supplied population and case definitions align.",
    )
    fields = [s["cases"], s["denominator"]]
    if mode == "Standardized rate":
        fields.append(s["weight"])
    require(len(set(fields)) == len(fields), "Select separate counts, denominators and weights.")
    d = df[fields].apply(pd.to_numeric, errors="raise")
    require(
        not d.isna().any().any() and (d.iloc[:, 0] >= 0).all() and (d.iloc[:, 1] > 0).all(),
        "Every stratum needs observed counts and positive denominators.",
    )
    if mode == "Prevalence":
        require((d.iloc[:, 0] <= d.iloc[:, 1]).all(), "Prevalent cases cannot exceed population.")
    if mode == "Standardized rate":
        require(
            (d.iloc[:, 2] >= 0).all() and d.iloc[:, 2].sum() > 0,
            "Provide nonnegative standard population weights.",
        )
        rate = np.average(d.iloc[:, 0] / d.iloc[:, 1], weights=d.iloc[:, 2])
    else:
        rate = d.iloc[:, 0].sum() / d.iloc[:, 1].sum()
    return dict(
        indicator=mode,
        per_100000=rate * 100000,
        strata=len(d),
        limitations="Requires correctly defined, non-overlapping populations or person-time and case definitions.",
    )


def plan_workflow(df, settings, version, progress):
    stages = settings.get("stages", [])
    require(
        isinstance(stages, list) and len(stages) == len(set(stages)) and "Analysis" in stages,
        "The workflow must include Analysis and each step at most once.",
    )
    cfg = settings.get("analysis", {})
    require(
        settings.get("version") in (None, version),
        "The dataset version changed. Review and rebind the workflow.",
    )
    log = []
    results = {
        "software": VERSION,
        "version": version,
        "settings": settings,
        "input_records": len(df),
        "seed": cfg.get("seed", 42),
        "log": log,
    }
    for i, step in enumerate(stages):
        progress(step, int(100 * i / len(stages)))
        if step in ("Cohort", "Clean"):
            require("analysis" not in results, "Filtering and cleaning must precede analysis.")
        if step == "Quality":
            fields = profile(df)
            results["quality"] = dict(
                missing=sum(x["missing"] for x in fields),
                duplicate_rows=int(df.duplicated().sum()),
                columns=len(fields),
            )
        elif step == "Cohort":
            df = cohort(df, settings.get("filters", []))
            require(len(df) > 0, "No records meet the cohort criteria.")
        elif step == "Clean":
            df, results["changes"] = transform(df, settings["steps"])
            if (
                cfg.get("method") in METHODS["Held-out prediction"]
                or settings.get("figure", {}).get("kind") in ("ROC", "Precision-recall")
                and "Figure" in stages
            ):
                require(
                    all(
                        v["method"] in {"trim", "mask", "difference", "ratio", "sum", "scale"}
                        for v in settings["steps"]
                    ),
                    "Avoid learning transformations on the full cohort before splitting prediction data.",
                )
        elif step == "Analysis":
            results["analysis"] = run_method(df, cfg)
        elif step == "Figure":
            from .figures import stream
            import base64

            require("analysis" in results, "Place the figure after analysis.")
            results["figure"] = base64.b64encode(
                stream(df, settings["figure"], "png", True).read()
            ).decode()
        elif step == "Report":
            require("analysis" in results and i == len(stages) - 1, "Report must be the final stage.")
            results["summary"] = (
                f"{cfg['method']} ran on a cohort of {len(df):,} records. Review assumptions and missing observations before interpretation."
            )
        else:
            raise ValueError("Unknown stage")
        log.append(dict(step=step, records=len(df), fields=len(df.columns), status="completed"))
    progress("Completed", 100)
    return results
