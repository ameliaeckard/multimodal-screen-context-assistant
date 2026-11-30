# Iris desktop guide

## Windows setup

Use Python 3.11 with Tk. In PowerShell, run these commands from the repository directory.

```powershell
git pull --ff-only origin main
py -3.11 -m pip install -r requirements-desktop.txt
py -3.11 desktop.py
```

Enter an API key in Iris or set `OPENAI_API_KEY` in your shell. Choose a vision-capable model available to that key. Enable capture consent before asking about a screen. The model receives the primary display with Iris windows masked where possible. Use disposable content for a demonstration.

For voice, install the optional requirements and point Vosk at an extracted English acoustic model. Adjust the path to your installation.

```powershell
py -3.11 -m pip install -r requirements-voice.txt
$env:SCREEN_CONTEXT_VOSK_MODEL = ".\models\vosk-model-small-en-us-0.15"
py -3.11 desktop.py
```

## Use the assistant

- **Watch screen** checks for visible changes and periodically rechecks a quiet screen. Use the sampling settings to adjust frequency. A bubble can identify a suspected issue and highlight its region.
- **Ask at cursor** uses a full image and, when available, a crop around the pointer. Type your question, point at the external control and press Enter. Clicking the Ask button places the pointer over Iris and gives a full-screen question.
- **Voice** uses the local wake word “Iris.” Ask follow-ups during the listening window. “Thank you, that's all” ends the conversation. Set `SCREEN_CONTEXT_WAKE_WORD` to customize the wake phrase. Microphone recognition pauses during playback and operations.
- **Prepare changes** requests a review for a live observation. An explicit typed edit request or actionable voice turn can start planning automatically. Check the application, control, complete replacement value and expected outcome. Revise, cancel, or approve the displayed plan. A revision requires fresh approval.
- **STOP actions** interrupts subsequent steps. An accessibility call already issued may finish. The blue marker identifies the action location while Windows operates on the bound control. Your physical mouse and keyboard stay available.
- **Memory** displays derived session history. Clearing the session discards this history and invalidates pending proposals. An already-started external request may finish.
- **Analyze video** uses the separate recording pipeline. Install FFmpeg and ffprobe on PATH for media processing. See the research instructions in the main README.

## Reproduce the field correction

Launch the following in a second PowerShell window. Select **Reproduce directory error**. Leave the form visible on the primary display.

```powershell
py tools/demo_app.py --native
```

Ask “Fix the invalid output directory.” Check the reviewed field and value. Cancel once and confirm the error persists. Request a fresh plan, approve it and compare Iris's report with the form's **READY** status. Repeat with the local browser fixture using `py tools/demo_app.py`. Keep a separate record of model diagnosis, target binding, execution and the application's own validation result.

To run the Windows integration tests, install Microsoft Edge and the test dependencies. The tests open disposable windows and use deterministic model replies where needed.

```powershell
py -3.11 -m pip install -r requirements-desktop.txt pytest playwright
py -3.11 -m pytest -v tests/test_windows_demo.py
```

## Other platforms and research

On macOS, use Python with Tk and install `requirements-desktop.txt`. Screen capture and microphone access require the corresponding macOS permissions. Windows provides the reviewed control backend. Physical macOS compatibility remains unverified.

Use the [manual testing protocol](docs/MANUAL_TESTING.md) for voice, DPI, STOP and task-switching trials. See the [release assessment](docs/FINAL_STATUS.md), [platform limits](docs/LIMITATIONS.md) and [evaluation guide](evaluation/README.md).
