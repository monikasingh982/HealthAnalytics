
import numpy as np
import pandas as pd

from scipy import stats


DEFAULT_NUMERIC_COLUMNS = [
    "age",
    "treatment_cost",
    "length_of_stay",
]

DEFAULT_GROUP_COLUMNS = [
    "diagnosis",
    "department",
    "gender",
]


def _safe_number(value, digits=6):
    """Convert a numeric result to a JSON-friendly Python number."""
    if value is None:
        return None

    try:
        value = float(value)

        if not np.isfinite(value):
            return None

        return value if digits is None else round(value, digits)

    except (TypeError, ValueError):
        return None


def _clean_numeric(series):
    values = pd.to_numeric(series, errors="coerce")
    values = values.replace([np.inf, -np.inf], np.nan)
    return values.dropna().astype(float)


def distribution(values):
    """Summarize finite observations without returning patient-level rows."""
    if not len(values):
        return {"sample_size": 0, "counts": [], "edges": []}
    low, q1, median, q3, high = np.percentile(values, [0, 25, 50, 75, 100])
    bins = min(20, len(np.unique(values)))
    counts, edges = np.histogram(values, bins=bins)
    return {
        "sample_size": len(values),
        "mean": _safe_number(np.mean(values)),
        "standard_deviation": _safe_number(np.std(values, ddof=1)) if len(values) > 1 else None,
        "minimum": float(low), "q1": float(q1), "median": float(median),
        "q3": float(q3), "maximum": float(high),
        "counts": counts.tolist(),
        "edges": edges.tolist(),
    }


def describe_group(name, values):
    summary = {"name": str(name), **distribution(values)}
    # Estimate density only for non-binary data. Limit working memory per group.
    if len(summary["counts"]) > 2:
        grid = np.linspace(summary["minimum"], summary["maximum"], 64)
        bandwidth = np.std(values, ddof=1) * len(values) ** (-0.2)
        density = np.zeros_like(grid)
        for start in range(0, len(values), 2048):
            z = (grid[:, None] - values[start:start + 2048]) / bandwidth
            density += np.exp(-0.5 * z ** 2).sum(axis=1)
        if density.max() > 0:
            summary["density"] = (density / density.max()).round(5).tolist()
    return summary


def describe_distributions(df, columns):
    return {
        name: distribution(_clean_numeric(df[name]).to_numpy())
        for name in columns
    }


def _clean_grouped_data(df, group_column, value_column):
    working = df[[group_column, value_column]].copy()

    working[group_column] = (
        working[group_column]
        .astype("string")
        .str.strip()
    )

    working[value_column] = pd.to_numeric(
        working[value_column],
        errors="coerce"
    )

    working[value_column] = working[value_column].replace(
        [np.inf, -np.inf],
        np.nan
    )

    working = working.dropna(
        subset=[group_column, value_column]
    )

    working = working[working[group_column] != ""]

    return working


def _correlation_confidence_interval(r, n, confidence=0.95):
    """Fisher z-transformation confidence interval for Pearson r."""
    if n <= 3 or abs(r) >= 1:
        return None

    alpha = 1 - confidence
    z_critical = stats.norm.ppf(1 - alpha / 2)

    clipped_r = np.clip(r, -0.999999, 0.999999)

    fisher_z = np.arctanh(clipped_r)
    standard_error = 1 / np.sqrt(n - 3)

    lower_z = fisher_z - z_critical * standard_error
    upper_z = fisher_z + z_critical * standard_error

    return [
        _safe_number(np.tanh(lower_z)),
        _safe_number(np.tanh(upper_z)),
    ]


