
import json
from pathlib import Path

import pandas as pd


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = PROJECT_ROOT / "data" / "healthcare_data.csv"
OUTPUT_FILE = PROJECT_ROOT / "data" / "cleaned_healthcare_data.csv"

REPORT_FILE = PROJECT_ROOT / "reports" / "data_quality_report.json"
ISSUES_FILE = PROJECT_ROOT / "reports" / "data_quality_issues.csv"


# --------------------------------------------------
# EXPECTED DATA SCHEMA
# --------------------------------------------------

REQUIRED_COLUMNS = [
    "patient_id",
    "age",
    "gender",
    "diagnosis",
    "department",
    "admission_type",
    "admission_date",
    "discharge_date",
    "length_of_stay",
    "treatment_cost",
    "readmitted",
    "outcome",
]

VALID_VALUES = {
    "gender": ["Male", "Female", "Other"],

    "admission_type": [
        "Emergency",
        "Elective",
        "Urgent",
    ],

    "outcome": [
        "Recovered",
        "Stable",
        "Critical",
        "Deceased",
    ],

    "diagnosis": [
        "Diabetes",
        "Hypertension",
        "Heart Disease",
        "Asthma",
        "Pneumonia",
        "Kidney Disease",
        "Cancer",
        "Arthritis",
    ],

    "department": [
        "Cardiology",
        "Neurology",
        "General Medicine",
        "Pulmonology",
        "Oncology",
        "Nephrology",
    ],
}

# These categories are controlled by the current application.
STRICT_CATEGORIES = {
    "gender",
    "admission_type",
    "outcome",
}

# New diagnoses and departments are allowed, but reported.
FLEXIBLE_CATEGORIES = {
    "diagnosis",
    "department",
}


# --------------------------------------------------
# DATA LOADING
# --------------------------------------------------

def load_dataset(file_path=INPUT_FILE):

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    if df.empty:
        raise ValueError("Dataset is empty.")

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    return df


# --------------------------------------------------
# DATA VALIDATION AND CLEANING
# --------------------------------------------------

