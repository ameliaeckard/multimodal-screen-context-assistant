---
name: investigate-ui
description: Investigate a problem pointed out by the user or detected on screen, regardless of application.
---

# Investigate UI

1. Establish the user's goal and which screen element they mean, using the cursor when given.
2. Retrieve only relevant current-session task and event memory.
3. Separate visible evidence, possible causes, and missing information.
4. Prepare a small, bounded plan. Explain the expected effect and uncertainty.
5. Do not execute actions until the runtime obtains explicit approval of the complete plan.
6. Re-check the screen after approved steps; stop if the UI changed in unexpected ways.

7. Keep the approved target window in place. Use direct accessibility actions only, not global mouse or keyboard input. For an editable field, identify the exact field and provide its complete intended value using the active planner format. If a control cannot be operated safely, stop rather than switching applications.
