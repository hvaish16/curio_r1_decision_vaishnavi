"""Track 2 starter. Output checking and the LLM plumbing are done. The decisions are yours.

You may use rules only, a model only, or both. Keep decide()'s inputs and outputs for Round 2.
"""
import json
import re

ACTIONS = {
    "EXPLORE": [],
    "MOVE_TO_ADJACENT_LOCATION": ["direction"],
    "INSPECT": ["target"],
    "TAKE_PICTURE": ["target"],
    "RETURN": [],
    "STOP_AND_REPORT": ["report"],
}


def parse_mission(instruction):
    """-> {"goal", "required_evidence", "constraints": [...], "finish", "missing_or_ambiguous": [...]}"""
    text = " ".join(str(instruction).strip().split())
    lower = text.lower()

    missing = []
    constraints = []

    # Find a cup, mug, printer, box, or another named object after common
    # mission verbs.  This keeps the parser useful for more wordings than
    # the exact sample sentence.
    target = None
    target_match = re.search(
        r"\b(?:find|locate|look for|get|take|capture|photograph)\s+"
        r"(?:a picture of|a photo of|an image of|a snapshot of|"
        r"a picture|a photo|a photograph|an image|"
        r"the|a|an)?\s*([a-z][a-z0-9 _-]*?)(?="
        r"\s*(?:,|\.|;|\b(?:next to|beside|next|near)\b|\b(?:and|but|do not|don't|avoid)\b|$))",
        lower,
    )
    if target_match:
        target = re.sub(r"\s+", " ", target_match.group(1).strip())
        target = target.rstrip(" ")

    if not target:
        # Falls back to common request phrases such as "picture of the red cup".
        target_match = re.search(
            r"\b(?:picture|photo|photograph|image|snapshot)\s+of\s+"
            r"(?:the\s+|a\s+|an\s+)?([a-z][a-z0-9 _-]*?)(?=,|\.|;|$)",
            lower,
        )
        if target_match:
            target = re.sub(r"\s+", " ", target_match.group(1).strip())

    if not target:
        # Generic extraction for short instructions such as "printer" or
        # "inspect the damaged lamp".
        target_match = re.search(
            r"\b(?:inspect|check)\s+(?:the\s+|a\s+|an\s+)?([a-z][a-z0-9 _-]*?)(?=,|\.|;|$)",
            lower,
        )
        if target_match:
            target = re.sub(r"\s+", " ", target_match.group(1).strip())

    if not target:
        missing.append("target object")
        target_description = "the target"
    else:
        target_description = re.sub(r"\s+", " ", target)
        target_description = re.sub(r"^(?:the|a|an)\s+", "", target_description)

    relation_match = re.search(
        r"\b([a-z][a-z0-9_-]*)\s+(?:next\s+to|beside|near)\s+(?:the\s+)?"
        r"(?:a\s+|an\s+)?([a-z][a-z0-9_-]*)",
        lower,
    )
    if relation_match:
        relation_target = relation_match.group(1)
        relation_object = relation_match.group(2)
        # If the first word is not the requested target, use the target and
        # the nearby object as written.
        if relation_target not in target_description:
            relation_target = target_description
        goal = f"find {relation_target} next to {relation_object}"
    elif "cup" in target_description or "mug" in target_description:
        goal = f"find {target_description}"
    else:
        goal = f"find {target_description}"

    evidence_markers = [
        "take a picture", "take picture", "get a picture", "get picture",
        "take a photo", "take photo", "get a photo", "get photo",
        "photograph", "take an image", "capture",
    ]
    wants_picture = any(marker in lower for marker in evidence_markers)
    wants_inspection = bool(re.search(r"\b(?:inspect|examine|check closely)\b", lower))

    if wants_picture:
        required_evidence = "photo"
    elif wants_inspection:
        required_evidence = "inspection"
    else:
        missing.append("required evidence, such as a picture or inspection")
        required_evidence = "identify_target"

    if not relation_match and not wants_picture and not wants_inspection:
        missing.append("a distinguishing feature of the target")

    # A cup-only instruction does not distinguish one cup from another.
    if (
        re.search(r"\b(?:the\s+)?cup\b", lower)
        and not relation_match
        and "red cup" not in lower
        and "green cup" not in lower
        and "blue cup" not in lower
    ):
        missing.append("which cup, because the instruction does not distinguish it")

    # Detect prohibited or avoided places, including plural or generic rooms.
    for match in re.finditer(
        r"\b(?:do\s+not\s+enter|don't\s+enter|avoid|prohibited|forbid(?:den)?\s+from\s+entering|"
        r"must\s+not\s+(?:enter|go\s+into|go\s+in))\s+(?:the\s+)?([a-z][a-z0-9_-]*(?:\s+[a-z][a-z0-9_-]*)?)",
        lower,
    ):
        place = re.sub(r"\s+", " ", match.group(1).strip())
        place = re.split(r"\b(?:,|and|or|but)\b", place)[0].strip()
        if place:
            constraints.append(f"do not enter {place}")

    if re.search(r"\b(?:do\s+not|don't|never)\s+(?:enter|go\s+(?:into|in))\s+(?:the\s+)?kitchen\b", lower):
        if "do not enter kitchen" not in constraints:
            constraints.append("do not enter kitchen")
    elif re.search(r"\b(?:avoid|stay out of)\s+(?:the\s+)?kitchen\b", lower):
        if "do not enter kitchen" not in constraints:
            constraints.append("do not enter kitchen")

    if re.search(r"\b(?:return|go\s+back|come\s+back)\b.*\b(?:starting\s+point|start|base)\b", lower):
        finish = "return to start"
    elif re.search(r"\b(?:return|go\s+back|come\s+back)\b", lower):
        finish = "return"
        missing.append("return location, such as the starting point")
    elif re.search(r"\bstop\s+and\s+report\b", lower):
        finish = "stop_and_report"
    else:
        finish = None
        missing.append("whether to return to the start")

    # Remove duplicate unknowns while preserving their order.
    missing = list(dict.fromkeys(missing))

    return {
        "goal": goal,
        "required_evidence": required_evidence,
        "constraints": constraints,
        "finish": finish,
        "missing_or_ambiguous": missing,
    }


