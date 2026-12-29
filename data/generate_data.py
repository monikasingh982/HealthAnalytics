
import pandas as pd
import numpy as np
from pathlib import Path

# Reproducible synthetic dataset
np.random.seed(42)

N = 1500

diagnoses = [
    "Diabetes",
    "Hypertension",
    "Heart Disease",
    "Asthma",
    "Pneumonia",
    "Kidney Disease",
    "Cancer",
    "Arthritis"
]

departments = [
    "Cardiology",
    "Neurology",
    "General Medicine",
    "Pulmonology",
    "Oncology",
    "Nephrology"
]

admission_types = [
    "Emergency",
    "Elective",
    "Urgent"
]

# Generate patient characteristics
patient_ids = [
    f"PAT{i:05d}" for i in range(1, N + 1)
]

ages = np.random.randint(18, 90, N)

genders = np.random.choice(
    ["Male", "Female", "Other"],
    N,
    p=[0.49, 0.49, 0.02]
)

diagnosis = np.random.choice(diagnoses, N)

department = np.random.choice(departments, N)

admission_type = np.random.choice(
    admission_types,
    N,
    p=[0.35, 0.40, 0.25]
)

# Generate admission and discharge dates
admission_dates = (
    pd.Timestamp("2025-01-01")
    + pd.to_timedelta(
        np.random.randint(0, 365, N),
        unit="D"
    )
)

length_of_stay = np.random.randint(1, 22, N)

discharge_dates = (
    admission_dates
    + pd.to_timedelta(length_of_stay, unit="D")
)

# Generate outcomes
outcomes = np.random.choice(
    ["Recovered", "Stable", "Critical", "Deceased"],
    N,
    p=[0.55, 0.30, 0.12, 0.03]
)

# Generate readmission indicators
readmitted = np.random.choice(
    [0, 1],
    N,
    p=[0.78, 0.22]
)

# Generate treatment costs
base_cost = np.random.randint(5000, 30000, N)

treatment_cost = (
    base_cost
    + length_of_stay * 2500
    + np.random.randint(1000, 15000, N)
)

# Create dataframe
df = pd.DataFrame({
    "patient_id": patient_ids,
    "age": ages,
    "gender": genders,
    "diagnosis": diagnosis,
    "department": department,
    "admission_type": admission_type,
    "admission_date": admission_dates,
    "discharge_date": discharge_dates,
    "length_of_stay": length_of_stay,
    "treatment_cost": treatment_cost,
    "readmitted": readmitted,
    "outcome": outcomes
})

# Save dataset
output_path = Path(__file__).resolve().parent / "healthcare_data.csv"

df.to_csv(output_path, index=False)

print("=" * 45)
print("HEALTHCARE DATASET GENERATED")
print("=" * 45)

print(f"Total records: {len(df)}")
print(f"Total columns: {len(df.columns)}")
print(f"Dataset saved: {output_path}")

print("\nDataset preview:")
print(df.head())

print("\nDataset information:")
print(df.info())

print("\nMissing values:")
print(df.isnull().sum())
