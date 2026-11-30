# Independent-cursor editing (Windows)

Install the updated desktop dependencies with `py -m pip install -r requirements-desktop.txt`.
Iris binds each reviewed plan to the visible target window at capture time. Its
blue cursor marks a screen point; Windows UI Automation invokes supported
controls or replaces an accessible editable field's whole value. No PyAutoGUI
or global input is used. Iris never explicitly moves or activates the target
window. The user must approve the exact plan; STOP prevents further steps.
A provider call already in progress may finish before STOP takes effect.

Supported: accessible buttons, checkboxes, radio buttons and selection items
that expose their corresponding UI Automation patterns, and writable Edit
controls exposing ValuePattern or a writable legacy accessible text role. A field edit is click, ctrl+a (semantic
whole-field selection), type (complete replacement value). Unsupported
controls, shortcuts, scrolling, and unbound targets stop without a global
input fallback. A supported button can still change the application's own
UI as a natural effect of the approved action. Many code editors, custom
canvas interfaces, games and some browser controls do not expose writable
patterns. The feature is not universal background automation.

Manual Windows test: open a harmless editable field with text and ask Iris
to replace its entire value. Review the target and three steps, approve,
move your mouse independently, and verify the exact text changed without
Iris moving the pointer. Cancel another plan and verify no edit. Move or
resize the target between review and approval; execution must stop. Try an
unsupported control; it must stop rather than moving your mouse. Repeat on
a DPI-scaled screen. Hosted Windows coverage and remaining physical checks are tracked in FINAL_STATUS.md.


Release preflight binds each click to its currently exposed UI Automation
identity and supported pattern before review. If the identity, hierarchy,
name, bounds or required pattern changes, the plan stops rather than
reusing coordinates. Review names and expected outcome. Controls revealed
only by earlier steps require another inspection and approval. Partial
completion is recorded and, when permitted and visible, verified against
the reviewed expected state. The verification model is not independent
ground truth.
