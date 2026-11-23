import pytest
from src.skills import load_skill, list_skills


def test_known_project_skills():
    assert "observe-anomalies" in list_skills()
    assert "investigate-ui" in list_skills()
    assert "Investigate" in load_skill("investigate-ui")


def test_skill_loader_cannot_escape_directory():
    with pytest.raises(ValueError):
        load_skill("../../README.md")
    with pytest.raises(FileNotFoundError):
        load_skill("nonexistent-skill")
