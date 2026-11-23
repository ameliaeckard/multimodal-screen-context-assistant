"""Read only project-owned procedural skill Markdown. Never load untrusted screenshot text."""
from __future__ import annotations
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills"


def load_skill(name: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,50}", name):
        raise ValueError("Invalid skill name.")
    file = ROOT / name / "SKILL.md"
    if not file.is_file():
        raise FileNotFoundError(name)
    return file.read_text(encoding="utf-8")[:4000]


def list_skills() -> list[str]:
    return sorted(p.parent.name for p in ROOT.glob("*/SKILL.md")
                  if re.fullmatch(r"[a-z][a-z0-9-]{0,50}", p.parent.name))
