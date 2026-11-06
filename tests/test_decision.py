import pytest

from lynx.cases import FlaggedCase
from lynx.decision import Action, decide, decide_rules_only
from lynx.schemas import CaseAssessment

CLEAR_CASE = FlaggedCase(user_id="U99", pattern="escalating_transfers", transaction_ids=("X001",), evidence={})
AMBIGUOUS_CASE = FlaggedCase(
    user_id="U99",
    pattern="escalating_transfers",
    transaction_ids=("X001", "X002"),
    evidence={},
    ambiguous_transaction_ids=("X002",),
    recipient_candidates=("LUCAS BRENNAN", "LUCIA BARROS"),
)


def make_assessment(risk_level, confidence):
    return CaseAssessment(
        supporting_signals=[],
        mitigating_signals=[],
        reasoning="",
        risk_level=risk_level,
        confidence=confidence,
    )


def test_confident_high_risk_alerts():
    assert decide(make_assessment("high", 0.9), CLEAR_CASE) == Action.ALERT


def test_confident_low_risk_is_dismissed():
    assert decide(make_assessment("low", 0.9), CLEAR_CASE) == Action.NO_ALERT


def test_alerting_needs_less_confidence_than_dismissing():
    assert decide(make_assessment("high", 0.7), CLEAR_CASE) == Action.ALERT
    assert decide(make_assessment("low", 0.7), CLEAR_CASE) == Action.HUMAN_REVIEW


def test_medium_risk_goes_to_human_review():
    assert decide(make_assessment("medium", 0.95), CLEAR_CASE) == Action.HUMAN_REVIEW


def test_uncertain_high_risk_goes_to_human_review():
    assert decide(make_assessment("high", 0.4), CLEAR_CASE) == Action.HUMAN_REVIEW


@pytest.mark.parametrize("case", [CLEAR_CASE, AMBIGUOUS_CASE])
def test_failed_assessment_goes_to_human_review(case):
    assert decide(None, case) == Action.HUMAN_REVIEW


@pytest.mark.parametrize("confidence", [0.8, 0.95, 1.0])
def test_ambiguous_case_is_never_dismissed_automatically(confidence):
    assert decide(make_assessment("low", confidence), AMBIGUOUS_CASE) == Action.HUMAN_REVIEW


def test_ambiguous_case_can_still_alert():
    assert decide(make_assessment("high", 0.9), AMBIGUOUS_CASE) == Action.ALERT


def test_rules_only_sends_ambiguous_case_to_human_review():
    assert decide_rules_only(AMBIGUOUS_CASE) == Action.HUMAN_REVIEW


def test_rules_only_alerts_every_clear_case():
    assert decide_rules_only(CLEAR_CASE) == Action.ALERT
