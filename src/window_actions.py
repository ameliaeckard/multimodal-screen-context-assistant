"""Windows-only control-level automation. Never inject global mouse or keys.

UI Automation Invoke/Toggle/SelectionItem and Value patterns operate on controls
directly. Unsupported controls fail closed; there is no physical-input fallback.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
import re
import sys


def _windows():
    if sys.platform != "win32":
        raise RuntimeError("Independent-cursor actions require Windows UI Automation.")
    import win32gui
    import win32process
    return win32gui, win32process


def snapshot_target() -> dict:
    """Bind the reviewed screenshot to the foreground external window."""
    gui, process = _windows()
    hwnd = gui.GetAncestor(gui.GetForegroundWindow(), 2)
    if not hwnd or not gui.IsWindowVisible(hwnd) or gui.IsIconic(hwnd):
        raise RuntimeError("No visible target window. Reinspect the application.")
    _, pid = process.GetWindowThreadProcessId(hwnd)
    if pid == os.getpid() or gui.GetClassName(hwnd) in {
        "Progman", "WorkerW", "Shell_TrayWnd", "ConsoleWindowClass",
        "CASCADIA_HOSTING_WINDOW_CLASS",
    }:
        raise RuntimeError("Select a supported application page, not Iris or a desktop/shell.")
    return {"hwnd": int(hwnd), "pid": int(pid),
            "rect": tuple(gui.GetWindowRect(hwnd)),
            "title": gui.GetWindowText(hwnd)[:120]}


class UnsupportedControl(RuntimeError):
    """A control cannot be safely identified or operated."""


def require_same_control(expected, actual):
    if not expected or expected != actual:
        raise UnsupportedControl("The reviewed control changed or is no longer identifiable. Reinspect and approve again.")


class WindowActions:
    """An approved plan is confined to one unchanged top-level window."""

    def __init__(self, target: dict, source_size: tuple[int, int],
                 logical_size: tuple[int, int]):
        self.gui, self.process = _windows()
        self.target = target
        self.source_size = source_size
        self.logical_size = logical_size
        self.selected = None
        self.selected_binding = None
        self.replace_all = False
        self.check_target()
        from pywinauto.uia_element_info import UIAElementInfo
        from pywinauto.controls.uiawrapper import UIAWrapper
        from pywinauto.uia_defines import NoPatternInterfaceError
        self.info_class = UIAElementInfo
        self.wrapper = UIAWrapper
        self.no_pattern = NoPatternInterfaceError

    def check_target(self):
        hwnd = self.target["hwnd"]
        if (not self.gui.IsWindow(hwnd) or not self.gui.IsWindowVisible(hwnd)
                or self.gui.IsIconic(hwnd)
                or self.process.GetWindowThreadProcessId(hwnd)[1] != self.target["pid"]
                or tuple(self.gui.GetWindowRect(hwnd)) != tuple(self.target["rect"])
                or ("title" in self.target and self.gui.GetWindowText(hwnd)[:120] != self.target["title"])):
            raise UnsupportedControl("The reviewed target window moved, closed or changed. Reinspect it.")

    def marker_point(self, x: int, y: int) -> tuple[int, int]:
        # UI Automation uses physical screenshot pixels; Tk markers use logical coordinates.
        sw, sh = self.source_size
        lw, lh = self.logical_size
        return round(x * lw / sw), round(y * lh / sh)

    def _inside_target(self, info):
        # Walk UIA parents, allowing cross-process accessibility providers only
        # when their nearest native window belongs to the reviewed root.
        for _ in range(64):
            if info is None:
                break
            handle = info.handle
            if handle:
                if self.gui.GetAncestor(handle, 2) == self.target["hwnd"]:
                    return
                raise RuntimeError("The selected control is outside the reviewed application.")
            info = info.parent
        raise RuntimeError("Cannot associate this control with the reviewed application.")

    def _control(self, x, y):
        self.check_target()
        info = self.info_class.from_point(x, y)
        if info is None:
            raise UnsupportedControl("No accessible control at the reviewed point.")
        self._inside_target(info)
        # Text inside a button is commonly a child of the actionable control.
        for _ in range(12):
            self._inside_target(info)
            if info.control_type in {"Edit", "Button", "CheckBox", "RadioButton",
                                     "ListItem", "DataItem", "ComboBox", "ToggleButton"}:
                if info.element.CurrentIsPassword:
                    raise UnsupportedControl("Password controls cannot be edited.")
                control = self.wrapper(info)
                if not control.is_enabled() or not control.is_visible():
                    raise UnsupportedControl("The reviewed control is not enabled and visible.")
                return control
            info = info.parent
            if info is None:
                break
        raise UnsupportedControl("This page element does not expose a supported action.")

    def _check_control(self, control):
        self.check_target()
        self._inside_target(control.element_info)
        if (not control.is_enabled() or not control.is_visible()
                or control.element_info.element.CurrentIsPassword):
            raise UnsupportedControl("The reviewed control is no longer available.")

    def fingerprint(self, control):
        """Read UIA identity and required pattern, not the editable field value."""
        info = control.element_info
        kind = info.control_type
        patterns = {"Edit": "value", "CheckBox": "toggle", "ToggleButton": "toggle",
                    "RadioButton": "selection_item", "ListItem": "selection_item",
                    "DataItem": "selection_item", "Button": "invoke"}
        pattern = patterns.get(kind)
        if not pattern:
            raise UnsupportedControl("Unsupported accessibility control type.")
        try:
            interface = getattr(control, "iface_" + pattern)
            if pattern == "value" and interface.CurrentIsReadOnly:
                raise UnsupportedControl("The reviewed field is read-only.")
        except self.no_pattern as exc:
            raise UnsupportedControl("The required accessibility pattern is unavailable.") from exc
        name = str(info.name or "")
        if re.search(r"\b(delete|erase|purchase|pay|send|password|reset|shutdown|uninstall)\b", name, re.I):
            raise UnsupportedControl("Potentially destructive or sensitive control refused.")
        runtime_id = tuple(int(n) for n in (info.element.GetRuntimeId() or ()))
        if not runtime_id:
            raise UnsupportedControl("No reliable accessibility runtime identity.")
        rect = info.rectangle
        parents = []
        parent = info.parent
        for _ in range(8):
            if parent is None:
                break
            parents.append((int(parent.handle or 0), str(parent.control_type or ""),
                            str(parent.automation_id or ""), str(parent.name or "")[:120]))
            if parent.handle == self.target["hwnd"]:
                break
            parent = parent.parent
        return {"runtime_id": runtime_id, "handle": int(info.handle or 0),
                "process_id": int(info.process_id), "automation_id": str(info.automation_id or ""),
                "type": kind, "name": name[:160], "parents": tuple(parents),
                "rectangle": (rect.left, rect.top, rect.right, rect.bottom), "pattern": pattern}

    def bind(self, x, y):
        return self.fingerprint(self._control(x, y))

    def click(self, x, y, *, stop, on_step=None, expected=None):
        if expected is None:
            raise UnsupportedControl("No reviewed accessibility identity.")
        control = self._control(x, y)
        require_same_control(expected, self.fingerprint(control))
        if on_step:
            on_step(self.marker_point(x, y))
            # Allow the UI thread to display Iris's blue marker before acting.
            if stop.wait(0.35):
                return False
        if stop.is_set():
            return False
        control = self._control(x, y)
        self._check_control(control)
        require_same_control(expected, self.fingerprint(control))
        if stop.is_set():
            return False
        kind = control.element_info.control_type
        self.selected = None
        self.selected_binding = None
        self.replace_all = False
        if kind == "Edit":
            try:
                value = control.iface_value
            except self.no_pattern as exc:
                raise RuntimeError("This editor does not support direct text replacement.") from exc
            if value.CurrentIsReadOnly:
                raise RuntimeError("The selected field is read-only.")
            # Select an edit target without moving the user's caret or focus.
            self.selected = control
            self.selected_binding = expected
            return True
        # Invoke only documented control patterns, never click_input()/set_focus().
        try:
            if kind in {"CheckBox", "ToggleButton"}:
                control.iface_toggle.Toggle()
            elif kind in {"RadioButton", "ListItem", "DataItem"}:
                control.iface_selection_item.Select()
            elif kind == "ComboBox":
                raise RuntimeError("Direct combo-box editing is not supported.")
            else:
                control.iface_invoke.Invoke()
        except self.no_pattern as exc:
            raise RuntimeError("This control cannot be operated without the physical cursor.") from exc
        return True

    def key(self, key):
        if key != "ctrl+a" or self.selected is None:
            raise RuntimeError("Select an editable field before requesting a whole-field replacement.")
        self._check_control(self.selected)
        require_same_control(self.selected_binding, self.fingerprint(self.selected))
        # Semantic select-all for Iris only: do not send global keyboard input.
        self.replace_all = True

    def type(self, text):
        if self.selected is None or not self.replace_all:
            raise RuntimeError("Direct typing requires an approved field click and ctrl+a first.")
        self._check_control(self.selected)
        require_same_control(self.selected_binding, self.fingerprint(self.selected))
        value = self.selected.iface_value
        if value.CurrentIsReadOnly:
            raise RuntimeError("The selected field is read-only.")
        value.SetValue(text)
        if value.CurrentValue != text:
            raise RuntimeError("The application did not confirm the requested field value.")
        self.replace_all = False


@contextmanager
def open_backend(target, source_size, logical_size):
    """Initialize COM on the action worker and release it when finished."""
    _windows()
    import pythoncom
    pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
    try:
        yield WindowActions(target, source_size, logical_size)
    finally:
        pythoncom.CoUninitialize()
