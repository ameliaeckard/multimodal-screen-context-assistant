# Native Screen Assistant: contextual desktop prototype

The native Windows Tkinter application now offers **opt-in** screen observation
and video analysis, **session context memory**, desktop issue popups and highlights,
cursor-guided questions, optional offline **"Hey Chat"** voice input, and
**human-approved** mouse/keyboard action proposals.

## Install on Windows

```powershell
git pull origin main
py -m pip install -r requirements-desktop.txt
py desktop.py
```

Enter your OpenAI API key (or set `OPENAI_API_KEY`) and enable the capture checkbox.
The assistant uses the configured vision model to interpret images. It does not
require integrations with the programs visible on the screen.

## Try the features

1. Click **Watch screen** and reproduce a visible warning or failed operation.
   A notification bubble should appear on the side. If the model returns a valid
   normalized `region` rectangle, a transparent orange border highlights it.
2. Move your mouse over a suspicious element, type a question into the small
   field, and click **Ask at cursor**. It sends the screenshot, cursor position,
   and a few relevant session events to the model. Watching pauses for questions.
3. Click **Memory** to inspect the inferred task and bounded event summaries,
   or **Clear all session memory** to discard them. Memory is in RAM only.
4. On an issue bubble, click **Investigate** to ask the model for a proposed
   batch of actions. Read **all** steps in the approval window. **Cancel** does
   nothing. **Approve entire plan** runs just those steps; then the assistant
   rechecks the screen. **STOP actions** stops before the next step.
5. During approved mouse actions on Windows, the blue agent marker appears
   near the target and disappears after the plan ends. This is a *visual second
   cursor*, not an independent OS pointer. `pyautogui` still briefly moves the
   real pointer because standard Windows GUI automation uses the active pointer.
   Moving the mouse into the top-left corner triggers PyAutoGUI's failsafe.

### Optional offline voice activation

Install optional libraries:

```powershell
py -m pip install -r requirements-voice.txt
```

Download an **English Vosk acoustic model** from
https://alphacephei.com/vosk/models and extract it to a folder. Set its path:

```powershell
$env:SCREEN_CONTEXT_VOSK_MODEL="C:\\path\\to\\vosk-model-small-en-us-0.15"
py desktop.py
```

Click **Voice: off** to opt in to microphone listening. Say
**"Hey Chat, what's wrong here?"** while pointing at the area.
You can also say "Hey Chat" and then a follow-up utterance. Click **Voice: on**
to disable the microphone. Speech recognition is local through Vosk;
screenshots sent for model analysis are remote under your separate opt-in.
This is a baseline utterance-based wake phrase detector, not a dedicated
always-on wake-word model. Test activation in your actual environment.

### Scope, safety, and limitations

- Never silently clicks, types, submits, deletes, pays, or alters an application.
  An explicit grouped approval is required before actions start.
- The model is asked to avoid destructive or sensitive operations, but a visual
  model can still propose imperfect plans. Review every click coordinate and
  keyboard step. Steps are structurally allowlisted but not independently proven safe.
- No background app integrations, file scraping, or application API access.
  An optional local MCP stdio server can run independently. Install via
  `py -m pip install -r requirements-mcp.txt`, then configure an MCP client
  to start `py -m src.mcp_server`. It exposes action proposal staging
  and execution only after a local physical-desktop approval dialog.
  It does not access the GUI application's in-memory task context.
- The Windows overlay uses click-through transparent top-level windows.
  On non-Windows systems, the bubble works but highlights and the blue
  ghost cursor are intentionally disabled to avoid blocking mouse input.
- Screen region coordinates are model-estimated; multi-monitor layouts and
  Windows display scaling may require calibration. Current capture is for
  the primary display.
- Model inference is not proof of correctness. Memory retains short derived
  event summaries, not raw screenshots or full transcribed screen text.
  It stays in memory and is discarded when the program exits.
- Do not activate screen monitoring or voice in the presence of other
  people's private information without consent. Disable capture and voice
  before working with passwords or sensitive data.
- The assistant cannot recover a step that already made an irreversible
  change, and STOP takes effect between actions, not in the middle of typing.

## Tests

```powershell
py -m pip install pytest
py -m pytest -q
```

Manual Windows smoke test: screenshot permission, watch for an error, side
notification and click-through highlight, cursor question, memory clearing,
offline voice opt-in, approve a harmless task (e.g. click a blank editor field),
blue marker display, STOP and post-action verification.
