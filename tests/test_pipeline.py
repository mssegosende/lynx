import pytest

import run
from lynx import graph
from lynx.config import BROAD, RULES_ONLY, STRICT, WITH_PROFILE, WITHOUT_PROFILE
from lynx.decision import Action
from lynx.llm_client import AssessmentResult
from lynx.schemas import CaseAssessment

LOW_RISK = CaseAssessment(
    supporting_signals=[], mitigating_signals=[], reasoning="", risk_level="low", confidence=0.95
)


@pytest.fixture
def validation_calls(monkeypatch):
    calls = []

    def fake_validate_case(case, transactions, profiles, model_name, variant):
        calls.append((case.user_id, case.pattern, model_name, variant))
        return AssessmentResult(model_name=model_name, assessment=LOW_RISK, input_tokens=100)

    monkeypatch.setattr(graph, "validate_case", fake_validate_case)
    return calls


def run_graph(mode, variant, model_name="fake-model"):
    return graph.build_pipeline().invoke({"mode": mode, "variant": variant, "model_name": model_name})


def test_rules_only_pipeline_never_calls_the_llm(validation_calls):
    state = run_graph(BROAD, RULES_ONLY)

    assert validation_calls == []
    assert state["results"] == [None] * len(state["cases"])


def test_rules_only_pipeline_alerts_clear_cases_and_reviews_ambiguous_ones(validation_calls):
    state = run_graph(BROAD, RULES_ONLY)

    for case, action in zip(state["cases"], state["actions"]):
        assert action == (Action.HUMAN_REVIEW if case.is_ambiguous else Action.ALERT)
    assert any(case.is_ambiguous for case in state["cases"])


@pytest.mark.parametrize("variant", [WITH_PROFILE, WITHOUT_PROFILE])
def test_llm_pipeline_validates_every_case_with_the_requested_variant(validation_calls, variant):
    state = run_graph(BROAD, variant)

    assert len(validation_calls) == len(state["cases"])
    assert {call[3] for call in validation_calls} == {variant}
    assert {call[2] for call in validation_calls} == {"fake-model"}


def test_llm_pipeline_keeps_ambiguous_cases_out_of_no_alert(validation_calls):
    state = run_graph(BROAD, WITH_PROFILE)

    for case, action in zip(state["cases"], state["actions"]):
        assert action == (Action.HUMAN_REVIEW if case.is_ambiguous else Action.NO_ALERT)


def test_pipeline_uses_the_requested_detection_mode(validation_calls):
    strict_cases = run_graph(STRICT, RULES_ONLY)["cases"]
    broad_cases = run_graph(BROAD, RULES_ONLY)["cases"]

    assert len(strict_cases) < len(broad_cases)
    assert {case.user_id for case in broad_cases} - {case.user_id for case in strict_cases} == {"U10"}


def test_unknown_pipeline_variant_is_rejected(validation_calls):
    with pytest.raises(ValueError):
        run_graph(BROAD, "profile_only")


def test_records_carry_mode_variant_and_ambiguity(validation_calls):
    records = run.run_pipeline(BROAD, WITH_PROFILE, "fake-model")

    assert {record["mode"] for record in records} == {BROAD}
    assert {record["variant"] for record in records} == {WITH_PROFILE}
    ambiguous = [record for record in records if record["is_ambiguous"]]
    assert ambiguous
    assert all(record["recipient_candidates"] == ["LUCAS BRENNAN", "LUCIA BARROS"] for record in ambiguous)
    assert all(record["risk_level"] == "low" and record["input_tokens"] == 100 for record in records)


def test_rules_only_records_have_no_llm_fields(validation_calls):
    records = run.run_pipeline(BROAD, RULES_ONLY, "fake-model")

    assert all("risk_level" not in record and "model_name" not in record for record in records)


@pytest.mark.parametrize(
    "mode, variant, expected",
    [
        (BROAD, RULES_ONLY, "pipeline_output_broad_rules_only.json"),
        (BROAD, WITH_PROFILE, "pipeline_output_broad_with_profile_gemini-x.json"),
        (STRICT, WITHOUT_PROFILE, "pipeline_output_strict_without_profile_gemini-x.json"),
    ],
)
def test_output_name_identifies_the_run(mode, variant, expected):
    assert run.output_name(mode, variant, "gemini-x") == expected
