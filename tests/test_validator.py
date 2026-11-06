import pytest

from lynx import llm_client, validator
from lynx.config import BROAD, PRIMARY_MODEL, WITH_PROFILE, WITHOUT_PROFILE, thresholds_for
from lynx.detectors import DETECTORS
from lynx.enrichment import enrich_transactions
from lynx.loader import load_profiles, load_transactions
from lynx.llm_client import AssessmentResult
from lynx.prompts import SYSTEM_INSTRUCTION_WITH_PROFILE, SYSTEM_INSTRUCTION_WITHOUT_PROFILE
from lynx.schemas import CaseAssessment
from tests.conftest import GeminiBlockedError

TRANSACTIONS = enrich_transactions(load_transactions())
PROFILES = load_profiles()
CASES = [case for detector in DETECTORS for case in detector(TRANSACTIONS, PROFILES, thresholds_for(BROAD))]

CATEGORY_SENTINEL = "CATEGORY-SENTINEL-7Q2"


def case_for(user_id, recipient=None):
    return next(
        case
        for case in CASES
        if case.user_id == user_id and (recipient is None or case.evidence.get("recipient_name") == recipient)
    )


def prompt_for(case, variant):
    return validator.build_case_prompt(case, TRANSACTIONS, PROFILES, variant)


def profile_values(user_id):
    profile = PROFILES.loc[user_id]
    return [
        profile["name"],
        f"Age: {profile['age']}",
        profile["occupation"],
        f"{profile['monthly_income']:,.0f}",
        profile["location"],
        profile["bio"],
    ]


def test_prompt_with_ambiguous_recipient_lists_candidates():
    prompt = prompt_for(case_for("U07", "LUCIA BARROS"), WITH_PROFILE)

    assert "Recipient identity is uncertain." in prompt
    assert "LU B" in prompt
    assert "LUCAS BRENNAN, LUCIA BARROS" in prompt


def test_prompt_without_ambiguity_has_no_uncertainty_section():
    prompt = prompt_for(case_for("U02", "TOMAS IBARRA"), WITH_PROFILE)

    assert "Recipient identity is uncertain." not in prompt


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.user_id}-{case.pattern}")
def test_prompt_without_profile_omits_profile(case):
    prompt = prompt_for(case, WITHOUT_PROFILE)

    for value in profile_values(case.user_id):
        assert value not in prompt
    assert "monthly_income" not in prompt
    assert "User profile" not in prompt


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.user_id}-{case.pattern}")
def test_prompt_with_profile_includes_profile(case):
    prompt = prompt_for(case, WITH_PROFILE)

    for value in profile_values(case.user_id):
        assert value in prompt


@pytest.mark.parametrize("variant", [WITH_PROFILE, WITHOUT_PROFILE])
@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.user_id}-{case.pattern}")
def test_prompt_never_includes_category(case, variant):
    marked_transactions = TRANSACTIONS.assign(category=CATEGORY_SENTINEL)

    prompt = validator.build_case_prompt(case, marked_transactions, PROFILES, variant)

    assert CATEGORY_SENTINEL not in prompt
    assert "category" not in prompt.lower()


def test_unknown_prompt_variant_is_rejected():
    with pytest.raises(ValueError):
        prompt_for(CASES[0], "profile_only")


def test_unit_tests_cannot_reach_gemini():
    with pytest.raises(GeminiBlockedError):
        llm_client.get_client()
    with pytest.raises(GeminiBlockedError):
        validator.validate_case(CASES[0], TRANSACTIONS, PROFILES, PRIMARY_MODEL, WITH_PROFILE)


@pytest.mark.parametrize(
    "variant, expected_instruction",
    [(WITH_PROFILE, SYSTEM_INSTRUCTION_WITH_PROFILE), (WITHOUT_PROFILE, SYSTEM_INSTRUCTION_WITHOUT_PROFILE)],
)
def test_validate_case_sends_the_variant_instruction(monkeypatch, variant, expected_instruction):
    calls = []
    assessment = CaseAssessment(
        supporting_signals=[], mitigating_signals=[], reasoning="", risk_level="low", confidence=0.9
    )

    def fake_call_model(prompt, model_name, system_instruction):
        calls.append((prompt, model_name, system_instruction))
        return AssessmentResult(model_name=model_name, assessment=assessment)

    monkeypatch.setattr(llm_client, "call_model", fake_call_model)
    case = case_for("U02", "TOMAS IBARRA")

    result = validator.validate_case(case, TRANSACTIONS, PROFILES, PRIMARY_MODEL, variant)

    assert result.assessment == assessment
    prompt, model_name, system_instruction = calls[0]
    assert system_instruction == expected_instruction
    assert prompt == prompt_for(case, variant)
    assert model_name == PRIMARY_MODEL