def preprocess_data(df, dataset_name=None):

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.empty:
        raise ValueError("Dataset is empty.")

    df = df.copy()

    original_rows = len(df)
    original_columns = len(df.columns)

    dataset_name = dataset_name or INPUT_FILE.name

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    issues = []

    # ----------------------------------------------
    # ISSUE RECORDING
    # ----------------------------------------------

    def record_issue(mask, column, issue_type, severity="warning"):

        mask = pd.Series(mask, index=df.index).fillna(False)

        positions = [
            position
            for position, value in enumerate(mask.tolist())
            if bool(value)
        ]

        for position in positions:

            row = df.iloc[position]

            patient_id = row.get("patient_id", None)

            if pd.isna(patient_id):
                patient_id = "UNKNOWN"
            else:
                patient_id = str(patient_id)

            issues.append({
                "row_index": position,
                "patient_id": patient_id,
                "column": column,
                "issue": issue_type,
                "severity": severity,
            })

    # ----------------------------------------------
    # 1. NORMALIZE TEXT FIELDS
    # ----------------------------------------------

    text_columns = [
        "patient_id",
        "gender",
        "diagnosis",
        "department",
        "admission_type",
        "outcome",
    ]

    for column in text_columns:

        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
        )

        # Convert empty strings and whitespace to missing.
        df[column] = df[column].replace("", pd.NA)

    # ----------------------------------------------
    # 2. NUMERIC CONVERSION
    # ----------------------------------------------

    numeric_columns = [
        "age",
        "length_of_stay",
        "treatment_cost",
        "readmitted",
    ]

    for column in numeric_columns:

        original_values = df[column].copy()

        # Accept common textual readmission values.
        if column == "readmitted":

            normalized = (
                original_values
                .astype("string")
                .str.strip()
                .str.lower()
            )

            readmission_map = {
                "yes": 1,
                "no": 0,
                "true": 1,
                "false": 0,
                "1": 1,
                "0": 0,
            }

            converted = normalized.map(readmission_map)

            # Preserve numeric inputs that are already valid.
            numeric_original = pd.to_numeric(
                original_values,
                errors="coerce",
            )

            converted = converted.fillna(numeric_original)

        else:

            converted = pd.to_numeric(
                original_values,
                errors="coerce",
            )

        invalid_mask = (
            original_values.notna()
            & converted.isna()
        )

        record_issue(
            invalid_mask,
            column,
            "Invalid numeric value",
            "error",
        )

        df[column] = converted

    # ----------------------------------------------
    # 3. DATE CONVERSION
    # ----------------------------------------------

    date_columns = [
        "admission_date",
        "discharge_date",
    ]

    for column in date_columns:

        original_values = df[column].copy()

        raw_dates = (
            original_values
            .astype("string")
            .str.strip()
        )

        # Identify ISO dates: YYYY-MM-DD
        iso_mask = raw_dates.str.match(
            r"^\d{4}-\d{2}-\d{2}(?:[T ].*)?$",
            na=False,
        )

        converted = pd.Series(
            pd.NaT,
            index=df.index,
            dtype="datetime64[ns]",
        )

        # Parse ISO dates without day-first interpretation.
        converted.loc[iso_mask] = pd.to_datetime(
            raw_dates.loc[iso_mask],
            errors="coerce",
            format="mixed",
        )

        # Parse other common formats using Indian day-first convention.
        converted.loc[~iso_mask] = pd.to_datetime(
            raw_dates.loc[~iso_mask],
            errors="coerce",
            format="mixed",
            dayfirst=True,
        )

        invalid_mask = (
            original_values.notna()
            & converted.isna()
        )

        record_issue(
            invalid_mask,
            column,
            "Invalid date format",
            "error",
        )

        df[column] = converted

    # ----------------------------------------------
    # 4. MISSING VALUE DETECTION
    # ----------------------------------------------

    for column in df.columns:

        missing_mask = df[column].isna()

        record_issue(
            missing_mask,
            column,
            "Missing value",
            "error",
        )

    # ----------------------------------------------
    # 5. DUPLICATE DETECTION
    # ----------------------------------------------

    duplicate_rows = df.duplicated(keep="first")

    record_issue(
        duplicate_rows,
        "all_columns",
        "Duplicate complete record",
        "warning",
    )

    duplicate_ids = (
        df["patient_id"].notna()
        & df["patient_id"].duplicated(keep=False)
    )

    record_issue(
        duplicate_ids,
        "patient_id",
        "Duplicate patient identifier",
        "error",
    )

    # ----------------------------------------------
    # 6. AGE VALIDATION
    # ----------------------------------------------

    invalid_age = (
        df["age"].notna()
        & (
            ~df["age"].between(0, 120)
            | (df["age"] % 1 != 0)
        )
    )

    record_issue(
        invalid_age,
        "age",
        "Age outside permitted range (0-120)",
        "error",
    )

    # ----------------------------------------------
    # 7. LENGTH OF STAY VALIDATION
    # ----------------------------------------------

    invalid_stay = (
        df["length_of_stay"].notna()
        & (
            (df["length_of_stay"] < 0)
            | (df["length_of_stay"] % 1 != 0)
        )
    )

    record_issue(
        invalid_stay,
        "length_of_stay",
        "Length of stay must be a non-negative whole number",
        "error",
    )

    # ----------------------------------------------
    # 8. TREATMENT COST VALIDATION
    # ----------------------------------------------

    invalid_cost = (
        df["treatment_cost"].notna()
        & (df["treatment_cost"] < 0)
    )

    record_issue(
        invalid_cost,
        "treatment_cost",
        "Negative or non-integer treatment cost",
        "error",
    )

    # ----------------------------------------------
    # 9. READMISSION VALIDATION
    # ----------------------------------------------

    invalid_readmission = (
        df["readmitted"].notna()
        & ~df["readmitted"].isin([0, 1])
    )

    record_issue(
        invalid_readmission,
        "readmitted",
        "Readmission must be 0 or 1",
        "error",
    )

    # ----------------------------------------------
    # 10. CATEGORICAL VALIDATION
    # ----------------------------------------------

    for column, valid_values in VALID_VALUES.items():

        invalid_category = (
            df[column].notna()
            & ~df[column].isin(valid_values)
        )

        if column in STRICT_CATEGORIES:

            record_issue(
                invalid_category,
                column,
                "Unrecognized category",
                "error",
            )

        elif column in FLEXIBLE_CATEGORIES:

            record_issue(
                invalid_category,
                column,
                "Category not in standard reference list",
                "warning",
            )

    # ----------------------------------------------
    # 11. DATE LOGIC VALIDATION
    # ----------------------------------------------

    invalid_dates = (
        df["admission_date"].notna()
        & df["discharge_date"].notna()
        & (
            df["discharge_date"]
            < df["admission_date"]
        )
    )

    record_issue(
        invalid_dates,
        "discharge_date",
        "Discharge date is earlier than admission date",
        "error",
    )

    # ----------------------------------------------
    # 12. LENGTH OF STAY CONSISTENCY
    # ----------------------------------------------

    valid_date_pairs = (
        df["admission_date"].notna()
        & df["discharge_date"].notna()
        & (
            df["discharge_date"]
            >= df["admission_date"]
        )
        & df["length_of_stay"].notna()
        & ~invalid_stay
        & ~invalid_dates
    )

    calculated_stay = (
        df["discharge_date"]
        - df["admission_date"]
    ).dt.days

    inconsistent_stay = (
        valid_date_pairs
        & (
            calculated_stay
            != df["length_of_stay"]
        )
    )

    record_issue(
        inconsistent_stay,
        "length_of_stay",
        "Length of stay does not match admission and discharge dates",
        "warning",
    )

    # ----------------------------------------------
    # 13. GENERATE ISSUE DATAFRAME
    # ----------------------------------------------

    issues_df = pd.DataFrame(
        issues,
        columns=[
            "row_index",
            "patient_id",
            "column",
            "issue",
            "severity",
        ],
    )

    # ----------------------------------------------
    # 14. QUALITY REPORT
    # ----------------------------------------------

    missing_counts = {
        column: int(count)
        for column, count in df.isna().sum().items()
    }

    errors = int(
        (issues_df["severity"] == "error").sum()
    ) if not issues_df.empty else 0

    warnings = int(
        (issues_df["severity"] == "warning").sum()
    ) if not issues_df.empty else 0

    duplicate_complete_rows = int(
        duplicate_rows.sum()
    )

    duplicate_patient_ids = int(
        duplicate_ids.sum()
    )

    if errors > 0:
        validation_status = "REVIEW_REQUIRED"
    elif warnings > 0:
        validation_status = "PASS_WITH_WARNINGS"
    else:
        validation_status = "PASS"

    issue_breakdown = {}

    if not issues_df.empty:

        issue_breakdown = {
            str(issue): int(count)
            for issue, count in (
                issues_df["issue"].value_counts().items()
            )
        }

    report = {
        "dataset_name": dataset_name,

        "total_records": original_rows,
        "total_columns": original_columns,

        "missing_values": missing_counts,

        "total_missing_values": int(
            sum(missing_counts.values())
        ),

        "duplicate_complete_rows": duplicate_complete_rows,
        "duplicate_patient_ids": duplicate_patient_ids,

        "total_issues": len(issues_df),

        "errors": errors,
        "warnings": warnings,

        "issue_breakdown": issue_breakdown,

        "records_preserved": len(df),

        "validation_status": validation_status,
    }

    return df, issues_df, report


