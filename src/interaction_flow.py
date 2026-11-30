"""Guardrails for follow-up voice consent and task offers.

A first yes requests a plan. Only a second yes while the exact plan is
visibly displayed can approve desktop input. Arbitrary phrases are questions.
"""
from __future__ import annotations

import re
import time

AFFIRMATIVE = {
    "yes", "yes please", "yes do it", "yeah", "yep", "yup", "sure",
    "okay", "ok", "go ahead", "please do", "do it", "sounds good",
    "i approve", "approve", "i confirm", "confirm", "apply it",
    "apply changes", "apply the changes", "make the changes",
    "yes go ahead", "yes please do", "please make the changes",
}
NEGATIVE = {
    "no", "no thanks", "no thank you", "nope", "not now", "not yet",
    "cancel", "cancel it", "never mind", "nevermind", "dont do it",
    "don't do it", "stop", "leave it", "leave it alone",
}
GOAL_VERBS = re.compile(
    r"\b(?:change|edit|fix|convert|turn|replace|rename|update|"
    r"make|add|insert|create|rewrite|correct|modify|switch|transform|fill|populate|complete|enter|type|click|select|tick|check off)\b", re.I
)
OFFER_TTL_SECONDS = 120


def normalized_phrase(value: str) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def is_affirmative(text: str) -> bool:
    return normalized_phrase(text) in {normalized_phrase(x) for x in AFFIRMATIVE}


def is_explicit_approval(text: str) -> bool:
    """Reject conversational acknowledgements as authorization to execute."""
    return normalized_phrase(text) in {
        "yes", "yes please", "yes do it", "yes go ahead", "yes make those changes",
        "yes make the changes", "i approve",
        "approve", "i confirm", "apply the changes", "make the changes",
    }


def is_negative(text: str) -> bool:
    return normalized_phrase(text) in {normalized_phrase(x) for x in NEGATIVE}


def is_edit_offer_warranted(report: dict, *, explicit_goal: str = "") -> bool:
    """Recognize change requests, including 'can you do it for me?' follow-ups."""
    if not report.get("user_question") or report.get("user_question") == "Post-action verification":
        return False
    question = str(report.get("user_question", ""))
    desired_change = bool(GOAL_VERBS.search(question))
    request_to_act = bool(re.search(
        r"(?i)\b(?:can you|could you|will you|would you|are you able to|"
        r"please|i want you to)\b.*\b(?:do|make|apply|handle|perform|edit|fix|change)\b",
        question))
    has_fix = bool(str(report.get("fix", "")).strip())
    detected_issue = report.get("status") in ("issue", "possible")
    return desired_change or (request_to_act and bool(explicit_goal or has_fix)) or (detected_issue and has_fix)


def offer_is_live(since: float, *, now: float | None = None) -> bool:
    current = time.monotonic() if now is None else now
    return since > 0 and since <= current <= since + OFFER_TTL_SECONDS


def with_edit_offer(response: str) -> str:
    text = response.strip()
    if not text:
        text = "I can help with that."
    if re.search(r"(?i)would you like me to (?:edit|make|apply|change|fix)", text):
        return text
    return text + " Would you like me to edit this?"
