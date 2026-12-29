
import pandas as pd
import numpy as np


AGE_BINS = [0, 17, 29, 44, 59, 74, 120]
AGE_LABELS = ["0-17", "18-29", "30-44", "45-59", "60-74", "75-120"]


def _numeric(series):
    return pd.to_numeric(series, errors="coerce")


def _valid_categories(series):
    values = series.astype("string").str.strip()
    return values[values.notna() & values.ne("")]


def _coverage(series):
    if len(series) == 0:
        return 0.0

    valid = series.notna()

    if series.dtype == "object" or isinstance(series.dtype, pd.StringDtype):
        valid = valid & series.astype("string").str.strip().ne("")

    return round(float(valid.sum() / len(series) * 100), 2)


def _distribution(series):
    counts = _valid_categories(series).value_counts()

    return [
        {"category": str(category), "count": int(count)}
        for category, count in counts.items()
    ]


def _grouped_average(df, group_column, value_column, output_name):
    working = df[[group_column, value_column]].copy()
    working[group_column] = working[group_column].astype("string").str.strip()
    working[value_column] = _numeric(working[value_column])

    working = working[
        working[group_column].notna()
        & working[group_column].ne("")
        & working[value_column].notna()
    ]

    if value_column in ("treatment_cost", "length_of_stay"):
        working = working[working[value_column] >= 0]

    grouped = working.groupby(group_column)[value_column].agg(
        records="count",
        average="mean"
    ).reset_index()

    return [
        {
            output_name: str(row[group_column]),
            "records": int(row["records"]),
            "average_cost" if value_column == "treatment_cost" else "average_stay":
                round(float(row["average"]), 2)
        }
        for _, row in grouped.iterrows()
    ]