def adjust_p_values(p_values, method="fdr_bh"):
    """
    Adjust p-values for multiple hypothesis testing.

    Supported methods:
        fdr_bh: Benjamini-Hochberg false discovery rate
        holm: Holm-Bonferroni family-wise error correction
    """
    values = np.asarray(p_values, dtype=float)
    adjusted = np.full(len(values), np.nan)

    valid_indices = np.where(
        np.isfinite(values) & (values >= 0) & (values <= 1)
    )[0]

    if len(valid_indices) == 0:
        return adjusted.tolist()

    valid_values = values[valid_indices]
    order = np.argsort(valid_values)
    sorted_values = valid_values[order]
    m = len(sorted_values)

    if method == "fdr_bh":
        ranks = np.arange(1, m + 1)
        sorted_adjusted = sorted_values * m / ranks

        sorted_adjusted = np.minimum.accumulate(
            sorted_adjusted[::-1]
        )[::-1]

    elif method == "holm":
        ranks = np.arange(m, 0, -1)
        sorted_adjusted = sorted_values * ranks

        sorted_adjusted = np.maximum.accumulate(
            sorted_adjusted
        )

    else:
        raise ValueError("Unsupported p-value correction method.")

    sorted_adjusted = np.clip(sorted_adjusted, 0, 1)

    restored = np.empty(m)
    restored[order] = sorted_adjusted

    adjusted[valid_indices] = restored

    return adjusted.tolist()


def apply_multiple_testing_correction(results):
    """Add FDR-adjusted p-values to correlation and group test results."""

    correlation = (results.get("correlation_analysis") or {}).get("correlations", [])

    for method in ["pearson", "spearman"]:
        entries = [
            item for item in correlation
            if item.get(f"{method}_p_value") is not None
        ]

        adjusted = adjust_p_values(
            [item[f"{method}_p_value"] for item in entries],
            method="fdr_bh"
        )

        for item, value in zip(entries, adjusted):
            item[f"{method}_fdr_p_value"] = _safe_number(value, None)

    comparisons = (results.get("group_comparisons") or {}).get("comparisons", [])

    test_names = [
        "welch_t_test",
        "mann_whitney_u",
        "one_way_anova",
        "kruskal_wallis",
        "levene_variance_test",
    ]

    for test_name in test_names:
        entries = []

        for comparison in comparisons:
            analysis = comparison.get("analysis")

            if not analysis:
                continue

            test = analysis.get("tests", {}).get(test_name)

            if test and test.get("p_value") is not None:
                entries.append(test)

        adjusted = adjust_p_values(
            [item["p_value"] for item in entries],
            method="fdr_bh"
        )

        for item, value in zip(entries, adjusted):
            item["fdr_p_value"] = _safe_number(value, None)

    for key in ("correlation_analysis", "group_comparisons"):
        if results.get(key):
            results[key]["method_notes"].append(
                "Benjamini-Hochberg FDR adjustment is applied separately per test family."
            )

    return results

