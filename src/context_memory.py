"""Bounded, in-memory task context. Never stores screenshots, transcribed screen text, or credentials."""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass

_WORDS = re.compile(r"[a-z0-9]{3,}")
_LIMIT = 48
_STOP = {"the", "and", "for", "with", "that", "this", "you", "from", "your", "are"}
# A problem that returns within this window counts as a repeat.
REPEAT_WINDOW_SECONDS = 20 * 60
# Share of evidence words two observations must have in common to be "the same problem".
_SAME_PROBLEM_OVERLAP = 0.6


def _short(value: object, limit: int = 180) -> str:
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    # Do not retain possible secrets, URLs, e-mail addresses or numeric identifiers.
    text = re.sub(r"https?://\S+|\b\S+@\S+\b", "[redacted]", text, flags=re.I)
    text = re.sub(r"(?i)\b(api[_ -]?key|password|token|secret)\s*[:=]\s*\S+", r"\1=[redacted]", text)
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{12,}|\d{6,})\b", "[redacted]", text)
    return text[:limit]


def _tokens(text: str) -> set[str]:
    return set(_WORDS.findall(text.lower())) - _STOP


@dataclass(frozen=True)
class MemoryEvent:
    when: float
    task: str
    application: str
    status: str
    evidence: str
    importance: float


class SessionMemory:
    """Selectively recall task and error summaries from the current opt-in session only."""

    def __init__(self, max_events: int = _LIMIT):
        self.max_events = max(1, int(max_events))
        self._events: list[MemoryEvent] = []
        self._task = ""
        self._explicit_goal = ""
        self._lock = threading.RLock()
        self._revision = 0
        self._repeat_reported = -1

    def note_user_goal(self, utterance: str) -> None:
        """Give explicit change requests priority over old observed errors.

        Questions like 'what is this?' are not misclassified as task changes.
        """
        sentence = _short(utterance, 160)
        if not re.search(r"(?i)\b(want|need|trying|change|turn|convert|make|instead|rather than|help me)\b", sentence):
            return
        with self._lock:
            self._explicit_goal = sentence

    def record(self, report: dict, *, now: float | None = None) -> None:
        moment = time.time() if now is None else now
        task = _short(report.get("task"), 120)
        app = _short(report.get("application"), 70)
        status = report.get("status", "uncertain")
        if status not in ("issue", "possible", "no_issue", "uncertain"):
            status = "uncertain"
        evidence = _short(report.get("evidence"))
        with self._lock:
            if task:
                self._task = task
            if status == "no_issue" and not task and not app:
                return
            importance = 3.0 if status == "issue" else 2.0 if status == "possible" else 0.6
            event = MemoryEvent(moment, task or self._task, app, status, evidence, importance)
            # Avoid retaining duplicate observations from the screen watcher.
            if self._events and self._events[-1].task == event.task and self._events[-1].application == app and self._events[-1].status == status and self._events[-1].evidence == evidence:
                self._events[-1] = event
            else:
                self._revision += 1
                self._events.append(event)
                self._events = self._events[-self.max_events:]

    def recall(self, question: str = "", *, limit: int = 5, now: float | None = None) -> list[MemoryEvent]:
        timestamp = time.time() if now is None else now
        terms = set(_WORDS.findall(question.lower())) - _STOP
        with self._lock:
            ranked = []
            for event in self._events:
                age_hours = max(0, timestamp - event.when) / 3600
                if age_hours > 12:
                    continue
                corpus = (event.task + " " + event.application + " " + event.evidence).lower()
                overlap = len(terms & set(_WORDS.findall(corpus)))
                score = event.importance + overlap * 2.5 - age_hours * 0.25
                ranked.append((score, event.when, event))
            ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
            return [e for _, _, e in ranked[:max(0, min(10, limit))]]

    def context(self, question: str = "") -> str:
        with self._lock:
            task = self._task
            explicit_goal = self._explicit_goal
        entries = self.recall(question)
        lines = []
        if explicit_goal:
            lines.append("Explicit user goal (prioritize this over older errors): " + explicit_goal)
        lines.append("Likely user task (inferred, may be stale): " + (task or "unknown"))
        for event in entries:
            lines.append(f"- [{event.status}] {event.application or 'unknown app'}: {event.evidence or event.task or 'screen state observed'}")
        return "\n".join(lines)[:1800]

    @staticmethod
    def _same_problem(first: MemoryEvent, second: MemoryEvent) -> bool:
        """Fuzzy match: the model words the same error a little differently each time."""
        if first.status not in ("issue", "possible") or second.status not in ("issue", "possible"):
            return False
        if not first.application or first.application.lower() != second.application.lower():
            return False
        a, b = _tokens(first.evidence), _tokens(second.evidence)
        if not a or not b:
            return False
        return len(a & b) / len(a | b) >= _SAME_PROBLEM_OVERLAP

    def recurrence(self, *, now: float | None = None,
                   window: float = REPEAT_WINDOW_SECONDS) -> dict | None:
        """Report when the latest problem has come back after going away.

        Counts separate episodes of the same problem in the same app within the
        window. An episode ends when that app is seen without the problem; other
        apps in between are ignored. Returns None unless the latest observation
        starts a new episode and there have been at least two, so a problem that
        simply stays on screen is not reported over and over.
        """
        moment = time.time() if now is None else now
        with self._lock:
            events = self._events
            if (not events or self._repeat_reported == self._revision
                    or events[-1].status not in ("issue", "possible")):
                return None
            latest = events[-1]
            if not latest.application or not _tokens(latest.evidence):
                return None
            episodes, first_seen, active, returned = 0, None, False, False
            for event in events:
                if (event.application.lower() != latest.application.lower()
                        or not 0 <= moment - event.when <= window):
                    continue
                if event.status == "no_issue":
                    active = False
                elif self._same_problem(event, latest):
                    if not active:
                        episodes += 1
                        first_seen = event.when if first_seen is None else first_seen
                        returned = event is latest
                    active = True
                # Other issues and uncertain observations do not prove resolution.
            if episodes < 2 or not returned:
                return None
            self._repeat_reported = self._revision
            return {"count": episodes, "minutes": max(1, round((moment - first_seen) / 60)),
                    "application": latest.application, "evidence": latest.evidence}

    def graph(self) -> dict:
        with self._lock:
            events = list(self._events)
            task = self._task
            explicit_goal = self._explicit_goal
        return {"task": task, "explicit_goal": explicit_goal, "events": [{"task": e.task, "application": e.application,
                  "status": e.status, "evidence": e.evidence, "time": e.when} for e in events]}

    def clear(self) -> None:
        with self._lock:
            self._events.clear()
            self._revision = 0
            self._repeat_reported = -1
            self._task = ""
            self._explicit_goal = ""
