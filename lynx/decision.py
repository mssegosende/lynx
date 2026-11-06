from enum import StrEnum

from lynx.config import ALERT_CONFIDENCE_THRESHOLD, DISMISS_CONFIDENCE_THRESHOLD
from lynx.schemas import RiskLevel


class Action(StrEnum):
    ALERT = "alert"
    HUMAN_REVIEW = "human_review"
    NO_ALERT = "no_alert"


def decide_from_assessment(assessment):
    if assessment is None:
        return Action.HUMAN_REVIEW
    if assessment.risk_level == RiskLevel.HIGH and assessment.confidence >= ALERT_CONFIDENCE_THRESHOLD:
        return Action.ALERT
    if assessment.risk_level == RiskLevel.LOW and assessment.confidence >= DISMISS_CONFIDENCE_THRESHOLD:
        return Action.NO_ALERT
    return Action.HUMAN_REVIEW


def decide(assessment, case):
    action = decide_from_assessment(assessment)
    if action == Action.NO_ALERT and case.is_ambiguous:
        return Action.HUMAN_REVIEW
    return action


def decide_rules_only(case):
    return Action.HUMAN_REVIEW if case.is_ambiguous else Action.ALERT
