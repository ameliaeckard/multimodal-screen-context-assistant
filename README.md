# Multimodal Screen-Context Assistant

Native, opt-in screen-aware desktop prototype plus a separate screen-recording
analysis pipeline.

## Run the native desktop assistant (Windows)

```powershell
git pull origin main
py -m pip install -r requirements-desktop.txt
py desktop.py
```

Set `OPENAI_API_KEY` or enter a key in the app. Explicitly allow screen capture.
The desktop UI can watch for visible issues, retain a bounded task context in RAM,
answer questions about the area near the pointer, show a side bubble and issue
highlight, propose grouped GUI actions for your approval, and check outcomes.
**No clicks or typing occur until the user approves the full action plan.**

Offline **two-way conversation with Iris** is optional (`requirements-voice.txt`, local Vosk model, local pyttsx3 speech). Point at the screen, ask a question, hear a spoken response, then ask follow-ups without repeating her name for roughly 35 seconds. Microphone recognition pauses during speech; this is not full-duplex voice. Say "Thank you, that's all" or "That's it" to end the follow-up window and return to Iris-only wake listening. Unsafe or unsupported model-proposed shortcuts trigger one safe retry, then a non-executable explanation if the proposal is still invalid.
An optional approval-gated local MCP stdio adapter uses
`requirements-mcp.txt` and `python -m src.mcp_server`.

See [full Windows setup, controls, limitations and tests](README_DESKTOP.md).

## Screen-recording analysis (original pipeline)

Install Python 3.10+, FFmpeg and the core requirements:

```powershell
py -m pip install -r requirements.txt
streamlit run app.py
```

The recording and Streamlit demos are separate and remain read-only.
Model analysis requires a key and user-approved media uploads.

## Tests

```powershell
py -m pip install pytest
py -m pytest -q
```

A vision model cannot guarantee detection or diagnosis of every error.
Voice, overlays, real screen capture, and mouse automation also require
manual validation on Windows. The blue agent cursor is a visual marker,
not a second independent operating-system pointer.

### Reviewed voice editing

For a relevant spoken request, Iris explains the proposed change and
prepares an action plan. Review every step in the desktop dialog, then
**say "yes" to approve** or "no" to cancel. A spoken yes without the
displayed review never executes mouse or keyboard changes. Plans can
contain up to 128 reviewed steps (not the previous six-step limit);
new work requires a new approved batch. Iris minimizes its main
window during execution and exposes a floating STOP button.