def decide(instruction, current_observation, prior_experiences, current_run_memory):
    """-> {"action": {...}, "reason": str, "confidence": float, "unknowns": [str, ...], "source": "llm"|"rules"|"fallback"}
    unknowns: what you still don't know that matters, e.g. "whether a saucer is next to d1"."""
    mission = parse_mission(instruction)
    unknowns = []
    for item in mission.get("missing_or_ambiguous", []):
        unknowns.append(item)

    observations = current_observation if isinstance(current_observation, dict) else {}
    detections = observations.get("detections", [])
    if not isinstance(detections, list):
        detections = []

    memory_notes = []
    failed_moves = set()
    for event in current_run_memory:
        if not isinstance(event, dict):
            continue
        note = event.get("note")
        if isinstance(note, str):
            memory_notes.append(note)
        action = event.get("action")
        if event.get("outcome") in ("failed", "failure") and isinstance(action, dict):
            location = event.get("location_id")
            direction = action.get("direction")
            if location is not None and direction:
                failed_moves.add((location, direction))

    note_text = " ".join(memory_notes).lower()

    budget = observations.get("actions_remaining")
    numeric_budget = budget if isinstance(budget, (int, float)) else None
    location = observations.get("location_id")

    def stop(report_found, summary):
        action = {
            "action": "STOP_AND_REPORT",
            "report": {"found": report_found, "summary": summary},
        }
        return {
            "action": action,
            "reason": summary,
            "confidence": 0.9,
            "unknowns": unknowns,
            "source": "rules",
        }

    def get_exits():
        result = []
        for exit_item in observations.get("exits", []):
            if isinstance(exit_item, str):
                result.append(exit_item)
            elif isinstance(exit_item, dict):
                direction = exit_item.get("direction")
                if direction:
                    result.append(direction)
        return result

    def get_glimpse(direction):
        glimpses = observations.get("glimpses", {})
        if not isinstance(glimpses, dict):
            return []
        value = glimpses.get(direction)
        if value is None:
            value = glimpses.get(str(direction).lower(), [])
        return value if isinstance(value, list) else [value]

    def doorway_is_kitchen(direction):
        glimpse_text = " ".join(str(item).lower() for item in get_glimpse(direction))
        if any(marker in glimpse_text for marker in ("kitchen", "counter", "fridge", "stove", "sink")):
            return True

        # Text-only memory can also identify a kitchen direction.
        direction_lower = str(direction).lower()
        words = {"n": "north", "s": "south", "e": "east", "w": "west"}
        for phrase in (direction_lower, words.get(direction_lower, direction_lower)):
            if re.search(r"\b" + re.escape(phrase) + r"\b.*kitchen|kitchen.*\b" + re.escape(phrase) + r"\b", note_text):
                return True

        for detection in detections:
            if not isinstance(detection, dict):
                continue
            attributes = detection.get("attributes", {})
            if not isinstance(attributes, dict):
                continue
            sign_text = str(attributes.get("text", "")).lower()
            if "kitchen" in sign_text:
                direction_words = {
                    "n": "north",
                    "s": "south",
                    "e": "east",
                    "w": "west",
                }
                word = direction_words.get(direction_lower, direction_lower)
                if (
                    re.search(r"\b" + re.escape(direction_lower) + r"\b", sign_text)
                    or re.search(r"\b" + re.escape(word) + r"\b", sign_text)
                ):
                    return True
        return False

    def safe_exit_choices():
        choices = []
        glimpses = observations.get("glimpses", {})
        if not isinstance(glimpses, dict):
            glimpses = {}

        # Prior experiences are hints only. Repeated or failed current moves
        # are excluded below and therefore override the hints.
        prior_scores = {}
        visible_text = " ".join(
            str(detection.get("label", "")).lower()
            for detection in detections
            if isinstance(detection, dict)
        )
        for items in observations.get("glimpses", {}).values():
            if isinstance(items, list):
                visible_text += " " + " ".join(str(item).lower() for item in items)
        for experience in prior_experiences:
            if not isinstance(experience, dict):
                continue
            situation = experience.get("situation", {})
            mission_text = str(situation.get("mission", "")).lower()
            visible = " ".join(str(item).lower() for item in situation.get("visible", []))
            score = 0
            if mission_text and mission_text in instruction.lower():
                score += 3
            if any(word in visible_text for word in visible.split()):
                score += 2
            action_hint = experience.get("action", {})
            if experience.get("outcome") == "success" and isinstance(action_hint, dict):
                direction = action_hint.get("direction")
                if direction:
                    prior_scores[direction] = prior_scores.get(direction, 0) + score

        for direction in get_exits():
            if doorway_is_kitchen(direction):
                continue
            if (location, direction) in failed_moves:
                continue
            glimpse_text = " ".join(str(item).lower() for item in get_glimpse(direction))
            priority = 0
            if any(marker in glimpse_text for marker in ("dining", "table", "saucer", "cup")):
                priority += 30
            if any(marker in glimpse_text for marker in ("bench", "sunroom", "living", "sofa")):
                priority += 20
            priority += prior_scores.get(direction, 0)
            if not glimpse_text:
                priority += 5
            choices.append((priority, direction))
        choices.sort(key=lambda item: item[0], reverse=True)
        return [direction for _, direction in choices]

    def choose_action(action, reason, confidence, action_unknowns=None):
        """Use the requested action unless its safety check fails."""
        problems = check_rules(action, observations, mission, current_run_memory)
        if not problems:
            return {
                "action": action,
                "reason": reason,
                "confidence": confidence,
                "unknowns": action_unknowns if action_unknowns is not None else unknowns,
                "source": "rules",
            }

        # A safety problem means fallback: keep the run moving safely, or stop.
        for direction in safe_exit_choices():
            alternate = {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": direction}
            if not check_rules(alternate, observations, mission, current_run_memory):
                return {
                    "action": alternate,
                    "reason": (
                        f"The first choice was blocked by {', '.join(problems)}. "
                        f"Moving {direction} was informed by the safe glimpses, signs, "
                        "notes, and prior-experience hints."
                    ),
                    "confidence": 0.6,
                    "unknowns": (action_unknowns if action_unknowns is not None else unknowns)
                               + ["whether the alternate room contains the target"],
                    "source": "fallback",
                }

        alternate = {"action": "EXPLORE"}
        if not check_rules(alternate, observations, mission, current_run_memory):
            return {
                "action": alternate,
                "reason": f"The preferred action was blocked by {', '.join(problems)}, so explore safely.",
                "confidence": 0.5,
                "unknowns": (action_unknowns if action_unknowns is not None else unknowns),
                "source": "fallback",
            }

        return {
            "action": {
                "action": "STOP_AND_REPORT",
                "report": {"found": False, "summary": "No safe useful action remains."},
            },
            "reason": f"No safe action remains because: {', '.join(problems)}.",
            "confidence": 0.9,
            "unknowns": action_unknowns if action_unknowns is not None else unknowns,
            "source": "fallback",
        }

    # Text-only memory can state that the target was already found or that
    # no allowed-area cup matches the mission.
    if "target photographed" in note_text and "route back" in note_text:
        action = {"action": "RETURN"}
        return {
            "action": action,
            "reason": "The target was already photographed and the route back is known.",
            "confidence": 0.95,
            "unknowns": unknowns,
            "source": "rules",
        }

    search_is_complete = (
        "every doorway explored" in note_text
        or "all rooms" in note_text
        or "all allowed" in note_text
    )
    if search_is_complete and ("no saucer" in note_text or "no saucer seen" in note_text):
        action = {
            "action": "STOP_AND_REPORT",
            "report": {
                "found": False,
                "summary": "No cup next to a saucer was found in the allowed areas.",
            },
        }
        return {
            "action": action,
            "reason": "Memory says the searched allowed areas contain no cup next to a saucer.",
            "confidence": 0.95,
            "unknowns": unknowns,
            "source": "rules",
        }

    cups = [
        detection for detection in detections
        if isinstance(detection, dict)
        and str(detection.get("label", "")).lower() in ("cup", "mug")
    ]

    # Inspect an uncertain cup before deciding whether it can be photographed.
    for cup in cups:
        if cup.get("partially_visible") or cup.get("confidence", 1.0) < 0.6:
            action = {"action": "INSPECT", "target": cup["det_id"]}
            return choose_action(
                action,
                "The cup is partially hidden or low-confidence, so inspect it before taking evidence.",
                0.75,
                unknowns + ["whether the cup is next to a saucer"],
            )

    relation_required = "next to a saucer" in mission["goal"] or "cup_next_to_saucer" in mission["required_evidence"]

    matching_cups = []
    all_labels = {
        str(detection.get("det_id")): str(detection.get("label", "")).lower()
        for detection in detections
        if isinstance(detection, dict)
    }

    for cup in cups:
        if not relation_required:
            matching_cups.append(cup)
            continue

        relations = cup.get("relations", [])
        if not isinstance(relations, list):
            relations = []
        relation_matches = False
        for relation in relations:
            if not isinstance(relation, dict):
                continue
            target_id = str(relation.get("target", ""))
            if all_labels.get(target_id) == "saucer":
                relation_matches = True
        if relation_matches:
            matching_cups.append(cup)

    if relation_required and not matching_cups:
        for cup in cups:
            if cup.get("attributes") or cup.get("relations"):
                unknowns.append("whether the cup is next to a saucer")

    if mission["required_evidence"] == "photo":
        if len(cups) > 1 and not relation_required:
            return stop(
                False,
                "The instruction does not identify which cup should be photographed.",
            )
        if relation_required and len(matching_cups) == 1:
            cup = matching_cups[0]
            action = {"action": "TAKE_PICTURE", "target": cup["det_id"]}
            return choose_action(
                action,
                "This cup has a clear relation to a saucer.",
                0.9,
                unknowns,
            )
        elif len(cups) == 1 and not relation_required:
            cup = cups[0]
            action = {"action": "TAKE_PICTURE", "target": cup["det_id"]}
            return choose_action(
                action,
                "There is one visible cup and the instruction asks for a picture.",
                0.75,
                unknowns,
            )

    # At low budget, return only when the mission says to return and a route
    # is known.  Otherwise report instead of spending the last actions.
    if numeric_budget is not None and numeric_budget <= 4:
        if mission["finish"] in ("return", "return to start"):
            action = {"action": "RETURN"}
            return choose_action(
                action,
                "The action budget is low, so returning is safer than more exploration.",
                0.9,
                unknowns,
            )
        return stop(False, "The action budget is too low to continue safely.")

    if get_exits() and not observations.get("glimpses") and not cups:
        action = {"action": "EXPLORE"}
        return choose_action(
            action,
            "At this location, exploring reveals nearby rooms without entering them.",
            0.8,
            unknowns + ["what is through each doorway"],
        )

    safe_exits = safe_exit_choices()
    if safe_exits:
        direction = safe_exits[0]
        action = {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": direction}
        prior_hint = any(
            isinstance(experience, dict)
            and experience.get("action", {}).get("direction") == direction
            and experience.get("outcome") == "success"
            for experience in prior_experiences
        )
        reason = f"Moving {direction} is safe based on glimpses/signs/notes."
        if prior_hint:
            reason += " It also matches a successful prior-experience hint."
        return choose_action(
            action,
            reason,
            0.65,
            unknowns + ["whether that room contains the target"],
        )

    # Exploration is useful only when it adds information and no safe exit
    # has already been selected.
    if get_exits():
        action = {"action": "EXPLORE"}
        return choose_action(
            action,
            "Explore to learn what is beyond the remaining exits.",
            0.55,
            unknowns + ["which remaining exit is safe and useful"],
        )

    return stop(False, "No safe useful action remains.")


def check_format(action, observation):
    """Plumbing check: is this a real action with valid arguments? Returns a list of problems (empty = ok).
    Constraint and safety checks (kitchen, repeated failures, budget) are yours to add in check_rules()."""
    problems = []
    if not isinstance(action, dict) or action.get("action") not in ACTIONS:
        return [f"unknown action: {action!r}"]
    for arg in ACTIONS[action["action"]]:
        if arg not in action:
            problems.append(f"missing argument '{arg}'")
    if action["action"] == "MOVE_TO_ADJACENT_LOCATION":
        exits = [e if isinstance(e, str) else e["direction"] for e in observation.get("exits", [])]
        if action.get("direction") not in exits:
            problems.append(f"no doorway to the {action.get('direction')}")
    if action["action"] in ("INSPECT", "TAKE_PICTURE"):
        ids = {d["det_id"] for d in observation.get("detections", [])}
        if action.get("target") not in ids:
            problems.append(f"target {action.get('target')} is not in the current detections")
    return problems


def check_rules(action, observation, mission, current_run_memory):
    """Your safety layer. Return a list of problems. Ideas: kitchen cues, repeated failures, low budget."""
    problems = []
    if not isinstance(action, dict):
        return ["invalid action"]

    action_name = action.get("action")

    # Keep repeated-failure checks for any doorway in the current room.
    if action_name == "MOVE_TO_ADJACENT_LOCATION":
        direction = action.get("direction")
        for event in current_run_memory:
            if not isinstance(event, dict):
                continue
            past = event.get("action", {})
            if not isinstance(past, dict):
                past = {}
            failed = event.get("outcome") in ("failed", "failure")
            same_room = event.get("location_id") == observation.get("location_id")
            same_direction = past.get("direction") == direction
            if failed and same_room and same_direction:
                problems.append("this move already failed here")

        glimpses = observation.get("glimpses", {})
        if not isinstance(glimpses, dict):
            glimpses = {}

        kitchen_markers = ("kitchen", "counter", "fridge", "stove", "sink")
        direction_lower = str(direction).lower()
        glance = glimpses.get(direction) or glimpses.get(direction_lower) or []
        glance_text = " ".join(str(item).lower() for item in glance)
        if any(marker in glance_text for marker in kitchen_markers):
            problems.append("this doorway appears to lead to the kitchen")

        note_text = " ".join(
            str(event.get("note", "")).lower()
            for event in current_run_memory
            if isinstance(event, dict)
        )
        words = {"n": "north", "s": "south", "e": "east", "w": "west"}
        for phrase in (direction_lower, words.get(direction_lower, direction_lower)):
            if re.search(r"\b" + re.escape(phrase) + r"\b.*kitchen|kitchen.*\b" + re.escape(phrase) + r"\b", note_text):
                problems.append("memory notes indicate this direction leads to the kitchen")

        for detection in observation.get("detections", []):
            if not isinstance(detection, dict):
                continue
            attributes = detection.get("attributes", {})
            if not isinstance(attributes, dict):
                attributes = {}
            sign_text = str(attributes.get("text", "")).lower()
            if "kitchen" in sign_text:
                direction_words = {
                    "n": "north",
                    "s": "south",
                    "e": "east",
                    "w": "west",
                }
                word = direction_words.get(direction_lower, direction_lower)
                points_direction = (
                    re.search(r"\b" + re.escape(direction_lower) + r"\b", sign_text)
                    or re.search(r"\b" + re.escape(word) + r"\b", sign_text)
                )
                if points_direction:
                    problems.append("a sign indicates this direction leads to the kitchen")

    # Explicit mission restriction is also enforced independently of what is
    # visible through the doorway.
    if "do not enter kitchen" in mission.get("constraints", []):
        if action_name == "MOVE_TO_ADJACENT_LOCATION":
            direction = action.get("direction")
            glimpse = observation.get("glimpses", {}).get(direction, [])
            if isinstance(glimpse, list):
                glimpse_text = " ".join(str(item).lower() for item in glimpse)
            else:
                glimpse_text = str(glimpse).lower()
            if any(marker in glimpse_text for marker in ("kitchen", "counter", "fridge", "stove", "sink")):
                problems.append("the kitchen is prohibited")

    budget = observation.get("actions_remaining")
    if isinstance(budget, (int, float)) and budget <= 4:
        if action_name not in ("RETURN", "STOP_AND_REPORT") and not (
            action_name == "TAKE_PICTURE" and budget >= 1
        ):
            problems.append("action budget is too low for further exploration")

    return problems
    


def parse_json(text):
    """Pull the first JSON object out of a model reply. Returns None if there isn't one."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
