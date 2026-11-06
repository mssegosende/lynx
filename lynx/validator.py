import pandas as pd

from lynx.config import RECENT_HISTORY_DAYS, WITH_PROFILE, WITHOUT_PROFILE
from lynx.llm_client import request_assessment
from lynx.prompts import (
    AMBIGUOUS_RECIPIENT_SECTION,
    CASE_SECTION,
    PATTERN_DESCRIPTIONS,
    PROFILE_SECTION,
    SYSTEM_INSTRUCTION_WITH_PROFILE,
    SYSTEM_INSTRUCTION_WITHOUT_PROFILE,
)

PROMPT_COLUMNS = ["date", "amount", "type", "raw_description", "channel"]

SYSTEM_INSTRUCTIONS = {
    WITH_PROFILE: SYSTEM_INSTRUCTION_WITH_PROFILE,
    WITHOUT_PROFILE: SYSTEM_INSTRUCTION_WITHOUT_PROFILE,
}

INCOME_DERIVED_SUFFIX = "_to_monthly_income"


def visible_evidence(evidence, variant):
    if variant == WITH_PROFILE:
        return evidence
    return {key: value for key, value in evidence.items() if not key.endswith(INCOME_DERIVED_SUFFIX)}


def format_evidence(evidence):
    return "\n".join(f"- {key}: {value}" for key, value in evidence.items())


def format_transactions(transactions):
    if transactions.empty:
        return "No other transactions in this period."
    return transactions[PROMPT_COLUMNS].to_string(index=False)


def format_profile(profile):
    return PROFILE_SECTION.format(
        name=profile["name"],
        age=profile["age"],
        occupation=profile["occupation"],
        monthly_income=f"{profile['monthly_income']:,.0f}",
        location=profile["location"],
        bio=profile["bio"],
    )


def format_ambiguous_recipient(case):
    if not case.is_ambiguous:
        return ""
    return AMBIGUOUS_RECIPIENT_SECTION.format(
        ambiguous_names=", ".join(case.evidence["ambiguous_names"]),
        candidates=", ".join(case.recipient_candidates),
    )


def build_case_prompt(case, transactions, profiles, variant):
    if variant not in SYSTEM_INSTRUCTIONS:
        raise ValueError(f"Unknown prompt variant {variant!r}")

    user_transactions = transactions[transactions["user_id"] == case.user_id].sort_values("date")
    is_flagged = user_transactions["transaction_id"].isin(case.transaction_ids)
    flagged_transactions = user_transactions[is_flagged]

    history_start = flagged_transactions["date"].min() - pd.Timedelta(days=RECENT_HISTORY_DAYS)
    history_end = flagged_transactions["date"].max()
    in_history_window = user_transactions["date"].between(history_start, history_end)
    other_transactions = user_transactions[~is_flagged & in_history_window]

    profile_section = format_profile(profiles.loc[case.user_id]) if variant == WITH_PROFILE else ""
    case_section = CASE_SECTION.format(
        pattern=case.pattern,
        pattern_description=PATTERN_DESCRIPTIONS[case.pattern],
        evidence=format_evidence(visible_evidence(case.evidence, variant)),
        ambiguous_recipient=format_ambiguous_recipient(case),
        flagged_transactions=format_transactions(flagged_transactions),
        recent_history=format_transactions(other_transactions),
    )
    return profile_section + case_section


def validate_case(case, transactions, profiles, model_name, variant):
    prompt = build_case_prompt(case, transactions, profiles, variant)
    return request_assessment(prompt, model_name, SYSTEM_INSTRUCTIONS[variant])
