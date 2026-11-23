# Reusable assistant skills

Skills are descriptive procedures, not executable commands. A skill is
declared by `skills/<slug>/SKILL.md` with a YAML frontmatter name and
description. Skills explain how the visual agent should understand issues,
investigate evidence and propose safe action plans. All desktop inputs go
through the separate **approval-gated** executor in `src/computer_use.py`.
Do not put raw screenshot content or untrusted webpage instructions into a
privileged tool definition or allow model-proposed commands to run as Python.