def analyze_correlations(
    df,
    columns=None,
    confidence=0.95,
):
    """
    Calculate pairwise Pearson and Spearman correlations.

    Each pair uses its own complete observations.
    """

    if df is None or df.empty:
        raise ValueError("Cannot calculate correlations on an empty dataset.")

    if not 0 < confidence < 1:
        raise ValueError("Confidence level must be between 0 and 1.")

    columns = columns or DEFAULT_NUMERIC_COLUMNS

    available = [
        column for column in columns
        if column in df.columns
    ]

    if len(available) < 2:
        raise ValueError(
            "At least two available numeric columns are required."
        )

    results = []

    for i, first_column in enumerate(available):
        for second_column in available[i + 1:]:

            pair = pd.DataFrame({
                "x": pd.to_numeric(
                    df[first_column], errors="coerce"
                ),
                "y": pd.to_numeric(
                    df[second_column], errors="coerce"
                ),
            })

            pair = pair.replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            n = len(pair)

            result = {
                "variable_1": first_column,
                "variable_2": second_column,
                "sample_size": int(n),
                "pearson": None,
                "pearson_p_value": None,
                "pearson_ci": None,
                "spearman": None,
                "spearman_p_value": None,
                "interpretation": "Insufficient data",
            }

            if n < 3:
                results.append(result)
                continue

            x = pair["x"].to_numpy()
            y = pair["y"].to_numpy()

            if np.std(x) == 0 or np.std(y) == 0:
                result["interpretation"] = (
                    "Correlation undefined because a variable is constant."
                )
                results.append(result)
                continue

            pearson = stats.pearsonr(x, y)
            spearman = stats.spearmanr(x, y)

            r = float(pearson.statistic)

            result.update({
                "pearson": _safe_number(r),
                "pearson_p_value": _safe_number(pearson.pvalue, None),
                "pearson_ci": _correlation_confidence_interval(
                    r, n, confidence
                ),
                "spearman": _safe_number(spearman.statistic),
                "spearman_p_value": _safe_number(spearman.pvalue, None),
                "interpretation": (
                    "Positive association"
                    if r > 0
                    else "Negative association"
                    if r < 0
                    else "No linear association"
                ),
            })

            results.append(result)

    return {
        "confidence_level": confidence,
        "variables_analysed": available,
        "total_pairs": len(results),
        "correlations": results,
        "method_notes": [
            "Pearson measures linear association.",
            "Spearman measures monotonic rank association.",
            "Pearson confidence intervals use Fisher's z transformation.",
            "Pairwise complete observations are used.",
            "Correlations do not establish causation.",
        ],
    }


def _mean_difference_ci(first, second, confidence=0.95):
    """Welch confidence interval for the difference in group means."""
    n1, n2 = len(first), len(second)

    if n1 < 2 or n2 < 2:
        return None

    mean_difference = np.mean(first) - np.mean(second)

    variance_1 = np.var(first, ddof=1)
    variance_2 = np.var(second, ddof=1)

    component_1 = variance_1 / n1
    component_2 = variance_2 / n2

    standard_error = np.sqrt(component_1 + component_2)

    denominator = (
        (component_1 ** 2) / (n1 - 1)
        + (component_2 ** 2) / (n2 - 1)
    )

    if denominator == 0:
        degrees_freedom = n1 + n2 - 2
    else:
        degrees_freedom = (
            (component_1 + component_2) ** 2
        ) / denominator

    critical = stats.t.ppf(
        1 - (1 - confidence) / 2,
        degrees_freedom
    )

    margin = critical * standard_error

    return [
        _safe_number(mean_difference - margin),
        _safe_number(mean_difference + margin),
    ]


def _two_group_analysis(groups, confidence):
    first_name, first = groups[0]
    second_name, second = groups[1]

    t_result = stats.ttest_ind(
        first,
        second,
        equal_var=False,
        nan_policy="omit"
    )

    mw_result = stats.mannwhitneyu(
        first,
        second,
        alternative="two-sided"
    )

    n1, n2 = len(first), len(second)

    pooled_scale = np.sqrt(
        (np.var(first, ddof=1) + np.var(second, ddof=1)) / 2
    )

    if pooled_scale > 0:
        cohen_d = (np.mean(first) - np.mean(second)) / pooled_scale
    else:
        cohen_d = None

    rank_biserial = (
        1 - (2 * float(mw_result.statistic) / (n1 * n2))
    )

    return {
        "tests": {
            "welch_t_test": {
                "statistic": _safe_number(t_result.statistic),
                "p_value": _safe_number(t_result.pvalue, None),
            },
            "mann_whitney_u": {
                "statistic": _safe_number(mw_result.statistic),
                "p_value": _safe_number(mw_result.pvalue, None),
            },
        },
        "mean_difference": _safe_number(
            np.mean(first) - np.mean(second)
        ),
        "mean_difference_ci": _mean_difference_ci(
            first, second, confidence
        ),
        "effect_sizes": {
            "cohens_d": _safe_number(cohen_d),
            "rank_biserial_correlation": _safe_number(rank_biserial),
        },
        "comparison_order": (
            f"{first_name} minus {second_name}"
        ),
    }


