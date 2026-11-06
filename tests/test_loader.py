import pandas as pd
import pytest
from pydantic import ValidationError

from lynx.loader import load_profiles, load_transactions
from lynx.schemas import CaseAssessment


def test_transactions_load_with_parsed_dates():
    transactions = load_transactions()

    assert pd.api.types.is_datetime64_any_dtype(transactions["date"])
    assert transactions["transaction_id"].is_unique


def test_profiles_are_indexed_by_user_id():
    profiles = load_profiles()

    assert profiles.index.name == "user_id"
    assert profiles.index.is_unique
    assert set(load_transactions()["user_id"]) == set(profiles.index)


def test_loaded_transactions_carry_no_label_columns():
    columns = set(load_transactions().columns) | set(load_profiles().columns)

    assert not columns & {"label", "pattern", "scenario"}


@pytest.mark.parametrize("confidence", [-0.1, 1.1])
def test_confidence_outside_zero_to_one_is_rejected(confidence):
    with pytest.raises(ValidationError):
        CaseAssessment(
            supporting_signals=[],
            mitigating_signals=[],
            reasoning="",
            risk_level="high",
            confidence=confidence,
        )
