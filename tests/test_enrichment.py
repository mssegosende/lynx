import pandas as pd
import pytest

from lynx.enrichment import enrich_transactions
from lynx.loader import load_transactions


@pytest.fixture(scope="module")
def enriched_dataset():
    return enrich_transactions(load_transactions())


def p2p_rows_of(enriched, user_id):
    return enriched[(enriched["user_id"] == user_id) & enriched["is_p2p"]]


def test_recipients_are_resolved_only_for_outgoing_transfers():
    transactions = pd.DataFrame(
        [
            {"user_id": "U99", "raw_description": "ZELLE PMT TO N PRICE", "type": "debit", "channel": "Zelle"},
            {"user_id": "U99", "raw_description": "ZELLE TO NINA PRICE", "type": "debit", "channel": "Zelle"},
            {"user_id": "U99", "raw_description": "ZELLE FROM NINA PRICE", "type": "credit", "channel": "Zelle"},
            {"user_id": "U99", "raw_description": "POS GRACE HALL BAKERY", "type": "debit", "channel": "POS"},
        ]
    )

    enriched = enrich_transactions(transactions)

    assert enriched["is_p2p"].tolist() == [True, True, False, False]
    assert enriched["recipient_name"].iloc[:2].tolist() == ["NINA PRICE", "NINA PRICE"]
    assert enriched["recipient_name"].iloc[2:].isna().all()
    assert not enriched["recipient_ambiguous"].any()


def test_recipients_are_resolved_per_user():
    transactions = pd.DataFrame(
        [
            {"user_id": "U98", "raw_description": "ZELLE TO LU B", "type": "debit", "channel": "Zelle"},
            {"user_id": "U98", "raw_description": "ZELLE TO LUCAS BRENNAN", "type": "debit", "channel": "Zelle"},
            {"user_id": "U99", "raw_description": "ZELLE TO LUCIA BARROS", "type": "debit", "channel": "Zelle"},
        ]
    )

    enriched = enrich_transactions(transactions)

    assert enriched["recipient_name"].iloc[0] == "LUCAS BRENNAN"
    assert not enriched["recipient_ambiguous"].iloc[0]


def test_dataset_middle_initial_variants_share_one_recipient(enriched_dataset):
    transfers = p2p_rows_of(enriched_dataset, "U01")

    assert set(transfers["recipient_raw"]) == {"VICTOR HALE", "V HALE", "VICTOR J HALE"}
    assert set(transfers["recipient_name"]) == {"VICTOR HALE"}


def test_dataset_ambiguous_abbreviation_is_flagged_with_candidates(enriched_dataset):
    transfers = p2p_rows_of(enriched_dataset, "U07")
    ambiguous = transfers[transfers["recipient_ambiguous"]]

    assert len(ambiguous) == 2
    assert set(ambiguous["recipient_raw"]) == {"LU B"}
    assert all(candidates == ("LUCAS BRENNAN", "LUCIA BARROS") for candidates in ambiguous["recipient_candidates"])
    assert not transfers[~transfers["recipient_ambiguous"]]["recipient_name"].eq("LU B").any()


def test_dataset_business_paid_by_zelle_is_a_business(enriched_dataset):
    transfers = p2p_rows_of(enriched_dataset, "U06")

    assert transfers["recipient_kind"].tolist() == ["business"]


def test_dataset_community_hall_without_legal_suffix_is_a_business(enriched_dataset):
    transfers = p2p_rows_of(enriched_dataset, "U04")
    hall_payments = transfers[transfers["recipient_raw"] == "HILLSIDE COMMUNITY HALL"]

    assert len(hall_payments) == 4
    assert set(hall_payments["recipient_kind"]) == {"business"}
    assert set(transfers[transfers["recipient_raw"] == "GRACE QUIST"]["recipient_kind"]) == {"person"}
