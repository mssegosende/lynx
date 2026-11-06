import argparse
import json
from dataclasses import asdict
from pathlib import Path

from lynx.config import DEFAULT_DETECTION_MODE, DETECTION_MODES, PIPELINE_VARIANTS, PRIMARY_MODEL, RULES_ONLY, WITH_PROFILE
from lynx.graph import build_pipeline

REPORTS_DIRECTORY = Path(__file__).resolve().parent / "reports"


def output_name(mode, variant, model_name):
    parts = ["pipeline_output", mode, variant] + ([model_name] if variant != RULES_ONLY else [])
    return "_".join(parts) + ".json"


def build_records(state):
    records = []
    for case, result, action in zip(state["cases"], state["results"], state["actions"]):
        record = {
            "user_id": case.user_id,
            "pattern": case.pattern,
            "transaction_ids": list(case.transaction_ids),
            "is_ambiguous": case.is_ambiguous,
            "recipient_candidates": list(case.recipient_candidates),
            "mode": state["mode"],
            "variant": state["variant"],
            "action": str(action),
        }
        if result is not None:
            if result.assessment is not None:
                record.update(result.assessment.model_dump(mode="json"))
            record.update({key: value for key, value in asdict(result).items() if key != "assessment"})
        records.append(record)
    return records


def run_pipeline(mode, variant, model_name):
    state = build_pipeline().invoke(
        {"mode": mode, "variant": variant, "model_name": None if variant == RULES_ONLY else model_name}
    )
    return build_records(state)


def main():
    parser = argparse.ArgumentParser(description="Run the Lynx pipeline and save its decisions.")
    parser.add_argument("--mode", choices=sorted(DETECTION_MODES), default=DEFAULT_DETECTION_MODE)
    parser.add_argument("--variant", choices=PIPELINE_VARIANTS, default=WITH_PROFILE)
    parser.add_argument("--model", default=PRIMARY_MODEL)
    arguments = parser.parse_args()

    records = run_pipeline(arguments.mode, arguments.variant, arguments.model)
    for record in records:
        print(record["user_id"], record["pattern"], record["action"], record.get("risk_level"), record.get("confidence"))

    REPORTS_DIRECTORY.mkdir(exist_ok=True)
    output_path = REPORTS_DIRECTORY / output_name(arguments.mode, arguments.variant, arguments.model)
    output_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"Saved {len(records)} cases to {output_path}")


if __name__ == "__main__":
    main()
