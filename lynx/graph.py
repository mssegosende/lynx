from typing import TypedDict

import pandas as pd
from langgraph.graph import END, START, StateGraph

from lynx.cases import FlaggedCase
from lynx.config import PIPELINE_VARIANTS, RULES_ONLY, thresholds_for
from lynx.decision import Action, decide, decide_rules_only
from lynx.detectors import DETECTORS
from lynx.enrichment import enrich_transactions
from lynx.llm_client import AssessmentResult
from lynx.loader import load_profiles, load_transactions
from lynx.validator import validate_case


class PipelineState(TypedDict, total=False):
    mode: str
    variant: str
    model_name: str | None
    transactions: pd.DataFrame
    profiles: pd.DataFrame
    cases: list[FlaggedCase]
    results: list[AssessmentResult | None]
    actions: list[Action]


def load_data(state):
    return {"transactions": enrich_transactions(load_transactions()), "profiles": load_profiles()}


def detect_patterns(state):
    thresholds = thresholds_for(state["mode"])
    cases = [
        case
        for detector in DETECTORS
        for case in detector(state["transactions"], state["profiles"], thresholds)
    ]
    return {"cases": cases}


def route_after_detection(state):
    if state["variant"] not in PIPELINE_VARIANTS:
        raise ValueError(f"Unknown pipeline variant {state['variant']!r}")
    return "decide_with_rules" if state["variant"] == RULES_ONLY else "validate_cases"


def validate_cases(state):
    results = [
        validate_case(case, state["transactions"], state["profiles"], state["model_name"], state["variant"])
        for case in state["cases"]
    ]
    return {"results": results}


def decide_with_llm(state):
    actions = [decide(result.assessment, case) for case, result in zip(state["cases"], state["results"])]
    return {"actions": actions}


def decide_with_rules(state):
    return {
        "results": [None] * len(state["cases"]),
        "actions": [decide_rules_only(case) for case in state["cases"]],
    }


def build_pipeline():
    graph = StateGraph(PipelineState)
    graph.add_node("load_data", load_data)
    graph.add_node("detect_patterns", detect_patterns)
    graph.add_node("validate_cases", validate_cases)
    graph.add_node("decide_with_llm", decide_with_llm)
    graph.add_node("decide_with_rules", decide_with_rules)
    graph.add_edge(START, "load_data")
    graph.add_edge("load_data", "detect_patterns")
    graph.add_conditional_edges("detect_patterns", route_after_detection, ["validate_cases", "decide_with_rules"])
    graph.add_edge("validate_cases", "decide_with_llm")
    graph.add_edge("decide_with_llm", END)
    graph.add_edge("decide_with_rules", END)
    return graph.compile()