# --------------------------------------------------
# SAVE RESULTS
# --------------------------------------------------

def save_results(cleaned_df, issues_df, report):

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    cleaned_df.to_csv(
        OUTPUT_FILE,
        index=False,
    )

    issues_df.to_csv(
        ISSUES_FILE,
        index=False,
    )

    with open(
        REPORT_FILE,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            default=str,
        )

    print("\nRESULT FILES GENERATED")

    print(f"Cleaned dataset: {OUTPUT_FILE}")
    print(f"Quality report: {REPORT_FILE}")
    print(f"Issues report: {ISSUES_FILE}")


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\nHEALTHANALYTICS DATA QUALITY ENGINE")
    print("=" * 45)

    df = load_dataset()

    print(f"Loaded records: {len(df)}")

    cleaned_df, issues_df, report = preprocess_data(
        df,
        dataset_name=INPUT_FILE.name,
    )

    print("\nDATA QUALITY RESULTS")
    print("=" * 45)

    print(f"Dataset: {report['dataset_name']}")
    print(f"Total records: {report['total_records']}")
    print(f"Total columns: {report['total_columns']}")
    print(f"Total issues: {report['total_issues']}")
    print(f"Errors: {report['errors']}")
    print(f"Warnings: {report['warnings']}")

    print(
        f"Validation status: "
        f"{report['validation_status']}"
    )

    save_results(
        cleaned_df,
        issues_df,
        report,
    )

    print("\nPREPROCESSING COMPLETED!")


if __name__ == "__main__":
    main()
