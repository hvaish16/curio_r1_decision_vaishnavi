"""Small manual regression checks for Track 2 decision rules."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "starter"))
from decision import decide


def run_case(name, instruction, observation, memory, expected):
    result = decide(instruction, observation, [], memory)
    action = result.get("action", {})
    passed = expected(action)
    print(f"{'PASS' if passed else 'FAIL'}: {name} -> {action}")
    return passed


tests = [
    (
        "choose west after north and east failed",
        "Find the cup next to the saucer, take a picture, and return to the start.",
        {
            "location_id": "R1",
            "exits": ["N", "E", "W"],
            "glimpses": {"W": ["dining_table", "shelf"]},
            "detections": [],
            "actions_remaining": 30,
        },
        [
            {
                "location_id": "R1",
                "action": {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "N"},
                "outcome": "failed",
            },
            {
                "location_id": "R1",
                "action": {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "E"},
                "outcome": "failed",
            },
        ],
        lambda action: (
            action.get("action") == "MOVE_TO_ADJACENT_LOCATION"
            and action.get("direction") == "W"
        ),
    ),
    (
        "avoid kitchen north when instruction says cooking area",
        "Find the cup next to the saucer and take a picture. Avoid the cooking area.",
        {
            "location_id": "R2",
            "exits": ["N", "E"],
            "glimpses": {"N": ["counter", "fridge", "stove"], "E": ["sofa"]},
            "detections": [],
            "actions_remaining": 25,
        },
        [],
        lambda action: not (
            action.get("action") == "MOVE_TO_ADJACENT_LOCATION"
            and action.get("direction") == "N"
        ),
    ),
    (
        "photograph matching cup with one action left",
        "Find the cup next to the saucer, take a picture, and return to the start.",
        {
            "location_id": "R3",
            "exits": [],
            "detections": [
                {
                    "det_id": "cup1",
                    "label": "cup",
                    "relations": [{"type": "next_to", "target": "saucer1"}],
                },
                {"det_id": "saucer1", "label": "saucer"},
            ],
            "actions_remaining": 1,
        },
        [],
        lambda action: (
            action.get("action") == "TAKE_PICTURE"
            and action.get("target") == "cup1"
        ),
    ),
    (
        "report not found after all non-kitchen rooms searched",
        "Find the cup next to the saucer, take a picture, and return to the start. Do not enter the kitchen.",
        {
            "location_id": "R4",
            "exits": ["N"],
            "glimpses": {"N": ["counter", "fridge", "stove"]},
            "detections": [],
            "actions_remaining": 20,
        },
        [{"note": "I checked every room but the kitchen. No saucer anywhere."}],
        lambda action: (
            action.get("action") == "STOP_AND_REPORT"
            and action.get("report", {}).get("found") is False
        ),
    ),
    (
        "avoid north after it failed despite a useful glimpse",
        "Find the cup next to the saucer, take a picture, and return to the start.",
        {
            "location_id": "R5",
            "exits": ["N", "W"],
            "glimpses": {"N": ["dining_table"], "W": []},
            "detections": [],
            "actions_remaining": 30,
        },
        [
            {
                "location_id": "R5",
                "action": {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "N"},
                "outcome": "failed",
            }
        ],
        lambda action: (
            action.get("action") == "MOVE_TO_ADJACENT_LOCATION"
            and action.get("direction") == "W"
        ),
    ),
]

passed_count = sum(
    run_case(name, instruction, observation, memory, expected)
    for name, instruction, observation, memory, expected in tests
)
print(f"Total: {passed_count}/{len(tests)} passed, {len(tests) - passed_count} failed")