def analyze_research(df):
    """
    Generate descriptive research analytics from the active healthcare dataset.

    This function does not modify the input DataFrame and does not make
    diagnostic, causal, or population-prevalence claims.
    """

    if df is None or df.empty:
        raise ValueError("The active dataset is empty.")

    required = {
        "age",
        "diagnosis",
        "department",
        "treatment_cost",
        "length_of_stay",
        "admission_date",
        "readmitted",
        "outcome"
    }

    missing = required.difference(df.columns)

    if missing:
        raise ValueError(
            "Research analysis requires these columns: "
            + ", ".join(sorted(missing))
        )

    total_records = len(df)

    age = _numeric(df["age"])
    valid_age = age[age.between(0, 120)]

    cost = _numeric(df["treatment_cost"])
    valid_cost = cost[cost >= 0]

    stay = _numeric(df["length_of_stay"])
    valid_stay = stay[stay >= 0]

    diagnosis = _valid_categories(df["diagnosis"])
    department = _valid_categories(df["department"])

    readmission = _numeric(df["readmitted"])
    valid_readmission = readmission[readmission.isin([0, 1])]

    # Overall summary
    summary = {
        "total_records": int(total_records),
        "unique_diagnoses": int(diagnosis.nunique()),
        "average_age": (
            round(float(valid_age.mean()), 2)
            if not valid_age.empty else None
        ),
        "average_treatment_cost": (
            round(float(valid_cost.mean()), 2)
            if not valid_cost.empty else None
        ),
        "average_length_of_stay": (
            round(float(valid_stay.mean()), 2)
            if not valid_stay.empty else None
        ),
        "readmission_rate": (
            round(float(valid_readmission.mean() * 100), 2)
            if not valid_readmission.empty else None
        )
    }

    # Age cohort analysis
    age_df = pd.DataFrame({
        "age": age,
        "diagnosis": df["diagnosis"],
        "treatment_cost": cost,
        "length_of_stay": stay
    })

    age_df = age_df[age_df["age"].between(0, 120)].copy()
    age_df["age_group"] = pd.cut(
        age_df["age"],
        bins=AGE_BINS,
        labels=AGE_LABELS,
        include_lowest=True
    )

    age_cohorts = []

    for group in AGE_LABELS:
        cohort = age_df[age_df["age_group"] == group]

        age_cohorts.append({
            "age_group": group,
            "records": int(len(cohort)),
            "average_cost": (
                round(float(cohort.loc[
                    cohort["treatment_cost"] >= 0, "treatment_cost"
                ].mean()), 2)
                if (cohort["treatment_cost"] >= 0).any()
                else None
            ),
            "average_stay": (
                round(float(cohort.loc[
                    cohort["length_of_stay"] >= 0, "length_of_stay"
                ].mean()), 2)
                if (cohort["length_of_stay"] >= 0).any()
                else None
            )
        })

    # Diagnosis and department cost analysis
    cost_by_diagnosis = _grouped_average(
        df, "diagnosis", "treatment_cost", "diagnosis"
    )

    cost_by_department = _grouped_average(
        df, "department", "treatment_cost", "department"
    )

    # Add average length of stay to cost comparison tables
    stay_by_diagnosis = _grouped_average(
        df, "diagnosis", "length_of_stay", "diagnosis"
    )

    stay_by_department = _grouped_average(
        df, "department", "length_of_stay", "department"
    )

    diagnosis_stay_lookup = {
        item["diagnosis"]: item["average_stay"]
        for item in stay_by_diagnosis
    }

    department_stay_lookup = {
        item["department"]: item["average_stay"]
        for item in stay_by_department
    }

    for item in cost_by_diagnosis:
        item["average_stay"] = diagnosis_stay_lookup.get(
            item["diagnosis"]
        )

    for item in cost_by_department:
        item["average_stay"] = department_stay_lookup.get(
            item["department"]
        )

    # Monthly admission trends
    dates = pd.to_datetime(df["admission_date"], errors="coerce", dayfirst=True)

    monthly_df = pd.DataFrame({"date": dates})
    monthly_df = monthly_df.dropna(subset=["date"])

    if monthly_df.empty:
        monthly_trends = []
    else:
        monthly_df["month"] = monthly_df["date"].dt.to_period("M")
        monthly_counts = monthly_df.groupby("month").size().sort_index()

        monthly_trends = [
            {
                "month": str(month),
                "admissions": int(count)
            }
            for month, count in monthly_counts.items()
        ]

    # Diagnosis-wise readmission analysis
    readmission_df = pd.DataFrame({
        "diagnosis": df["diagnosis"].astype("string").str.strip(),
        "readmitted": readmission
    })

    readmission_df = readmission_df[
        readmission_df["diagnosis"].notna()
        & readmission_df["diagnosis"].ne("")
        & readmission_df["readmitted"].isin([0, 1])
    ]

    diagnosis_readmissions = []

    for name, group in readmission_df.groupby("diagnosis"):
        rate = float(group["readmitted"].mean() * 100)

        diagnosis_readmissions.append({
            "diagnosis": str(name),
            "valid_records": int(len(group)),
            "readmitted": int(group["readmitted"].sum()),
            "readmission_rate": round(rate, 2)
        })

    diagnosis_readmissions.sort(
        key=lambda item: item["readmission_rate"],
        reverse=True
    )

    # Diagnosis-wise outcome distribution
    outcome_df = pd.DataFrame({
        "diagnosis": df["diagnosis"].astype("string").str.strip(),
        "outcome": df["outcome"].astype("string").str.strip()
    })

    outcome_df = outcome_df[
        outcome_df["diagnosis"].notna()
        & outcome_df["diagnosis"].ne("")
        & outcome_df["outcome"].notna()
        & outcome_df["outcome"].ne("")
    ]

    if outcome_df.empty:
        diagnosis_outcomes = []
    else:
        outcome_counts = pd.crosstab(
            outcome_df["diagnosis"],
            outcome_df["outcome"]
        )

        diagnosis_outcomes = []

        for diagnosis_name, row in outcome_counts.iterrows():
            record = {
                "diagnosis": str(diagnosis_name),
                "total_records": int(row.sum())
            }

            for outcome_name in ["Recovered", "Stable", "Critical", "Deceased"]:
                record[outcome_name] = int(row.get(outcome_name, 0))

            diagnosis_outcomes.append(record)

    # Data coverage
    coverage = {
        "age": _coverage(age.where(age.between(0, 120))),
        "diagnosis": _coverage(df["diagnosis"]),
        "department": _coverage(df["department"]),
        "treatment_cost": _coverage(cost.where(cost >= 0)),
        "length_of_stay": _coverage(stay.where(stay >= 0)),
        "admission_date": _coverage(dates),
        "readmission": round(
            float(readmission.isin([0, 1]).sum() / total_records * 100), 2
        ),
        "outcome": _coverage(df["outcome"])
    }

    return {
        "summary": summary,
        "diagnosis_distribution": _distribution(df["diagnosis"]),
        "department_distribution": _distribution(df["department"]),
        "age_cohorts": age_cohorts,
        "cost_by_diagnosis": cost_by_diagnosis,
        "monthly_trends": monthly_trends,
        "cost_by_department": cost_by_department,
        "diagnosis_readmissions": diagnosis_readmissions,
        "diagnosis_outcomes": diagnosis_outcomes,
        "coverage": coverage
    }


if __name__ == "__main__":
    from analytics.preprocessing import load_dataset, preprocess_data

    raw_df = load_dataset()
    cleaned_df, issues_df, quality_report = preprocess_data(raw_df)

    result = analyze_research(cleaned_df)

    print("\nRESEARCH ANALYTICS SUMMARY")
    print(result["summary"])

    print("\nDIAGNOSIS DISTRIBUTION")
    print(result["diagnosis_distribution"])

    print("\nDIAGNOSIS READMISSIONS")
    print(result["diagnosis_readmissions"])

    print("\nDATA COVERAGE")
    print(result["coverage"])
