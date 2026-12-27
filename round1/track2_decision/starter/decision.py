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
    raise NotImplementedError("decide")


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
    if action["action"]=="MOVE_TO_ADJACENT_LOCATION":
        for event in current_run_memory:
            past = event.get("action",{})
            failed=event.get("outcome")=="failed"
            same_room=event.get("location_id")==observation.get("location_id")
            same_direction=past.get("direction")==action.get("direction")
            if failed and same_room and same_direction:
               problems.append("this move already failed here")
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
