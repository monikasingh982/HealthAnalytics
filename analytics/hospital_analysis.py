
import pandas as pd


# ============================================================
# HOSPITAL UTILIZATION ANALYTICS
# ============================================================

def analyze_hospital_utilization(df):
    """
    Generate descriptive hospital utilization analytics.

    Supports:
    - Department workload and cost analysis
    - Length-of-stay analysis
    - Monthly admission and cost trends
    - Admission-type distribution
    - Length-of-stay distribution
    - Data coverage statistics

    The function does not modify the input DataFrame.
    """

    required = [
        "admission_date",
        "length_of_stay",
        "treatment_cost",
        "department",
        "admission_type",
    ]

    missing = [column for column in required if column not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if df.empty:
        raise ValueError("Dataset is empty.")

    data = df.copy()

    # --------------------------------------------------------
    # DATA PREPARATION
    # --------------------------------------------------------

    data["_stay"] = pd.to_numeric(
        data["length_of_stay"], errors="coerce"
    )

    data["_cost"] = pd.to_numeric(
        data["treatment_cost"], errors="coerce"
    )

    data["_date"] = pd.to_datetime(
        data["admission_date"], errors="coerce"
    )

    data["_valid_stay"] = (
        data["_stay"].notna() & (data["_stay"] >= 1)
    )

    data["_valid_cost"] = (
        data["_cost"].notna() & (data["_cost"] >= 0)
    )

    valid_stay = data.loc[data["_valid_stay"], "_stay"]
    valid_cost = data.loc[data["_valid_cost"], "_cost"]

    valid_dates = data.loc[data["_date"].notna()].copy()

    valid_department = data[
        data["department"].notna()
        & data["department"].astype(str).str.strip().ne("")
    ].copy()

    # --------------------------------------------------------
    # GENERAL HOSPITAL STATISTICS
    # --------------------------------------------------------

    hospital_statistics = {
        "total_records": int(len(data)),
        "valid_stay_records": int(len(valid_stay)),
        "valid_cost_records": int(len(valid_cost)),
        "valid_admission_dates": int(data["_date"].notna().sum()),

        "average_stay": (
            round(float(valid_stay.mean()), 2)
            if not valid_stay.empty else None
        ),

        "median_stay": (
            round(float(valid_stay.median()), 2)
            if not valid_stay.empty else None
        ),

        "maximum_stay": (
            round(float(valid_stay.max()), 2)
            if not valid_stay.empty else None
        ),

        "minimum_stay": (
            round(float(valid_stay.min()), 2)
            if not valid_stay.empty else None
        ),

        "total_treatment_cost": round(
            float(valid_cost.sum()), 2
        ),

        "average_treatment_cost": (
            round(float(valid_cost.mean()), 2)
            if not valid_cost.empty else None
        ),

        "median_treatment_cost": (
            round(float(valid_cost.median()), 2)
            if not valid_cost.empty else None
        ),

        "maximum_treatment_cost": (
            round(float(valid_cost.max()), 2)
            if not valid_cost.empty else None
        ),
    }

    # --------------------------------------------------------
    # DEPARTMENT WORKLOAD AND COST ANALYSIS
    # --------------------------------------------------------

    department_analysis = []

    if not valid_department.empty:
        grouped = valid_department.groupby("department", dropna=True)

        department_summary = grouped.agg(
            records=("department", "size"),
            valid_stay_records=("_valid_stay", "sum"),
            valid_cost_records=("_valid_cost", "sum"),
            total_cost=("_cost", "sum"),
            average_cost=("_cost", "mean"),
            average_stay=("_stay", "mean"),
            median_stay=("_stay", "median"),
        ).reset_index()

        total_department_records = max(
            int(department_summary["records"].sum()), 1
        )

        for _, row in department_summary.iterrows():
            department_analysis.append({
                "department": str(row["department"]),
                "records": int(row["records"]),
                "workload_percentage": round(
                    float(row["records"]) / total_department_records * 100,
                    2,
                ),
                "valid_stay_records": int(row["valid_stay_records"]),
                "valid_cost_records": int(row["valid_cost_records"]),
                "total_cost": round(float(row["total_cost"]), 2),
                "average_cost": (
                    round(float(row["average_cost"]), 2)
                    if pd.notna(row["average_cost"]) else None
                ),
                "average_stay": (
                    round(float(row["average_stay"]), 2)
                    if pd.notna(row["average_stay"]) else None
                ),
                "median_stay": (
                    round(float(row["median_stay"]), 2)
                    if pd.notna(row["median_stay"]) else None
                ),
            })

    department_analysis.sort(
        key=lambda item: item["records"],
        reverse=True,
    )

    # --------------------------------------------------------
    # DEPARTMENT LENGTH-OF-STAY ANALYSIS
    # --------------------------------------------------------

    department_stay_analysis = []

    stay_department_data = valid_department[
        valid_department["_valid_stay"]
    ]

    if not stay_department_data.empty:
        stay_summary = (
            stay_department_data.groupby("department")["_stay"]
            .agg(["count", "mean", "median", "min", "max"])
            .reset_index()
        )

        for _, row in stay_summary.iterrows():
            department_stay_analysis.append({
                "department": str(row["department"]),
                "records": int(row["count"]),
                "average_stay": round(float(row["mean"]), 2),
                "median_stay": round(float(row["median"]), 2),
                "minimum_stay": round(float(row["min"]), 2),
                "maximum_stay": round(float(row["max"]), 2),
            })

    department_stay_analysis.sort(
        key=lambda item: item["average_stay"],
        reverse=True,
    )

    # --------------------------------------------------------
    # MONTHLY ADMISSION TRENDS
    # --------------------------------------------------------

    monthly_admissions = []

    if not valid_dates.empty:
        valid_dates["_month"] = (
            valid_dates["_date"].dt.to_period("M").astype(str)
        )

        monthly_summary = (
            valid_dates.groupby("_month")
            .size()
            .reset_index(name="admissions")
            .sort_values("_month")
        )

        monthly_admissions = [
            {
                "month": str(row["_month"]),
                "admissions": int(row["admissions"]),
            }
            for _, row in monthly_summary.iterrows()
        ]

    # --------------------------------------------------------
    # MONTHLY TREATMENT COST TRENDS
    # --------------------------------------------------------

    monthly_cost_trends = []

    monthly_cost_data = data[
        data["_date"].notna() & data["_valid_cost"]
    ].copy()

    if not monthly_cost_data.empty:
        monthly_cost_data["_month"] = (
            monthly_cost_data["_date"].dt.to_period("M").astype(str)
        )

        cost_summary = (
            monthly_cost_data.groupby("_month")
            .agg(
                total_cost=("_cost", "sum"),
                average_cost=("_cost", "mean"),
                records=("_cost", "count"),
            )
            .reset_index()
            .sort_values("_month")
        )

        monthly_cost_trends = [
            {
                "month": str(row["_month"]),
                "total_cost": round(float(row["total_cost"]), 2),
                "average_cost": round(float(row["average_cost"]), 2),
                "records": int(row["records"]),
            }
            for _, row in cost_summary.iterrows()
        ]

    # --------------------------------------------------------
    # ADMISSION-TYPE DISTRIBUTION
    # --------------------------------------------------------

    admission_counts = (
        data["admission_type"]
        .dropna()
        .astype(str)
        .str.strip()
    )

    admission_counts = admission_counts[
        admission_counts.ne("")
    ].value_counts()

    admission_total = int(admission_counts.sum())

    admission_distribution = [
        {
            "admission_type": str(category),
            "count": int(count),
            "percentage": round(
                float(count / admission_total * 100), 2
            ) if admission_total else 0,
        }
        for category, count in admission_counts.items()
    ]

    # --------------------------------------------------------
    # LENGTH-OF-STAY DISTRIBUTION
    # --------------------------------------------------------

    stay_bins = [
        0, 3, 7, 14, 30, float("inf")
    ]

    stay_labels = [
        "1–3 days",
        "4–7 days",
        "8–14 days",
        "15–30 days",
        "Over 30 days",
    ]

    stay_distribution = []

    if not valid_stay.empty:
        categorized_stays = pd.cut(
            valid_stay,
            bins=stay_bins,
            labels=stay_labels,
            include_lowest=False,
        )

        stay_counts = (
            categorized_stays.value_counts(sort=False)
            .reindex(stay_labels, fill_value=0)
        )

        for category, count in stay_counts.items():
            stay_distribution.append({
                "stay_range": str(category),
                "count": int(count),
                "percentage": round(
                    float(count / len(valid_stay) * 100), 2
                ),
            })

    # --------------------------------------------------------
    # UTILIZATION SUMMARY
    # --------------------------------------------------------

    department_total = int(valid_department.shape[0])

    highest_workload_department = (
        department_analysis[0]["department"]
        if department_analysis else None
    )

    highest_cost_department = (
        max(
            department_analysis,
            key=lambda item: item["total_cost"],
        )["department"]
        if department_analysis else None
    )

    longest_average_stay_department = (
        department_stay_analysis[0]["department"]
        if department_stay_analysis else None
    )

    utilization_summary = {
        "departments_analysed": int(
            valid_department["department"].nunique()
        ),
        "records_with_department": department_total,
        "highest_workload_department": highest_workload_department,
        "highest_cost_department": highest_cost_department,
        "longest_average_stay_department": (
            longest_average_stay_department
        ),
        "total_admissions": int(len(valid_dates)),
        "total_valid_cost_records": int(len(valid_cost)),
    }

    # --------------------------------------------------------
    # DATA COVERAGE
    # --------------------------------------------------------

    data_coverage = {
        "total_records": int(len(data)),
        "department_coverage": round(
            department_total / len(data) * 100, 2
        ),
        "date_coverage": round(
            data["_date"].notna().sum() / len(data) * 100, 2
        ),
        "stay_coverage": round(
            len(valid_stay) / len(data) * 100, 2
        ),
        "cost_coverage": round(
            len(valid_cost) / len(data) * 100, 2
        ),
    }

    # --------------------------------------------------------
    # FINAL RESULT
    # --------------------------------------------------------

    return {
        # Existing fields retained for frontend compatibility
        "hospital_statistics": hospital_statistics,
        "department_analysis": department_analysis,
        "monthly_admissions": monthly_admissions,
        "admission_distribution": admission_distribution,

        # New analytical fields
        "department_stay_analysis": department_stay_analysis,
        "monthly_cost_trends": monthly_cost_trends,
        "stay_distribution": stay_distribution,
        "utilization_summary": utilization_summary,
        "data_coverage": data_coverage,
    }


# ============================================================
# STANDALONE EXECUTION
# ============================================================

if __name__ == "__main__":

    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    file_path = root / "data" / "cleaned_healthcare_data.csv"

    if not file_path.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    results = analyze_hospital_utilization(df)

    print("\nHOSPITAL UTILIZATION ANALYTICS")
    print("=" * 55)

    for section, values in results.items():
        print(f"\n{section.upper().replace('_', ' ')}")
        print("-" * 45)

        if isinstance(values, list):
            for item in values:
                print(item)
        elif isinstance(values, dict):
            for key, value in values.items():
                print(f"{key}: {value}")
        else:
            print(values)
