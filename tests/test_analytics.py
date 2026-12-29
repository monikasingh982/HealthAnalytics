
import pandas as pd
import pytest

from analytics.preprocessing import (
    load_dataset,
    preprocess_data
)


@pytest.fixture
def sample_data():
    return load_dataset().head(20).copy()


def test_clean_dataset(sample_data):
    cleaned, issues, report = preprocess_data(sample_data)

    assert len(cleaned) == 20
    assert issues.empty
    assert report["validation_status"] == "PASS"


def test_invalid_age_detection(sample_data):
    sample_data.loc[sample_data.index[0], "age"] = 150

    _, issues, _ = preprocess_data(sample_data)

    assert "Age outside permitted range (0-120)" in issues["issue"].values


def test_negative_cost_detection(sample_data):
    sample_data.loc[
        sample_data.index[0], "treatment_cost"
    ] = -500

    _, issues, _ = preprocess_data(sample_data)

    assert "Negative or non-integer treatment cost" in issues["issue"].values


def test_duplicate_patient_id_detection(sample_data):
    sample_data.loc[
        sample_data.index[1], "patient_id"
    ] = sample_data.loc[
        sample_data.index[0], "patient_id"
    ]

    _, issues, _ = preprocess_data(sample_data)

    assert "Duplicate patient identifier" in issues["issue"].values


def test_invalid_readmission_detection(sample_data):
    sample_data.loc[
        sample_data.index[0], "readmitted"
    ] = 5

    _, issues, _ = preprocess_data(sample_data)

    assert "Readmission must be 0 or 1" in issues["issue"].values


def test_invalid_category_detection(sample_data):
    sample_data.loc[
        sample_data.index[0], "gender"
    ] = "Unknown"

    _, issues, _ = preprocess_data(sample_data)

    assert "Unrecognized category" in issues["issue"].values


def test_missing_value_detection(sample_data):
    sample_data.loc[
        sample_data.index[0], "age"
    ] = None

    _, issues, _ = preprocess_data(sample_data)

    assert "Missing value" in issues["issue"].values


def test_invalid_date_detection(sample_data):
    sample_data.loc[
        sample_data.index[0], "discharge_date"
    ] = "invalid-date"

    _, issues, _ = preprocess_data(sample_data)

    assert "Invalid date format" in issues["issue"].values
