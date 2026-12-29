
import pandas as pd


OUTCOME_CATEGORIES = [
    "Recovered",
    "Stable",
    "Critical",
    "Deceased",
]


def analyze_outcomes(df):

    # ----------------------------------------
    # VALIDATION
    # ----------------------------------------

    required = [
        "outcome",
        "readmitted",
        "diagnosis",
    ]

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
        )

    if df.empty:
        raise ValueError("Dataset is empty.")

    total_records = len(df)

    # ----------------------------------------
    # OUTCOME DATA PREPARATION
    # ----------------------------------------

    outcome_data = df["outcome"].copy()

    valid_outcomes = (
        outcome_data
        .dropna()
        .astype(str)
        .str.strip()
    )

    valid_outcomes = valid_outcomes[
        valid_outcomes != ""
    ]

    valid_outcome_records = len(valid_outcomes)

    # ----------------------------------------
    # OUTCOME DISTRIBUTION
    # ----------------------------------------

    outcome_counts = valid_outcomes.value_counts()

    outcome_distribution = [
        {
            "outcome": str(category),
            "count": int(count),
            "percentage": round(
                float(
                    count / valid_outcome_records * 100
                ),
                2
            ),
        }
        for category, count in outcome_counts.items()
    ]

    # ----------------------------------------
    # OUTCOME RATES
    # ----------------------------------------

    outcome_rates = {}

    normalized_outcomes = valid_outcomes.str.casefold()

    for category in OUTCOME_CATEGORIES:

        count = int(
            (normalized_outcomes == category.casefold()).sum()
        )

        outcome_rates[
            category.lower() + "_rate"
        ] = (
            round(
                float(
                    count / valid_outcome_records * 100
                ),
                2
            )
            if valid_outcome_records
            else None
        )

    # ----------------------------------------
    # OUTCOME DATA COVERAGE
    # ----------------------------------------

    outcome_coverage = round(
        valid_outcome_records / total_records * 100,
        2
    )

    missing_outcome_records = (
        total_records - valid_outcome_records
    )

    # ----------------------------------------
    # READMISSION DATA PREPARATION
    # ----------------------------------------

    readmission = pd.to_numeric(
        df["readmitted"],
        errors="coerce"
    )

    valid_readmission_mask = readmission.isin([0, 1])

    valid_readmission = readmission[
        valid_readmission_mask
    ]

    valid_readmission_records = len(
        valid_readmission
    )

    readmitted_count = int(
        (valid_readmission == 1).sum()
    )

    not_readmitted_count = int(
        (valid_readmission == 0).sum()
    )

    readmission_rate = (
        round(
            float(
                valid_readmission.mean() * 100
            ),
            2
        )
        if valid_readmission_records
        else None
    )

    readmission_coverage = round(
        valid_readmission_records / total_records * 100,
        2
    )

    # ----------------------------------------
    # READMISSION DISTRIBUTION
    # ----------------------------------------

    readmission_distribution = {
        "readmitted": readmitted_count,
        "not_readmitted": not_readmitted_count,
        "valid_records": valid_readmission_records,
        "invalid_records": (
            total_records - valid_readmission_records
        ),
        "readmission_rate": readmission_rate,
        "not_readmitted_rate": (
            round(
                not_readmitted_count /
                valid_readmission_records * 100,
                2
            )
            if valid_readmission_records
            else None
        ),
    }

    # ----------------------------------------
    # OUTCOME BY DIAGNOSIS
    # ----------------------------------------

    outcome_diagnosis_df = df[
        ["diagnosis", "outcome"]
    ].copy()

    outcome_diagnosis_df["diagnosis"] = (
        outcome_diagnosis_df["diagnosis"]
        .astype("string")
        .str.strip()
    )

    outcome_diagnosis_df["outcome"] = (
        outcome_diagnosis_df["outcome"]
        .astype("string")
        .str.strip()
    )

    outcome_diagnosis_df = outcome_diagnosis_df[
        outcome_diagnosis_df["diagnosis"].notna()
        & outcome_diagnosis_df["outcome"].notna()
        & (outcome_diagnosis_df["diagnosis"] != "")
        & (outcome_diagnosis_df["outcome"] != "")
    ]

    outcome_by_diagnosis = []

    if not outcome_diagnosis_df.empty:

        grouped = (
            outcome_diagnosis_df
            .groupby(
                ["diagnosis", "outcome"],
                observed=True
            )
            .size()
            .unstack(fill_value=0)
        )

        for diagnosis, row in grouped.iterrows():

            diagnosis_total = int(row.sum())

            item = {
                "diagnosis": str(diagnosis),
                "total_records": diagnosis_total,
            }

            for outcome in grouped.columns:

                count = int(row[outcome])

                item[str(outcome)] = count

                item[
                    str(outcome).lower() + "_percentage"
                ] = round(
                    float(
                        count / diagnosis_total * 100
                    ),
                    2
                )

            outcome_by_diagnosis.append(item)

    # ----------------------------------------
    # READMISSION BY DIAGNOSIS
    # ----------------------------------------

    readmission_df = pd.DataFrame({
        "diagnosis": df["diagnosis"],
        "readmitted": readmission,
    })

    readmission_df["diagnosis"] = (
        readmission_df["diagnosis"]
        .astype("string")
        .str.strip()
    )

    readmission_df = readmission_df[
        readmission_df["diagnosis"].notna()
        & (readmission_df["diagnosis"] != "")
        & readmission_df["readmitted"].isin([0, 1])
    ]

    readmission_by_diagnosis = []

    if not readmission_df.empty:

        grouped_readmission = (
            readmission_df
            .groupby("diagnosis", observed=True)
            ["readmitted"]
            .agg(
                valid_records="count",
                readmitted="sum",
                average_readmission="mean",
            )
            .reset_index()
        )

        for _, row in grouped_readmission.iterrows():

            valid_records = int(row["valid_records"])
            readmitted = int(row["readmitted"])

            not_readmitted = (
                valid_records - readmitted
            )

            rate = float(
                row["average_readmission"] * 100
            )

            readmission_by_diagnosis.append({
                "diagnosis": str(row["diagnosis"]),
                "valid_records": valid_records,
                "readmitted": readmitted,
                "not_readmitted": not_readmitted,
                "readmission_rate": round(rate, 2),
                "not_readmitted_rate": round(
                    100 - rate,
                    2
                ),
            })

    # ----------------------------------------
    # READMISSION SUMMARY
    # ----------------------------------------

    if readmission_by_diagnosis:

        highest_readmission = max(
            readmission_by_diagnosis,
            key=lambda item: item["readmission_rate"]
        )

        lowest_readmission = min(
            readmission_by_diagnosis,
            key=lambda item: item["readmission_rate"]
        )

        readmission_summary = {
            "diagnoses_analysed": len(
                readmission_by_diagnosis
            ),
            "highest_readmission_diagnosis":
                highest_readmission["diagnosis"],
            "highest_readmission_rate":
                highest_readmission["readmission_rate"],
            "lowest_readmission_diagnosis":
                lowest_readmission["diagnosis"],
            "lowest_readmission_rate":
                lowest_readmission["readmission_rate"],
        }

    else:

        readmission_summary = {
            "diagnoses_analysed": 0,
            "highest_readmission_diagnosis": None,
            "highest_readmission_rate": None,
            "lowest_readmission_diagnosis": None,
            "lowest_readmission_rate": None,
        }

    # ----------------------------------------
    # DATA COVERAGE
    # ----------------------------------------

    data_coverage = {
        "outcome_coverage": outcome_coverage,
        "readmission_coverage": readmission_coverage,
        "diagnosis_coverage": round(
            df["diagnosis"].notna().sum()
            / total_records * 100,
            2
        ),
    }

    # ----------------------------------------
    # FINAL RESULTS
    # ----------------------------------------

    return {
        "total_records": int(total_records),

        "valid_outcome_records": int(
            valid_outcome_records
        ),

        "missing_outcome_records": int(
            missing_outcome_records
        ),

        "outcome_distribution": outcome_distribution,

        "outcome_rates": outcome_rates,

        "readmission_distribution": (
            readmission_distribution
        ),

        "outcome_by_diagnosis": (
            outcome_by_diagnosis
        ),

        "readmission_by_diagnosis": (
            readmission_by_diagnosis
        ),

        "readmission_summary": readmission_summary,

        "data_coverage": data_coverage,
    }


