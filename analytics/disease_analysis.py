
import pandas as pd


def calculate_distribution(df, column):

    if column not in df.columns:
        raise ValueError(
            f"Column '{column}' not found."
        )

    total_records = len(df)

    if total_records == 0:
        raise ValueError("Dataset is empty.")

    counts = (
        df[column]
        .fillna("Missing")
        .value_counts()
    )

    results = [
        {
            "category": str(category),
            "count": int(count),
            "percentage": round(
                count / total_records * 100, 2
            )
        }
        for category, count in counts.items()
    ]

    return results


def analyze_diseases(df):

    diagnosis_distribution = calculate_distribution(
        df, "diagnosis"
    )

    department_distribution = calculate_distribution(
        df, "department"
    )

    admission_distribution = calculate_distribution(
        df, "admission_type"
    )

    most_common_diagnosis = (
        diagnosis_distribution[0]["category"]
        if diagnosis_distribution
        else None
    )

    return {
        "total_records": len(df),

        "diagnosis_distribution": diagnosis_distribution,

        "department_distribution": department_distribution,

        "admission_distribution": admission_distribution,

        "most_common_diagnosis": most_common_diagnosis
    }


if __name__ == "__main__":

    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent

    data_path = project_root / "data" / "cleaned_healthcare_data.csv"

    df = pd.read_csv(data_path)

    results = analyze_diseases(df)

    print("\nDISEASE ANALYTICS")
    print("=" * 45)

    print("\nDiagnosis Distribution:")

    for item in results["diagnosis_distribution"]:
        print(item)

    print("\nMost Common Diagnosis:")
    print(results["most_common_diagnosis"])

    print("\nDepartment Distribution:")

    for item in results["department_distribution"]:
        print(item)

    print("\nAdmission Distribution:")

    for item in results["admission_distribution"]:
        print(item)
