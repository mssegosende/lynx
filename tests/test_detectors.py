import pandas as pd
import pytest

from lynx.config import BROAD, DETECTION_MODES, STRICT, thresholds_for
from lynx.detectors import DETECTORS
from lynx.detectors.escalating import detect_escalating_transfers
from lynx.detectors.money_mule import detect_money_mule
from lynx.detectors.out_of_profile import detect_out_of_profile_spending, is_card_not_present
from lynx.enrichment import enrich_transactions
from lynx.loader import DATA_DIRECTORY, load_profiles, load_transactions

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


def make_activity(user_id, rows):
    frame = pd.DataFrame(
        [
            {
                "transaction_id": f"X{number:03d}",
                "user_id": user_id,
                "date": pd.Timestamp(date),
                "amount": amount,
                "type": kind,
                "raw_description": description,
                "category": "transfer",
                "channel": "Zelle" if "ZELLE" in description else "ACH",
            }
            for number, (date, amount, kind, description) in enumerate(rows, start=1)
        ]
    )
    return enrich_transactions(frame)


def mule_cases(mode, transactions=TRANSACTIONS, profiles=PROFILES):
    return detect_money_mule(transactions, profiles, thresholds_for(mode))


def mule_case_of(user_id, mode):
    return next(case for case in mule_cases(mode) if case.user_id == user_id)


def test_money_mule_pairs_every_deposit_with_its_outflow():
    case = mule_case_of("U03", STRICT)

    assert case.evidence["pair_count"] == 4
    assert len(case.transaction_ids) == 8


def test_broad_mode_flags_mule_case_strict_misses():
    assert "U09" not in {case.user_id for case in mule_cases(STRICT)}
    case = mule_case_of("U09", BROAD)

    assert case.evidence["pair_count"] == 2
    assert case.evidence["max_hours_to_forward"] > DETECTION_MODES[STRICT].forwarding_window_hours
    assert case.evidence["forwarded_share"] < DETECTION_MODES[STRICT].minimum_forwarded_share


@pytest.mark.parametrize("mode", [STRICT, BROAD])
def test_club_dues_do_not_pair_with_income(mode):
    hall_ids = set(TRANSACTIONS.loc[TRANSACTIONS["recipient_name"] == "HILLSIDE COMMUNITY HALL", "transaction_id"])
    flagged_ids = {transaction_id for case in mule_cases(mode) for transaction_id in case.transaction_ids}

    assert len(hall_ids) == 4
    assert not hall_ids & flagged_ids


def test_outflow_is_paired_with_the_most_recent_deposit():
    transactions = make_activity("U99", [
        ("2026-01-01 06:00", 2100, "credit", "PENSION PMT"),
        ("2026-01-02 08:30", 1650, "credit", "ZELLE FROM MAYA ORTIZ"),
        ("2026-01-02 19:00", 1500, "debit", "ZELLE TO NINA PRICE"),
    ])

    case, = mule_cases(BROAD, transactions, one_user_profiles("U99"))
    assert case.transaction_ids == ("X002", "X003")


def test_one_outflow_forwards_at_most_one_deposit():
    transactions = make_activity("U99", [
        ("2026-01-01 06:00", 1600, "credit", "PENSION PMT"),
        ("2026-01-01 09:00", 1550, "credit", "ACH DEPOSIT REFUND"),
        ("2026-01-02 10:00", 1500, "debit", "ZELLE TO NINA PRICE"),
    ])

    case, = mule_cases(BROAD, transactions, one_user_profiles("U99"))
    assert case.evidence["pair_count"] == 1
    assert len(case.transaction_ids) == 2


def test_outflow_larger_than_deposit_is_not_forwarding():
    transactions = make_activity("U99", [
        ("2026-01-01 06:00", 1000, "credit", "PENSION PMT"),
        ("2026-01-01 18:00", 1200, "debit", "ZELLE TO NINA PRICE"),
    ])

    assert mule_cases(BROAD, transactions, one_user_profiles("U99")) == []


@pytest.mark.parametrize("mode", [STRICT, BROAD])
def test_transaction_ids_in_a_case_are_unique(mode):
    for detector in DETECTORS:
        for case in detector(TRANSACTIONS, PROFILES, thresholds_for(mode)):
            assert len(case.transaction_ids) == len(set(case.transaction_ids)), (detector.__name__, case.user_id)


@pytest.mark.parametrize("mode, expected", [(STRICT, {"U03", "U04"}), (BROAD, {"U03", "U04", "U09"})])
def test_dataset_money_mule_cases_are_the_designed_ones(mode, expected):
    assert {case.user_id for case in mule_cases(mode)} == expected


def spending_cases(mode, transactions=TRANSACTIONS, profiles=PROFILES):
    return detect_out_of_profile_spending(transactions, profiles, thresholds_for(mode))


def spending_case_of(user_id, mode):
    return next(case for case in spending_cases(mode) if case.user_id == user_id)


def descriptions_of(transaction_ids):
    return set(TRANSACTIONS.loc[TRANSACTIONS["transaction_id"].isin(transaction_ids), "raw_description"])


def test_incident_grouping_adds_small_charges_from_same_incident():
    case = spending_case_of("U05", STRICT)
    descriptions = descriptions_of(case.transaction_ids)

    assert case.evidence["incident_charge_count"] == 3
    assert {
        "POS KAVARNA LIPA PRAHA CZ",
        "POS BAR NOVA PRAHA CZ",
        "POS RAIL TICKETS BUDAPEST HU",
    } <= descriptions
    assert case.evidence["locations"] == ["CZ", "HU"]


