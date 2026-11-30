# Native Screen Assistant: contextual desktop prototype

The native Windows Tkinter application now offers **opt-in** screen observation
and video analysis, **session context memory**, desktop issue popups and highlights,
cursor-guided questions, optional offline **"Iris"** voice input, and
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
2. Type a question into the small field, move the pointer over the suspicious
   external element without clicking, then press **Enter**. Voice questions
   can also use the pointer. The screenshot and optional cursor crop plus
   relevant session events go to the model. Clicking Iris's own button or
   pointing outside the primary display falls back to full-screen analysis.
   Watching pauses for questions.
3. Click **Memory** to inspect the inferred task and bounded event summaries,
   or **Clear all session memory** to discard them. Memory is in RAM only.
4. On an issue bubble, click **Investigate** to ask the model for a proposed
   batch of actions. Read **all** steps in the approval window. **Cancel** does
   nothing. **Approve entire plan** runs just those steps; then the assistant
   rechecks the screen. **STOP actions** stops before the next step.
5. During approved actions on Windows, the blue agent marker appears near
   the target and disappears after the plan ends. It is a visual marker, not
   a second OS pointer. Windows UI Automation interacts directly with compatible
   accessible controls without moving the physical mouse. Unsupported controls
   fail without a global-input fallback. Use STOP to interrupt subsequent steps.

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

Click **Voice: off** to enable Iris. Point at something on the screen and
say **"Iris, turn this program into multiplication instead of addition."**
The current request takes priority over older errors. Iris sends the full
screen plus a cursor-centered close-up, then answers in the side bubble and
speaks the reply aloud using local system speech synthesis (`pyttsx3`).

After Iris finishes talking, there is a **35-second follow-up window**:
you can say **"And rename the function"** without repeating her name.
Outside that window, say **"Iris"** first. You can optionally set
`SCREEN_CONTEXT_WAKE_WORD` to a different phrase.

To **end the current conversation** early, say **"Thank you, that's all"**,
**"That's it"**, **"Goodbye"**, or **"Stop listening"**. Iris will close
the follow-up window without calling the AI, show **"Listening for Iris..."**,
and ignore ordinary background speech until you say the wake phrase again.
The microphone remains in wake-word mode (for a full microphone shutdown,
click **Voice: on** to switch voice off). Saying "thanks" in a longer
question does not end your conversation.

Voice status is shown in the main application and a small screen-side pill.
Uncheck **Speak Iris replies aloud** to make the assistant text-only, or use
**Stop speaking**. Clicking **Voice: on** turns the mic off.

Voice is **turn-based, not simultaneous full-duplex audio**: the app stops
recognizing microphone input while reasoning or speaking to prevent echo.
Local Vosk transcribes speech, and local `pyttsx3` produces voice.
Screen images are still sent to the vision model under your separate capture
consent. Revoking consent blocks new API calls, including subsequent video audio segments;
an already-started request may finish. Vosk phrase matching is not a dedicated wake-word detector; validate
real-world activation accuracy.

### Scope, safety, and limitations

- Never silently clicks, types, submits, deletes, pays, or alters an application.
  An explicit grouped approval is required before actions start.
- The model is asked to avoid destructive or sensitive operations, but a visual
  model can still propose imperfect plans. Review every click coordinate and
  keyboard step. Steps are structurally allowlisted but not independently proven safe.
  If a proposed keyboard shortcut is unsupported, the planner requests a new
  safe proposal once. If it is still invalid, the review dialog presents an
  explanation with **no executable steps**. It never silently removes a step,
  expands the shortcut allowlist, or performs an unapproved action.
- No background app integrations, file scraping, or application API access.
  An optional local MCP stdio server can run independently. Install via
  `py -m pip install -r requirements-mcp.txt`, then configure an MCP client
  to start `py -m src.mcp_server`. It exposes action proposal staging. Execution is currently blocked because
  this standalone server does not bind a reviewed target window and screenshot dimensions.
  The preview tool takes explicit screenshot width and height; it never executes actions.
  It does not access the GUI application's in-memory task context.
- The Windows overlay uses click-through transparent top-level windows.
  On non-Windows systems, the bubble works but highlights and the blue
  ghost cursor are intentionally disabled to avoid blocking mouse input.
- For cursor/voice questions, the focus box is now calculated from pointer
  coordinates and the actual screenshot size, including a DPI scale adjustment.
  A pointer on a secondary monitor currently falls back to a full-primary-screen
  screenshot; multi-monitor targeting remains unsupported. Proactive watch
  highlights still rely on model-estimated regions.
- Model inference is not proof of correctness. Memory retains short derived
  event summaries, not raw screenshots or full transcribed screen text.
  It stays in memory and is discarded when the program exits.
- Do not activate screen monitoring or voice in the presence of other
  people's private information without consent. Disable capture and voice
  before working with passwords or sensitive data.
- Voice synthesis and conversational turn-taking require manual Windows tests; CI does not play audio.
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

## Voice-to-action workflow (reviewed edits)

