"""Scope-dependent content coverage gate; no per-answer network lookups."""
from auto_publish_from_source import normalize

BROAD_MIN = 5000
VERY_BROAD_MIN = 10000
TECHNICAL_MIN = 21

def coverage_error(question):
    """Return an actionable reason, or None if the canonical count qualifies."""
    answers = question.get("answers")
    if not isinstance(answers, list):
        return "missing answers"
    labels = {normalize(a["text"]) for a in answers
              if isinstance(a, dict) and isinstance(a.get("text"), str)
              and normalize(a["text"])}
    count = len(labels)
    if count < TECHNICAL_MIN:
        return f"only {count} distinct canonical answers; technical minimum {TECHNICAL_MIN}"
    classification = question.get("coverageClass", "broad")
    if classification in ("broad", "very-broad"):
        minimum = VERY_BROAD_MIN if classification == "very-broad" else BROAD_MIN
        return None if count >= minimum else f"{classification}: {count} answers; requires {minimum}"
    if classification != "limited":
        return f"unknown coverageClass: {classification}"
    evidence = question.get("coverageEvidence")
    if not isinstance(evidence, dict):
        return "limited scope requires whole-domain evidence"
    total = evidence.get("expectedCount")
    source = evidence.get("source")
    reason = evidence.get("reason")
    fixed = evidence.get("fixedList")
    if (type(total) is not int or total < TECHNICAL_MIN or total >= BROAD_MIN
        or not isinstance(source, str) or not source.startswith("https://")
        or not isinstance(reason, str) or not reason.strip()
        or type(fixed) is not bool):
        return "invalid limited-domain evidence (must document a genuinely small domain)"
    minimum = total if fixed else (4 * total + 4) // 5
    if count > total and fixed:
        return f"fixed list count {count} exceeds documented total {total}"
    return None if count >= minimum else f"limited domain: {count} answers; requires {minimum} of {total}"