def test_incident_grouping_skips_routine_charges_in_window():
    case = spending_case_of("U05", STRICT)
    descriptions = descriptions_of(case.transaction_ids)

    assert "POS HILLTOP GROCERS DULUTH MN" not in descriptions
    assert "POS CORNERSTONE PHARMACY DULUTH MN" not in descriptions


def test_physical_home_location_case_groups_no_incident_charges():
    case = spending_case_of("U10", BROAD)

    assert case.evidence["incident_charge_count"] == 0
    assert len(case.transaction_ids) == 1


def test_broad_mode_flags_spending_case_strict_misses():
    assert "U10" not in {case.user_id for case in spending_cases(STRICT)}
    case = spending_case_of("U10", BROAD)

    assert DETECTION_MODES[BROAD].spending_to_income_ratio <= case.evidence["window_to_monthly_income"]
    assert case.evidence["window_to_monthly_income"] < DETECTION_MODES[STRICT].spending_to_income_ratio


@pytest.mark.parametrize("mode, expected", [(STRICT, {"U05", "U06", "U09"}), (BROAD, {"U05", "U06", "U09", "U10"})])
def test_dataset_spending_cases_are_the_designed_ones(mode, expected):
    assert {case.user_id for case in spending_cases(mode)} == expected


def test_every_pattern_has_a_real_case_and_a_decoy():
    labels = pd.read_csv(DATA_DIRECTORY / "labels.csv").set_index("transaction_id")["label"]
    outcomes = {}
    for detector in DETECTORS:
        for case in detector(TRANSACTIONS, PROFILES, thresholds_for(BROAD)):
            case_labels = set(labels.loc[list(case.transaction_ids)])
            outcome = "decoy" if case_labels == {"benign"} else "real"
            outcomes.setdefault(case.pattern, set()).add(outcome)

    assert outcomes == {
        "escalating_transfers": {"real", "decoy"},
        "money_mule": {"real", "decoy"},
        "out_of_profile_spending": {"real", "decoy"},
    }


@pytest.mark.parametrize(
    "description, expected",
    [
        ("POS WWW.VOLTAGADGETS.COM", True),
        ("POS LUXEWATCH ONLINE", True),
        ("POS ATLANTICA AIRWAYS ONLINE", True),
        ("POS HILLTOP GROCERS DULUTH MN", False),
        ("POS HOTEL VLTAVA PRAHA CZ", False),
    ],
)
def test_card_not_present_is_recognized(description, expected):
    assert is_card_not_present(description) is expected


def test_home_state_online_incident_groups_new_online_merchants():
    case = spending_case_of("U09", STRICT)
    descriptions = descriptions_of(case.transaction_ids)

    assert {"POS WWW.QUICKSTREAM.COM", "POS WWW.APPVAULT.COM", "POS SHIPFAST ONLINE"} <= descriptions
    assert case.evidence["locations"] == []


def test_online_grouping_includes_legit_new_online_purchase():
    case = spending_case_of("U09", STRICT)

    assert "POS WWW.GARDENSEEDCO.COM" in descriptions_of(case.transaction_ids)


def test_online_grouping_skips_physical_home_charges_and_bills():
    case = spending_case_of("U09", STRICT)
    case_rows = TRANSACTIONS[TRANSACTIONS["transaction_id"].isin(case.transaction_ids)]
    window_start = case_rows["date"].min()
    window_end = window_start + pd.Timedelta(days=DETECTION_MODES[STRICT].spending_window_days)
    window = TRANSACTIONS[
        (TRANSACTIONS["user_id"] == "U09") & (TRANSACTIONS["date"] >= window_start) & (TRANSACTIONS["date"] < window_end)
    ]
    home_charges = set(window.loc[window["raw_description"].str.endswith(" BOISE ID"), "transaction_id"])
    bills = set(window.loc[window["channel"] == "ACH", "transaction_id"])

    assert home_charges and bills
    assert not (home_charges | bills) & set(case.transaction_ids)


def test_online_grouping_skips_online_merchants_used_before_the_window():
    transactions = make_activity("U99", [
        ("2026-01-05 10:00", 12.00, "debit", "POS WWW.KNOWNSHOP.COM"),
        ("2026-01-10 10:00", 40.00, "debit", "POS GREENLEAF MARKET BOISE ID"),
        ("2026-01-12 10:00", 35.00, "debit", "POS GREENLEAF MARKET BOISE ID"),
        ("2026-02-09 02:00", 3500.00, "debit", "POS WWW.BIGTICKET.COM"),
        ("2026-02-09 02:10", 15.00, "debit", "POS WWW.KNOWNSHOP.COM"),
        ("2026-02-09 02:20", 9.00, "debit", "POS WWW.NEWSHOP.COM"),
    ]).assign(channel="POS")
    profiles = one_user_profiles("U99").assign(location="Boise, ID")

    case, = spending_cases(STRICT, transactions, profiles)
    grouped = set(transactions.loc[transactions["transaction_id"].isin(case.transaction_ids), "raw_description"])

    assert "POS WWW.NEWSHOP.COM" in grouped
    assert "POS WWW.KNOWNSHOP.COM" not in grouped
    assert len(case.transaction_ids) == 2
