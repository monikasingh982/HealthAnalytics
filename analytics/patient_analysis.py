
import pandas as pd
import numpy as np


AGE_BINS = [0, 17, 29, 44, 59, 74, 120]

AGE_LABELS = [
    "0-17",
    "18-29",
    "30-44",
    "45-59",
    "60-74",
    "75-120"
]


def _percentage(count, total):
    if total == 0:
        return 0.0
    return round((count / total) * 100, 2)


def _safe_number(value, decimals=2):
    if pd.isna(value):
        return None
    return round(float(value), decimals)


def analyze_demographics(df):

    if "age" not in df.columns or "gender" not in df.columns:
        raise ValueError("Required demographic columns are missing.")

    if df.empty:
        raise ValueError("Dataset is empty.")

    data = df.copy()

    total_records = len(data)

    # --------------------------------------------------
    # 1. AGE VALIDATION
    # --------------------------------------------------

    data["_age"] = pd.to_numeric(data["age"], errors="coerce")

    valid_age = data["_age"].between(0, 120, inclusive="both")
    data["_age"] = data["_age"].where(valid_age)

    age = data["_age"].dropna()

    if age.empty:
        raise ValueError("No valid age values available.")

    data["_age_group"] = pd.cut(
        data["_age"],
        bins=AGE_BINS,
        labels=AGE_LABELS,
        include_lowest=True
    )

    # --------------------------------------------------
    # 2. AGE STATISTICS
    # --------------------------------------------------

    age_statistics = {
        "mean_age": _safe_number(age.mean()),
        "median_age": _safe_number(age.median()),
        "standard_deviation": _safe_number(age.std()),
        "minimum_age": int(age.min()),
        "maximum_age": int(age.max()),
        "valid_age_records": int(len(age)),
        "invalid_age_records": int(total_records - len(age))
    }

    # --------------------------------------------------
    # 3. GENDER DISTRIBUTION
    # --------------------------------------------------

    gender = data["gender"].fillna("Missing").astype(str).str.strip()
    gender = gender.replace("", "Missing")

    gender_counts = gender.value_counts()

    gender_distribution = [
        {
            "category": str(category),
            "count": int(count),
            "percentage": _percentage(count, total_records)
        }
        for category, count in gender_counts.items()
    ]

    # --------------------------------------------------
    # 4. AGE GROUP DISTRIBUTION
    # --------------------------------------------------

    age_counts = (
        data["_age_group"]
        .value_counts()
        .reindex(AGE_LABELS, fill_value=0)
    )

    age_distribution = [
        {
            "age_group": label,
            "count": int(age_counts[label]),
            "percentage": _percentage(age_counts[label], len(age))
        }
        for label in AGE_LABELS
    ]

    # --------------------------------------------------
    # 5. AGE GROUP VS GENDER
    # --------------------------------------------------

    age_gender_analysis = []

    valid_demographics = data.dropna(subset=["_age_group"]).copy()
    valid_demographics["_gender"] = gender.loc[
        valid_demographics.index
    ]

    gender_age_counts = pd.crosstab(
        valid_demographics["_age_group"],
        valid_demographics["_gender"]
    )

    for age_group in AGE_LABELS:
        if age_group not in gender_age_counts.index:
            continue

        row = {
            "age_group": age_group,
            "total_records": int(gender_age_counts.loc[age_group].sum()),
            "gender_distribution": [
                {
                    "gender": str(gender_name),
                    "count": int(count)
                }
                for gender_name, count in gender_age_counts.loc[
                    age_group
                ].items()
            ]
        }

        age_gender_analysis.append(row)

    # --------------------------------------------------
    # 6. DEPARTMENT-WISE DEMOGRAPHICS
    # --------------------------------------------------

    department_demographics = []

    if "department" in data.columns:

        department_data = data.dropna(subset=["department"]).copy()

        for department, group in department_data.groupby(
            "department",
            observed=False
        ):

            department_ages = group["_age"].dropna()

            department_demographics.append({
                "department": str(department),
                "total_records": int(len(group)),
                "valid_age_records": int(len(department_ages)),
                "average_age": _safe_number(
                    department_ages.mean()
                ),
                "median_age": _safe_number(
                    department_ages.median()
                ),
                "percentage_of_records": _percentage(
                    len(group), total_records
                )
            })

    # --------------------------------------------------
    # 7. AGE GROUP VS LENGTH OF STAY
    # --------------------------------------------------

    age_stay_analysis = []

    if "length_of_stay" in data.columns:

        data["_stay"] = pd.to_numeric(
            data["length_of_stay"],
            errors="coerce"
        )

        valid_stay = data["_stay"].ge(0)

        stay_data = data[
            data["_age_group"].notna() & valid_stay
        ]

        for age_group in AGE_LABELS:

            group = stay_data[
                stay_data["_age_group"] == age_group
            ]

            if group.empty:
                continue

            age_stay_analysis.append({
                "age_group": age_group,
                "records": int(len(group)),
                "average_stay": _safe_number(
                    group["_stay"].mean()
                ),
                "median_stay": _safe_number(
                    group["_stay"].median()
                ),
                "maximum_stay": _safe_number(
                    group["_stay"].max()
                )
            })

    # --------------------------------------------------
    # 8. ADMISSION PATTERNS BY AGE GROUP
    # --------------------------------------------------

    admission_patterns = []

    if "admission_type" in data.columns:

        admission_data = data.dropna(
            subset=["_age_group", "admission_type"]
        )

        admission_counts = (
            admission_data.groupby(
                ["_age_group", "admission_type"],
                observed=False
            )
            .size()
            .reset_index(name="count")
        )

        for age_group in AGE_LABELS:

            group = admission_counts[
                admission_counts["_age_group"] == age_group
            ]

            group_total = int(group["count"].sum())

            for _, row in group.iterrows():

                admission_patterns.append({
                    "age_group": age_group,
                    "admission_type": str(row["admission_type"]),
                    "count": int(row["count"]),
                    "percentage": _percentage(
                        int(row["count"]),
                        group_total
                    )
                })

    # --------------------------------------------------
    # 9. DATA COVERAGE
    # --------------------------------------------------

    coverage_columns = {
        "age_coverage": "age",
        "gender_coverage": "gender",
        "department_coverage": "department",
        "length_of_stay_coverage": "length_of_stay",
        "admission_type_coverage": "admission_type"
    }

    data_coverage = {}

    for metric, column in coverage_columns.items():

        if column not in data.columns:
            data_coverage[metric] = None
            continue

        if column == "age":
            valid_count = int(data["_age"].notna().sum())
        elif column == "length_of_stay" and "_stay" in data.columns:
            valid_count = int(data["_stay"].ge(0).sum())
        else:
            valid_count = int(
                data[column].notna().sum()
            )

        data_coverage[metric] = _percentage(
            valid_count,
            total_records
        )

    # --------------------------------------------------
    # 10. FINAL RESPONSE
    # --------------------------------------------------

    return {
        # Existing fields - preserved
        "total_records": int(total_records),
        "valid_age_records": int(len(age)),
        "age_statistics": age_statistics,
        "gender_distribution": gender_distribution,
        "age_distribution": age_distribution,

        # New analytical fields
        "age_gender_analysis": age_gender_analysis,
        "department_demographics": department_demographics,
        "age_stay_analysis": age_stay_analysis,
        "admission_patterns": admission_patterns,
        "data_coverage": data_coverage
    }


if __name__ == "__main__":

    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent

    data_path = (
        project_root
        / "data"
        / "cleaned_healthcare_data.csv"
    )

    df = pd.read_csv(data_path)

    results = analyze_demographics(df)

    print("\nPATIENT DEMOGRAPHIC INTELLIGENCE")
    print("=" * 55)

    for section, content in results.items():

        print(f"\n{section.upper().replace('_', ' ')}")
        print("-" * 45)

        if isinstance(content, list):
            for item in content:
                print(item)
        else:
            print(content)
