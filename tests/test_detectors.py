import pandas as pd
import pytest

from lynx.config import BROAD, DETECTION_MODES, STRICT, thresholds_for
from lynx.detectors.escalating import detect_escalating_transfers
from lynx.enrichment import enrich_transactions
from lynx.loader import load_profiles, load_transactions

TRANSACTIONS = enrich_transactions(load_transactions())
PROFILES = load_profiles()


def make_transfers(user_id, transfers):
    rows = [
        {
            "transaction_id": f"X{number:03d}",
            "user_id": user_id,
            "date": pd.Timestamp(date),
            "amount": amount,
            "type": "debit",
            "raw_description": f"ZELLE TO {recipient}",
            "category": "transfer",
            "channel": "Zelle",
        }
        for number, (date, amount, recipient) in enumerate(transfers, start=1)
    ]
    return enrich_transactions(pd.DataFrame(rows))


def one_user_profiles(user_id, monthly_income=3000):
    return pd.DataFrame({"monthly_income": [monthly_income]}, index=pd.Index([user_id], name="user_id"))


def escalation_cases(mode, transactions=TRANSACTIONS, profiles=PROFILES):
    return detect_escalating_transfers(transactions, profiles, thresholds_for(mode))


def cases_by_recipient(cases):
    return {(case.user_id, case.evidence["recipient_name"]): case for case in cases}


def test_unknown_detection_mode_is_rejected():
    with pytest.raises(ValueError):
        thresholds_for("lenient")


def test_broad_mode_is_looser_than_strict_mode():
    strict, broad = DETECTION_MODES[STRICT], DETECTION_MODES[BROAD]

    assert broad.escalation_ratio < strict.escalation_ratio
    assert broad.minimum_transfer_count <= strict.minimum_transfer_count


def test_middle_initial_variants_form_one_escalating_series():
    case = cases_by_recipient(escalation_cases(STRICT))[("U01", "VICTOR HALE")]

    assert len(case.transaction_ids) == 4
    assert not case.is_ambiguous


def test_ambiguous_transfer_counts_towards_every_candidate_series():
    cases = cases_by_recipient(escalation_cases(STRICT))
    grandson_case = cases[("U07", "LUCAS BRENNAN")]
    stranger_case = cases[("U07", "LUCIA BARROS")]

    assert grandson_case.ambiguous_transaction_ids == stranger_case.ambiguous_transaction_ids
    assert len(grandson_case.ambiguous_transaction_ids) == 2
    for case in (grandson_case, stranger_case):
        assert set(case.ambiguous_transaction_ids) <= set(case.transaction_ids)


def test_ambiguous_case_lists_candidates_in_evidence():
    case = cases_by_recipient(escalation_cases(STRICT))[("U07", "LUCIA BARROS")]

    assert case.is_ambiguous
    assert case.recipient_candidates == ("LUCAS BRENNAN", "LUCIA BARROS")
    assert case.evidence["recipient_candidates"] == ["LUCAS BRENNAN", "LUCIA BARROS"]
    assert case.evidence["ambiguous_names"] == ["LU B"]


def test_case_without_ambiguous_transfers_is_not_ambiguous():
    case = cases_by_recipient(escalation_cases(STRICT))[("U02", "TOMAS IBARRA")]

    assert not case.is_ambiguous
    assert case.recipient_candidates == ()
    assert "recipient_candidates" not in case.evidence


def test_ambiguous_transfer_that_triggers_no_series_creates_no_case():
    transactions = make_transfers("U99", [
        ("2026-01-05", 100, "LUCAS BRENNAN"),
        ("2026-02-05", 100, "LUCAS BRENNAN"),
        ("2026-02-20", 110, "LU B"),
        ("2026-03-05", 120, "LUCIA BARROS"),
    ])

    assert escalation_cases(STRICT, transactions, one_user_profiles("U99")) == []


def test_broad_escalation_ratio_flags_series_strict_misses():
    transactions = make_transfers("U99", [
        ("2026-01-05", 200, "NINA PRICE"),
        ("2026-02-05", 260, "NINA PRICE"),
        ("2026-03-05", 340, "NINA PRICE"),
    ])
    profiles = one_user_profiles("U99")

    assert escalation_cases(STRICT, transactions, profiles) == []
    assert len(escalation_cases(BROAD, transactions, profiles)) == 1


def test_escalation_survives_a_final_drop_in_amount():
    transactions = make_transfers("U99", [
        ("2026-01-05", 100, "NINA PRICE"),
        ("2026-02-05", 400, "NINA PRICE"),
        ("2026-03-05", 900, "NINA PRICE"),
        ("2026-04-05", 150, "NINA PRICE"),
    ])

    case, = escalation_cases(STRICT, transactions, one_user_profiles("U99"))
    assert len(case.transaction_ids) == 4


@pytest.mark.parametrize("mode", [STRICT, BROAD])
def test_flat_recurring_transfers_are_not_escalation(mode):
    recipients = {case.evidence["recipient_name"] for case in escalation_cases(mode)}

    assert not recipients & {"HOPE WELLS", "GRACE QUIST", "COLIN REEVE", "HILLSIDE COMMUNITY HALL"}


STRICT_ESCALATION_CASES = {
    ("U01", "VICTOR HALE"),
    ("U02", "TOMAS IBARRA"),
    ("U07", "LUCAS BRENNAN"),
    ("U07", "LUCIA BARROS"),
    ("U08", "DANIEL CROSS"),
}

BROAD_ONLY_ESCALATION_CASES = {("U05", "ROSA MEDINA")}


@pytest.mark.parametrize(
    "mode, expected",
    [(STRICT, STRICT_ESCALATION_CASES), (BROAD, STRICT_ESCALATION_CASES | BROAD_ONLY_ESCALATION_CASES)],
)
def test_dataset_escalation_cases_are_the_designed_ones(mode, expected):
    assert set(cases_by_recipient(escalation_cases(mode))) == expected


def test_broad_mode_flags_dataset_escalation_strict_misses():
    case = cases_by_recipient(escalation_cases(BROAD))[("U05", "ROSA MEDINA")]

    assert DETECTION_MODES[BROAD].escalation_ratio <= case.evidence["escalation_ratio"]
    assert case.evidence["escalation_ratio"] < DETECTION_MODES[STRICT].escalation_ratio
    assert ("U05", "ROSA MEDINA") not in cases_by_recipient(escalation_cases(STRICT))
