"""Optional local MCP stdio server with GUI approval for every action batch.

No application integrations. There are no unguarded click/type MCP tools. The
server cannot access the main desktop window's private session memory.
"""
from __future__ import annotations

import json
import secrets
import threading
import time

from src.computer_use import validate_plan, describe_step, execute

_PLANS = {}
_LOCK = threading.RLock()
_EXPIRY_SECONDS = 180


def stage_plan(plan_json: str, width: int, height: int) -> dict:
    """Validate once and issue a short-lived, one-use approval reference."""
    plan = validate_plan(json.loads(plan_json), width, height)
    if not plan["steps"]:
        return {"summary":plan["summary"],"steps":[],"approval_id":None}
    token = secrets.token_urlsafe(20)
    with _LOCK:
        _PLANS[token] = (plan,time.monotonic()+_EXPIRY_SECONDS)
    return {"approval_id":token,"summary":plan["summary"],
            "steps":[describe_step(step) for step in plan["steps"]],
            "note":"No changes yet; local human approval is required to execute."}


def _take_plan(token: str) -> dict:
    with _LOCK:
        entry = _PLANS.pop(token,None)
    if not entry or entry[1] < time.monotonic():
        raise ValueError("Approval reference missing, already used, or expired.")
    return entry[0]


def local_approval(plan: dict) -> bool:
    """Modal decision on the physical desktop, not controlled by the MCP client."""
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    try:
        description = plan["summary"] + "\n\n" + "\n".join(
            f"{i}. {describe_step(s)}" for i,s in enumerate(plan["steps"],1))
        description += "\n\nApprove this entire batch of targeted accessibility actions?"
        return bool(messagebox.askyesno("Local MCP action approval",description,parent=root))
    finally:
        root.destroy()


def execute_staged_plan(token: str, *, approver=local_approval) -> dict:
    """The reference cannot be replayed, and a human approves every batch."""
    plan = _take_plan(token)
    if not approver(plan):
        return {"approved":False,"steps_executed":0}
    count = execute(plan["steps"],stop=threading.Event())
    return {"approved":True,"steps_executed":count,
            "expected_steps":len(plan["steps"]),
            "note":"Action execution is not proof the intended UI outcome succeeded."}


def main() -> None:
    from mcp.server.fastmcp import FastMCP
    import pyautogui
    mcp = FastMCP("Screen Context Desktop Actions")

    @mcp.tool()
    def capabilities() -> str:
        """Return the supported app-agnostic, approval-gated desktop actions."""
        return "Stage a bounded plan of accessible-control clicks, waits, or complete field replacements (click, ctrl+a, type). Standalone MCP execution is currently unavailable pending reviewed target binding."

    @mcp.tool()
    def propose_actions(plan_json: str) -> dict:
        """Stage a proposed GUI action batch. This does not execute any input."""
        width,height = pyautogui.size()
        return stage_plan(plan_json,int(width),int(height))

    @mcp.tool()
    def execute_after_local_approval(approval_id: str) -> dict:
        """Show physical desktop confirmation and execute only if approved."""
        return execute_staged_plan(approval_id)

    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
