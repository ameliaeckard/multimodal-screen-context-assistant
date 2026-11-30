# Multimodal Screen-Context Assistant

Native, opt-in screen-aware desktop prototype plus a separate screen-recording
analysis pipeline.

## Run the native desktop assistant (Windows)

```powershell
git clone https://github.com/ameliaeckard/multimodal-screen-context-assistant.git
cd multimodal-screen-context-assistant
py -m pip install -r requirements-desktop.txt
py desktop.py
```

Set `OPENAI_API_KEY` or enter a key in the app. Explicitly allow screen capture.
The desktop UI can watch for visible issues, retain a bounded task context in RAM,
answer questions about the area near the pointer, show a side bubble and issue
highlight, propose grouped GUI actions for your approval, and check outcomes.
**No clicks or typing occur until the user approves the full action plan.**

Offline **two-way conversation with Iris** is optional (`requirements-voice.txt`, local Vosk model, local pyttsx3 speech). Point at the screen, ask a question, hear a spoken response, then ask follow-ups without repeating her name for roughly 35 seconds. Microphone recognition pauses during speech; this is not full-duplex voice. Say "Thank you, that's all" or "That's it" to end the follow-up window and return to Iris-only wake listening. Unsafe or unsupported model-proposed shortcuts trigger one safe retry, then a non-executable explanation if the proposal is still invalid.
An optional local MCP stdio adapter uses `requirements-mcp.txt` and
`python -m src.mcp_server`. It previews plans only; standalone execution is
unsupported because it does not bind a reviewed target window.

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
py -m pip install -r requirements.txt -r requirements-desktop.txt
py -m pytest -v --junitxml=test-results.xml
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


## Research and submission

The research question is whether visual context, cursor grounding, and selective
session memory improve desktop issue detection and assistance while retaining
explicit user control. The system uses pretrained vision-language models; it
does not train a new computer vision model.

- [Architecture](docs/ARCHITECTURE.md)
- [Evaluation protocol and commands](docs/EVALUATION.md)
- [Evaluation runner and templates](evaluation/README.md)
- [Manual verification checklist](docs/MANUAL_TESTING.md)
- [Final demonstration](docs/DEMONSTRATION.md)
- [Limitations](docs/LIMITATIONS.md)
- [Final status and remaining work](docs/FINAL_STATUS.md)

The evaluation runner defaults to a dry run. Actual model experiments require
explicit opt-in, a user-provided dataset and an API-call cap. No experimental
results are claimed until measurements are collected.


## Release validation

The controlled form provides safe, repeatable errors independently of Iris:

```powershell
py tools/demo_app.py
py tools/demo_app.py --native
```

The native alternative requires Windows PowerShell and standard WinForms.
Neither demo is specially recognized by Iris. See [tools/README.md](tools/README.md).

The recording notebook is at [notebooks/screen_context_template.ipynb](notebooks/screen_context_template.ipynb).
The original recording and read-only live demos remain available with
`streamlit run app.py` and `streamlit run live_demo.py`; install core
requirements and FFmpeg first (Tesseract is optional for local OCR).
AI recording analysis requires separate upload consent. To verify the release
without paid model calls:

```powershell
py -m pytest -v --junitxml=test-results.xml
py -m pytest tests/test_release_evaluation.py -v
py tools/demo_app.py --print-path
```

Research data: follow [evaluation/DATASET.md](evaluation/DATASET.md).
Generate figures only from measured results with `py -m evaluation.report --help`.
The current status and mandatory remaining verification are in
[docs/FINAL_STATUS.md](docs/FINAL_STATUS.md).

## Final presentation and evaluation handoff

See [slide alignment](docs/PRESENTATION_ALIGNMENT.md), [final status](docs/FINAL_STATUS.md), [manual testing](docs/MANUAL_TESTING.md), and [recording modality ablation](docs/EVALUATION.md#g-recording-modality-ablation). Windows is the target desktop demo; macOS read-only compatibility is unverified. Use exact CI results and real observed research measurements, not placeholder results.