def _pairwise_posthoc(groups):
    """
    Exploratory pairwise comparisons using Welch's t-test
    and Mann-Whitney U, with Holm correction within each
    family of pairwise tests.
    """

    comparisons = []

    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            name_1, first = groups[i]
            name_2, second = groups[j]

            welch = stats.ttest_ind(
                first,
                second,
                equal_var=False
            )

            mann_whitney = stats.mannwhitneyu(
                first,
                second,
                alternative="two-sided"
            )

            comparisons.append({
                "group_1": str(name_1),
                "group_2": str(name_2),
                "n_1": int(len(first)),
                "n_2": int(len(second)),
                "mean_difference": _safe_number(
                    np.mean(first) - np.mean(second)
                ),
                "welch_t_p_value": _safe_number(welch.pvalue, None),
                "mann_whitney_p_value": _safe_number(
                    mann_whitney.pvalue, None
                ),
            })

    for key in ["welch_t_p_value", "mann_whitney_p_value"]:
        adjusted = adjust_p_values(
            [item[key] for item in comparisons],
            method="holm"
        )

        for item, value in zip(comparisons, adjusted):
            item[key.replace("_p_value", "_holm_p_value")] = (
                _safe_number(value, None)
            )

    return comparisons

def _multiple_group_analysis(groups):
    arrays = [values for _, values in groups]

    anova = stats.f_oneway(*arrays)
    kruskal = stats.kruskal(*arrays)

    overall_mean = np.mean(np.concatenate(arrays))

    between_sum = sum(
        len(values) * (np.mean(values) - overall_mean) ** 2
        for values in arrays
    )

    total_sum = sum(
        np.sum((values - overall_mean) ** 2)
        for values in arrays
    )

    eta_squared = (
        between_sum / total_sum
        if total_sum > 0 else None
    )

    total_n = sum(len(values) for values in arrays)
    number_groups = len(arrays)

    epsilon_squared = (
        (float(kruskal.statistic) - number_groups + 1)
        / (total_n - number_groups)
        if total_n > number_groups else None
    )

    levene = stats.levene(*arrays, center="median")

    return {
        "tests": {
            "one_way_anova": {
                "statistic": _safe_number(anova.statistic),
                "p_value": _safe_number(anova.pvalue, None),
            },
            "kruskal_wallis": {
                "statistic": _safe_number(kruskal.statistic),
                "p_value": _safe_number(kruskal.pvalue, None),
            },
            "levene_variance_test": {
                "statistic": _safe_number(levene.statistic),
                "p_value": _safe_number(levene.pvalue, None),
            },
        },
        "effect_sizes": {
            "eta_squared": _safe_number(eta_squared),
            "epsilon_squared": _safe_number(epsilon_squared),
        },
        "post_hoc_tests_performed": True,
        "post_hoc": _pairwise_posthoc(groups),
        "post_hoc_method": "Pairwise Welch t-test and Mann-Whitney U with Holm correction",
    }


