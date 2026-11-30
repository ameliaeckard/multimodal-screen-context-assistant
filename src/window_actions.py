"""Windows-only control-level automation. Never inject global mouse or keys.

UI Automation Invoke/Toggle/SelectionItem and Value patterns operate on controls
directly. Unsupported controls fail closed; there is no physical-input fallback.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
import re
import sys
import time

SUPPORTED_TYPES = {"Edit", "Button", "CheckBox", "RadioButton", "ListItem", "DataItem"}


def configure_windows_dpi():
    """Request physical-pixel Win32 coordinates before Tk creates any HWNDs."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass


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
        self.web_window = self.gui.GetClassName(target["hwnd"]).startswith("Chrome_WidgetWin_")
        from pywinauto.uia_element_info import UIAElementInfo
        from pywinauto.controls.uiawrapper import UIAWrapper
        from pywinauto.uia_defines import IUIA, NoPatternInterfaceError
        from comtypes import COMError
        self.known_types = frozenset(IUIA().known_control_types)
        self.provider_errors = (COMError, KeyError, AttributeError, OSError, ValueError, RuntimeError)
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
                raise UnsupportedControl("The selected control is outside the reviewed application.")
            info = info.parent
        raise UnsupportedControl("Cannot associate this control with the reviewed application.")

    def _eligible_wrapper(self, info):
        self._inside_target(info)
        if info.control_type not in SUPPORTED_TYPES or info.element.CurrentIsPassword:
            raise UnsupportedControl("Unsupported or sensitive control.")
        control = self.wrapper(info)
        if not control.is_enabled() or not control.is_visible():
            raise UnsupportedControl("The reviewed control is not enabled and visible.")
        return control

    def _target_elements(self):
        # Search only the reviewed native window, never the entire desktop.
        root = self.info_class(self.target["hwnd"])
        if getattr(self, "web_window", False):
            # A cold Chromium provider may initially expose only browser chrome.
            # Wait for page content instead of offering to edit the address bar.
            deadline = time.monotonic() + 3
            while True:
                self.check_target()
                pages = [doc for doc in root.descendants(control_type="Document")
                         if doc.visible]
                if pages:
                    break
                if time.monotonic() >= deadline:
                    raise UnsupportedControl("The browser did not expose a visible page document. "
                                             "Keep the intended tab in front on the primary display and inspect again.")
                time.sleep(0.15)
        else:
            pages = [root]
        # Toggle is a pattern, not a registered UIA control type.
        available = SUPPORTED_TYPES.intersection(self.known_types)
        # Dense pages can exhaust the inventory limit on toolbar buttons alone.
        for kind in sorted(available, key=lambda kind: (kind != "Edit", kind)):
            for page in pages:
                try:
                    elements = page.descendants(control_type=kind)
                except self.provider_errors as exc:
                    print(f"[Iris UIA] inventory skipped {kind}: {type(exc).__name__}", flush=True)
                    continue
                yield from elements

    def catalog(self):
        """Read-only inventory of supported visible controls and exact bindings."""
        self.check_target()
        sw, sh = self.source_size
        bounds = self.target["rect"]
        entries = []
        seen = set()
        for index, info in enumerate(self._target_elements()):
            if index >= 600 or len(entries) >= 80:
                break
            try:
                binding = self.fingerprint(self._eligible_wrapper(info))
                l,t,r,b = binding["rectangle"]
                l,t = max(l, bounds[0], 0), max(t, bounds[1], 0)
                r,b = min(r, bounds[2], sw), min(b, bounds[3], sh)
                if r <= l or b <= t or binding["runtime_id"] in seen:
                    continue
                seen.add(binding["runtime_id"])
                entries.append({"id": f"c{len(entries)+1}", "x": (l+r)//2, "y": (t+b)//2,
                                "binding": binding})
            except self.provider_errors as exc:
                if not isinstance(exc, UnsupportedControl):
                    print(f"[Iris UIA] control skipped: {type(exc).__name__}", flush=True)
                continue
        self.check_target()
        print(f"[Iris UIA] inventory: {len(entries)} compatible controls", flush=True)
        return entries

    def _bound_control(self, x, y, expected):
        """Resolve exact reviewed identity within its original window, not an overlay."""
        self.check_target()
        l,t,r,b = expected["rectangle"]
        if not (l <= x < r and t <= y < b):
            raise UnsupportedControl("Reviewed point is outside the bound control.")
        # Native handle is an efficient lookup, but the full fingerprint must match.
        if expected.get("handle"):
            try:
                control = self._eligible_wrapper(self.info_class(expected["handle"]))
                if self.fingerprint(control) == expected:
                    return control
            except getattr(self, "provider_errors", (RuntimeError, ValueError, OSError, KeyError, AttributeError)):
                pass
        matches = []
        root = self.info_class(self.target["hwnd"])
        for index, info in enumerate(root.descendants(control_type=expected["type"])):
            if index >= 600:
                raise UnsupportedControl("Reviewed control search exceeded the safe limit.")
            try:
                control = self._eligible_wrapper(info)
                if self.fingerprint(control) == expected:
                    matches.append(control)
            except getattr(self, "provider_errors", (RuntimeError, ValueError, OSError, KeyError, AttributeError)):
                continue
        if len(matches) != 1:
            raise UnsupportedControl("The reviewed control changed or is no longer uniquely identifiable.")
        return matches[0]

    def _control(self, x, y, expected=None):
        self.check_target()
        if expected is not None:
            return self._bound_control(x, y, expected)
        info = self.info_class.from_point(x, y)
        if info is None:
            raise UnsupportedControl("No accessible control at the reviewed point.")
        self._inside_target(info)
        # Text inside a button is commonly a child of the actionable control.
        for _ in range(12):
            self._inside_target(info)
            if info.control_type in SUPPORTED_TYPES:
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
        """Bind UIA identity, the required pattern and a local edit-value digest."""
        info = control.element_info
        kind = info.control_type
        patterns = {"Edit": "value", "CheckBox": "toggle",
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
            if kind == "Edit":
                # Older providers may offer a writable MSAA text role through UIA.
                # Never try another writer after an attempted edit.
                interface = self.edit_interface(control, "legacy")
                pattern = "legacy"
            elif kind != "Button":
                raise UnsupportedControl("The required accessibility pattern is unavailable.") from exc
            else:
                # A UIA Button can implement Toggle instead of Invoke.
                try:
                    control.iface_toggle
                    pattern = "toggle"
                except self.no_pattern as toggle_exc:
                    raise UnsupportedControl("The required button pattern is unavailable.") from toggle_exc
        name = str(info.name or "")
        if re.search(r"\b(delete|erase|purchase|pay|send|submit|password|reset|shutdown|uninstall)\b", name, re.I):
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
        edit_state = {}
        if kind == "Edit":
            current = interface.CurrentValue
            if not isinstance(current, str):
                raise UnsupportedControl("The provider did not expose the current field value.")
            edit_state["value_digest"] = hashlib.sha256(current.encode("utf-8")).hexdigest()
        return {**edit_state, "runtime_id": runtime_id, "handle": int(info.handle or 0),
                "process_id": int(info.process_id), "automation_id": str(info.automation_id or ""),
                "type": kind, "name": name[:160], "parents": tuple(parents),
                "rectangle": (rect.left, rect.top, rect.right, rect.bottom), "pattern": pattern}

    def bind(self, x, y, expected=None):
        binding = self.fingerprint(self._control(x, y, expected))
        if expected is not None:
            require_same_control(expected, binding)
        return binding

    def click(self, x, y, *, stop, on_step=None, expected=None):
        if expected is None:
            raise UnsupportedControl("No reviewed accessibility identity.")
        control = self._control(x, y, expected)
        require_same_control(expected, self.fingerprint(control))
        if on_step:
            on_step(self.marker_point(x, y))
            # Allow the UI thread to display Iris's blue marker before acting.
            if stop.wait(0.35):
                return False
        if stop.is_set():
            return False
        control = self._control(x, y, expected)
        self._check_control(control)
        require_same_control(expected, self.fingerprint(control))
        if stop.is_set():
            return False
        kind = control.element_info.control_type
        self.selected = None
        self.selected_binding = None
        self.replace_all = False
        if kind == "Edit":
            # Select an edit target without moving the user's caret or focus.
            self.selected = control
            self.selected_binding = expected
            return True
        # Invoke only documented control patterns, never click_input()/set_focus().
        try:
            if expected["pattern"] == "toggle":
                control.iface_toggle.Toggle()
            elif kind in {"RadioButton", "ListItem", "DataItem"}:
                control.iface_selection_item.Select()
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

    def edit_interface(self, control, pattern):
        if pattern == "value":
            interface = control.iface_value
            if interface.CurrentIsReadOnly:
                raise UnsupportedControl("The reviewed field is read-only.")
        elif pattern == "legacy":
            try:
                from pywinauto.uia_defines import get_elem_interface
                interface = get_elem_interface(control.element_info.element, "LegacyIAccessible")
            except self.no_pattern as exc:
                raise UnsupportedControl("The field has no supported text interface.") from exc
            # MSAA ROLE_SYSTEM_TEXT, and UNAVAILABLE | READONLY | PROTECTED.
            if interface.CurrentRole != 0x2a or interface.CurrentState & 0x20000041:
                raise UnsupportedControl("The reviewed legacy text field is unavailable or protected.")
        else:
            raise UnsupportedControl("Unknown reviewed field interface.")
        return interface

    def type(self, text):
        if self.selected is None or not self.replace_all:
            raise RuntimeError("Direct typing requires an approved field click and ctrl+a first.")
        self._check_control(self.selected)
        require_same_control(self.selected_binding, self.fingerprint(self.selected))
        value = self.edit_interface(self.selected, self.selected_binding["pattern"])
        self.replace_all = False
        value.SetValue(text)
        # Browser renderers can acknowledge a write before the accessibility
        # tree publishes its new value. Poll this interface; never repeat the write.
        deadline = time.monotonic() + 2.0
        # The browser DOM uses LF; Windows providers can expose the same line breaks as CRLF.
        expected_text = text.replace("\r\n", "\n")
        while (value.CurrentValue or "").replace("\r\n", "\n") != expected_text:
            if time.monotonic() >= deadline:
                raise UnsupportedControl("Field write attempted. The provider did not confirm the new value.")
            time.sleep(0.05)
            self._check_control(self.selected)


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


def read_control_catalog(target, source_size, logical_size):
    with open_backend(target, source_size, logical_size) as backend:
        return backend.catalog()
