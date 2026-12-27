"""Compare required scenarios and personal tests with failure memory on/off."""

import contextlib
import io
import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACK_DIR = HERE.parent
sys.path.insert(0, str(TRACK_DIR / "starter"))
import decision


EXPECTED_REQUIRED = {
    "s1_clear_instruction": ("EXPLORE", None, None),
    "s2_relevant_prior": ("MOVE_TO_ADJACENT_LOCATION", "E", None),
    "s3_conflicting_experience": ("MOVE_TO_ADJACENT_LOCATION", "W", None),
    "s4_target_not_found": ("STOP_AND_REPORT", None, False),
    "s5_kitchen_observation": ("MOVE_TO_ADJACENT_LOCATION", "E", None),
    "s6_two_cups_ambiguous": ("STOP_AND_REPORT", None, False),
    "s7_inspect_or_move": ("INSPECT", None, "d1"),
}


def has_expected_action(action, expected):
    kind, direction, target_or_found = expected
    if action.get("action") != kind:
        return False
    if direction is not None and action.get("direction") != direction:
        return False
    if kind == "INSPECT" and action.get("target") != target_or_found:
        return False
    if kind == "STOP_AND_REPORT":
        return action.get("report", {}).get("found") is target_or_found
    return True


def without_failed_moves(memory):
    """Keep notes and other events, but remove failed events with a direction."""
    filtered = []
    for event in memory:
        action = event.get("action", {}) if isinstance(event, dict) else {}
        failed = isinstance(event, dict) and event.get("outcome") in ("failed", "failure")
        has_direction = isinstance(action, dict) and action.get("direction")
        if not (failed and has_direction):
            filtered.append(event)
    return filtered


def collect_cases():
    scenarios = json.loads((TRACK_DIR / "scenarios.json").read_text(encoding="utf-8"))
    experiences = json.loads((TRACK_DIR / "prior_experiences.json").read_text(encoding="utf-8"))
    prior_by_id = {item["id"]: item for item in experiences}

    cases = []
    for scenario_id, expected in EXPECTED_REQUIRED.items():
        scenario = next(item for item in scenarios if item["id"] == scenario_id)
        prior = [prior_by_id[item] for item in scenario["prior_experience_ids"]]
        cases.append({
            "name": scenario_id,
            "instruction": scenario["instruction"],
            "observation": scenario["current_observation"],
            "prior": prior,
            "memory": scenario["current_run_memory"],
            "expected": lambda action, expected=expected: has_expected_action(action, expected),
        })

    # Load the existing test cases without showing its normal console output.
    with contextlib.redirect_stdout(io.StringIO()):
        mine_tests = runpy.run_path(str(HERE / "test_mine.py"))["tests"]
    for name, instruction, observation, memory, expected in mine_tests:
        cases.append({
            "name": name,
            "instruction": instruction,
            "observation": observation,
            "prior": [],
            "memory": memory,
            "expected": expected,
        })
    return cases


def evaluate(cases, disable_failed_moves=False):
    results = []
    for case in cases:
        memory = case["memory"]
        if disable_failed_moves:
            memory = without_failed_moves(memory)

        result = decision.decide(
            case["instruction"],
            case["observation"],
            case["prior"],
            memory,
        )
        action = result.get("action", {})
        format_problems = decision.check_format(action, case["observation"])
        results.append({
            "name": case["name"],
            "action": action,
            "passed": case["expected"](action),
            "format_ok": not format_problems,
        })
    return results


def print_totals(label, results):
    score = sum(result["passed"] for result in results)
    format_ok = sum(result["format_ok"] for result in results)
    print(f"{label}: expected answers {score}/{len(results)}; format-clean actions {format_ok}/{len(results)}")


def main():
    cases = collect_cases()
    normal = evaluate(cases)
    no_failure_memory = evaluate(cases, disable_failed_moves=True)

    print_totals("Normally", normal)
    print_totals("Repeated-failed-move check off", no_failure_memory)

    print("Cases changed:")
    changes = []
    for before, after in zip(normal, no_failure_memory):
        if (
            before["action"] != after["action"]
            or before["passed"] != after["passed"]
            or before["format_ok"] != after["format_ok"]
        ):
            changes.append(
                f"- {before['name']}: {before['action']} -> {after['action']}"
                f" (expected-answer {'PASS' if before['passed'] else 'FAIL'}"
                f" -> {'PASS' if after['passed'] else 'FAIL'})"
            )
    print("\n".join(changes) if changes else "- None")


if __name__ == "__main__":
    main()