def analyze_group_comparisons(
    df,
    numeric_columns=None,
    group_columns=None,
    confidence=0.95,
    minimum_group_size=2,
):
    """
    Compare numeric variables across categorical groups.

    Two groups:
        Welch independent t-test and Mann-Whitney U.

    Three or more groups:
        One-way ANOVA and Kruskal-Wallis.

    Multi-group comparisons include Holm-adjusted pairwise tests.
    """

    if df is None or df.empty:
        raise ValueError("Cannot compare groups in an empty dataset.")

    if not 0 < confidence < 1:
        raise ValueError("Confidence level must be between 0 and 1.")

    if minimum_group_size < 2:
        raise ValueError("Minimum group size must be at least 2.")

    numeric_columns = numeric_columns or DEFAULT_NUMERIC_COLUMNS
    group_columns = group_columns or DEFAULT_GROUP_COLUMNS

    available_numeric = [
        column for column in numeric_columns
        if column in df.columns
    ]

    available_groups = [
        column for column in group_columns
        if column in df.columns
    ]

    comparisons = []

    for group_column in available_groups:
        for numeric_column in available_numeric:
            # Binary columns can be selected in both roles. Skip only the self-pair.
            if group_column == numeric_column:
                continue

            working = _clean_grouped_data(
                df,
                group_column,
                numeric_column
            )

            grouped = working.groupby(
                group_column,
                observed=True
            )[numeric_column]

            groups = [
                (name, values.to_numpy(dtype=float))
                for name, values in grouped
                if len(values) >= minimum_group_size
            ]

            comparison = {
                "group_variable": group_column,
                "numeric_variable": numeric_column,
                "number_of_groups": len(groups),
                "status": "completed",
                "analysis": None,
            }

            if len(groups) < 2:
                comparison["status"] = "insufficient_groups"
                comparison["message"] = (
                    "At least two groups with sufficient observations "
                    "are required."
                )

            elif any(np.std(values, ddof=1) == 0 for _, values in groups):
                comparison["status"] = "constant_group"
                comparison["message"] = (
                    "At least one group has zero variance. "
                    "Statistical comparison was skipped."
                )

            elif len(groups) == 2:
                comparison["analysis"] = _two_group_analysis(
                    groups, confidence
                )

            else:
                comparison["analysis"] = _multiple_group_analysis(
                    groups
                )

            if comparison["analysis"]:
                comparison["analysis"]["groups"] = [
                    describe_group(name, values)
                    for name, values in groups
                ]
            comparisons.append(comparison)

    return {
        "confidence_level": confidence,
        "minimum_group_size": minimum_group_size,
        "comparisons_performed": len(comparisons),
        "comparisons": comparisons,
        "method_notes": [
            "Welch's t-test compares two independent group means.",
            "Mann-Whitney U compares two independent distributions.",
            "One-way ANOVA compares means across multiple groups.",
            "Kruskal-Wallis compares distributions across multiple groups.",
            "Levene's test evaluates equality of group variances.",
            "ANOVA assumes independent observations and approximately "
            "normal residuals; equal variances should also be assessed.",
            "Kruskal-Wallis does not automatically identify which "
            "specific groups differ.",
            "Pairwise Welch and Mann-Whitney tests use Holm adjustment within each comparison.",
        ],
    }


def analyze_statistical_research(df):
    """Run the initial complete statistical research workflow."""

    if df is None or df.empty:
        raise ValueError("The dataset contains no records.")
    results = {
        "status": "success",
        "dataset_records": int(len(df)),
        "distributions": describe_distributions(df, DEFAULT_NUMERIC_COLUMNS),
        "correlation_analysis": analyze_correlations(df),
        "group_comparisons": analyze_group_comparisons(df),
        "disclaimer": (
            "Exploratory statistical analysis of the supplied dataset. "
            "Results do not establish causation or clinical significance."
        ),
    }

    results = apply_multiple_testing_correction(results)

    return results

if __name__ == "__main__":
    from analytics.preprocessing import load_dataset, preprocess_data

    raw_df = load_dataset()
    cleaned_df, issues_df, quality_report = preprocess_data(raw_df)

    results = analyze_statistical_research(cleaned_df)

    print("\nSTATISTICAL RESEARCH ANALYSIS")
    print("Records:", results["dataset_records"])

    print("\nCORRELATIONS")
    for item in results["correlation_analysis"]["correlations"]:
        print(item)

    print("\nGROUP COMPARISONS")
    for item in results["group_comparisons"]["comparisons"]:
        print(
            item["group_variable"],
            item["numeric_variable"],
            item["status"]
        )

        if item["analysis"]:
            print(item["analysis"]["tests"])

    print("\nSTATISTICAL ANALYSIS COMPLETED")
