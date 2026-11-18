# Multimodal Screen-Context Assistant

This repository contains a notebook-derived, read-only multimodal screen-recording prototype and a separate consent-based live screen observer.

## Test the recording agent

Install Python 3.10+, FFmpeg (ffmpeg and ffprobe on PATH), then run:

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    streamlit run app.py

Upload a short MP4/MOV/WebM recording. Offline preview extracts keyframes; selecting AI analysis requires an OpenAI API key and sends approved frames/audio to a model. This pipeline is based on the project's original extraction, timestamp alignment, transcription and vision-notebook work.

## Test live screen observation

Install the Tesseract OCR executable and ensure it is on PATH for local OCR, then run:

    streamlit run live_demo.py

Tick capture consent, select Local OCR for on-device text and visible error recognition, and click Observe once or Start watching. The watch mode checks the primary display about every 3 seconds and stops after 15 accepted observations. Select Vision-language model and separately authorize uploads for richer visual descriptions. A provider API key is required.

Only run this on a computer with a graphical desktop. Live captures never write screenshot files to disk; the last screenshot remains in Streamlit session memory for change detection until cleared or the session ends. The assistant cannot click, type, or modify code.

## Tests

    python -m pytest -q

Local OCR can flag visible Python tracebacks and form errors, but it cannot reliably identify semantic bugs or provide trustworthy semantic descriptions. The cloud vision mode has not been validated on a complete annotated evaluation dataset. No model training is included. Continue validating with 20–50 human-labeled clips.