# ==================================================
# STANDALONE EXECUTION
# ==================================================

if __name__ == "__main__":

    from pathlib import Path

    root = Path(__file__).resolve().parent.parent

    file_path = (
        root
        / "data"
        / "cleaned_healthcare_data.csv"
    )

    df = pd.read_csv(file_path)

    results = analyze_outcomes(df)

    print("\nCLINICAL OUTCOME ANALYTICS")
    print("=" * 50)

    print("\nOUTCOME DISTRIBUTION")
    print("-" * 35)

    for item in results["outcome_distribution"]:
        print(
            f"{item['outcome']}: "
            f"{item['count']} records "
            f"({item['percentage']}%)"
        )

    print("\nOUTCOME RATES")
    print("-" * 35)

    for key, value in results["outcome_rates"].items():
        print(f"{key}: {value}%")

    print("\nREADMISSION STATISTICS")
    print("-" * 35)

    for key, value in results[
        "readmission_distribution"
    ].items():
        print(f"{key}: {value}")

    print("\nREADMISSION BY DIAGNOSIS")
    print("-" * 35)

    for item in results["readmission_by_diagnosis"]:
        print(item)

    print("\nREADMISSION SUMMARY")
    print("-" * 35)

    for key, value in results["readmission_summary"].items():
        print(f"{key}: {value}")

    print("\nDATA COVERAGE")
    print("-" * 35)

    for key, value in results["data_coverage"].items():
        print(f"{key}: {value}%")

    print("\nANALYSIS COMPLETED!")
