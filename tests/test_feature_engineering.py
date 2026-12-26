"""Contracts of the experimental feature engineering (no torch required)."""

import numpy as np
import pandas as pd
import pytest

from experiments.common import load_train
from experiments.features import GROUPS, engineer


@pytest.fixture(scope="module")
def customers() -> pd.DataFrame:
    return load_train()[0]


def test_features_are_finite_and_keep_the_original_columns(customers):
    result = engineer(customers)
    added = result.columns.difference(customers.columns)
    assert len(added) == 13
    assert np.isfinite(result[added].to_numpy()).all()
    assert list(result.columns[: customers.shape[1]]) == list(customers.columns)


def test_features_depend_only_on_their_own_row(customers):
    """Scoring one customer must equal scoring it inside a batch."""
    batch = engineer(customers).iloc[[0, 100, 5000]]
    single = pd.concat([engineer(customers.iloc[[i]]) for i in (0, 100, 5000)])
    pd.testing.assert_frame_equal(batch, single)


def test_input_is_not_modified(customers):
    before = customers.copy()
    engineer(customers)
    pd.testing.assert_frame_equal(customers, before)


def test_new_customer_without_total_charges(customers):
    row = customers.iloc[[0]].assign(tenure=0, TotalCharges=np.nan)
    result = engineer(row).iloc[0]
    assert result["log_tenure"] == 0
    assert result["first_month"] == 1
    assert result["charge_drift"] == 0


def test_groups_can_be_selected(customers):
    result = engineer(customers, ["lifecycle"])
    assert set(result.columns) - set(customers.columns) == {"log_tenure", "first_month"}
    assert set(GROUPS) == {"lifecycle", "services", "commitment", "interactions", "charges"}