The assistant first answers a spoken user request, then drafts a desktop action
plan for an actionable change. The plan appears in a review window; nothing
executes yet. Iris asks: **"Would you like me to edit this?"** Say **"yes"**
after inspecting the displayed steps to apply exactly that plan. **"No"**
cancels without any actions. You can also click **Approve displayed plan** or
**Cancel**, or submit a revision using **Revise plan** (and then review the
new plan from scratch). A vague "yes" outside a visible review cannot cause
desktop modifications. Spoken phrases like "also change..." while reviewing
request a new plan rather than secretly adding steps to an approved plan.

The prior six-step restriction has been replaced by a larger reviewed
action-plan capacity (up to 128 explicit steps as a runaway guard).
This is **not** unlimited autonomous execution: any additional work requires
another reviewed batch. The executor revalidates planned actions, adjusts
screenshot pixel coordinates to the OS mouse coordinate space on scaled
Windows displays, and hides the main assistant window while acting to avoid
covering the target. A small floating STOP control appears during actions;
Global mouse automation is not used. The application
rechecks the screen after finishing or cancelling.

`KeyboardInterrupt` during `py desktop.py` generally means the app was
interrupted with Ctrl+C, not necessarily that the desktop assistant crashed.
Close the app normally to end a session. CI exercises logic only; the
floating stop control, voice approval and cursor accuracy need a real
Windows test.


## Submission validation

Run the full suite with the core and desktop dependencies installed:

```powershell
py -m pip install -r requirements.txt -r requirements-desktop.txt
py -m pytest -v --junitxml=test-results.xml
```

The popup integration test requires a graphical Tk display. Headless runners
skip it explicitly; this is not a pass. Complete the real Windows checks in
[MANUAL_TESTING.md](docs/MANUAL_TESTING.md). For research measurements, follow
[EVALUATION.md](docs/EVALUATION.md). The standalone MCP adapter is preview-only;
use the desktop review dialog for actual computer interaction.


## Refined review and session lifecycle

A plan now names its expected observable outcome and each locally bound
accessibility control before approval. Iris rechecks the target and
control identity (runtime ID, automation ID, process, type, name, parent
chain, bounds and supported pattern) at execution. An unbound or changed
control cannot be acted upon. If a step would reveal a new control or move
a later one, split the work and review a new plan after inspecting the
changed state. This deliberately favors refusal over guessing.

Execution reports distinguish completed, skipped, interrupted and failed
steps, with plan identity, timing and intended outcome. Verification compares
the actual result against the approved intent. A model-visible confirmation
is not independent proof of application correctness. Partial changes are
reinspected when capture permission and target visibility allow. Iris never
automatically retries, rolls back, or extends an approved action plan.

Session memory now groups observations and short exchanges into a bounded
set of task/workspace contexts. On Windows, local window identity helps
select relevant prior context; otherwise inferred application/activity
is used. Signoff ends the active conversational exchange context. Clear
session invalidates all pending proposals, offers, speech callbacks,
previous results, task goals and in-flight model responses, stops watching
and voice, and requests STOP for approved actions still running. Their
local completion status can still be reported without restoring old memory.
Re-enable monitoring/voice after clearing. Remote data already sent to
the API cannot be recalled by clearing local memory.

The watcher stops on authentication, permission, invalid model and other
non-retryable failures. Temporary network/rate-limit/server failures use
interruptible exponential delays (2, 4, 8, 16 seconds, or a longer
reasonable Retry-After); after five consecutive failures it stops.
Long server retry delays stop monitoring for manual restart. Model
errors are summarized without raw exception contents. No action is retried.


## macOS observation (unverified compatibility)

The same Tk application is intended to support read-only observation and
cursor questions on macOS. Install Python 3 with Tk support, FFmpeg/ffprobe
for recording analysis, and grant Screen Recording and Microphone access in
System Settings > Privacy & Security to the launching terminal/Python app.
Restart the launching application after changing OS permissions if required.

```sh
python3 -m pip install -r requirements.txt -r requirements-desktop.txt
python3 desktop.py
# Optional local voice:
python3 -m pip install -r requirements-voice.txt
export SCREEN_CONTEXT_VOSK_MODEL=/path/to/extracted-vosk-model
python3 desktop.py
```

Local voice dependencies and Tk/Pillow capture require actual macOS testing.
Windows UI Automation planning/execution is explicitly unavailable on macOS;
click-through highlights and the blue cursor remain Windows-only. Observation
uses a primary display and does not guarantee alignment across monitors.

If Watch screen was enabled before a cursor question or reviewed action,
Iris pauses the watcher and resumes after the operation/review and any active
voice follow-up or pending edit offer finish. Stop watching or revoke consent
to cancel the pending restart. A terminal watcher error stops rather than
restarting indefinitely.


If a spoken response promises a plan, Iris now retains the pending request until the foreground operation and speech have finished. The **Prepare changes** button in the main window is a manual fallback after any observation. It only drafts a review; it never approves or executes anything. If planning fails, read the reason in the review dialog and reselect the intended application before retrying. Stop speaking skips narration without discarding an already pending review.
