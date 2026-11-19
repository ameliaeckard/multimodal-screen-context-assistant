# Screen Assistant: proactive issue observer

Native **Tkinter** desktop program. It doesn't need a question or use your microphone. It examines a consented screenshot or a small number of timestamped frames from a selected screen recording and reports potential problems, on-screen text, and a suggested fix. It does **not** execute or edit code.

## Windows quick start

```powershell
cd multimodal-screen-context-assistant
git pull origin main
py -m pip install -r requirements-desktop.txt
py desktop.py
```

For screen recordings, install FFmpeg and make sure **both `ffmpeg` and `ffprobe`** are in your PATH. On Windows: `winget install Gyan.FFmpeg`, then reopen PowerShell.

Set `OPENAI_API_KEY` in your environment or enter it in the window. Default image-capable model is `gpt-4o` (configurable). Turn on the checkbox allowing selected screen/video evidence to be sent to the AI. No data is sent before you opt in and start an action.

The interface has just **three actions**, plus one collapsible **Frame rate settings** section:

- **Watch screen**: starts checking your primary monitor automatically, at the configured rate (default **0.2 FPS**, or once every five seconds). If the screen is unchanged, it avoids repeat API calls when possible. Rechecks even static screens approximately every 45 seconds. Click **Stop watching** to stop captures. This is not continuous video streaming.
- **Check once**: momentarily hides its window and takes one screen image for analysis.
- **Open video...**: choose an `.mp4`, `.mov`, `.webm`, or `.mkv` recording, up to ten minutes. Extracts up to the configured number of representative frames (default twelve) with the project's existing `src.agent.preprocess` pipeline. If the recording includes audio, uses the existing transcription function and shows the speech transcript with findings. Audio failure doesn't prevent visual analysis.

Use **Frame rate settings ▸** to reveal three sliders:

| Slider | Range | Default | Effect |
| --- | --- | --- | --- |
| Screen watch rate | 0.1–1.0 FPS | 0.2 FPS | How frequently the watcher captures a screenshot and considers making an AI request. Changes apply during an active watch session. |
| Video sampling rate | 0.25–2.0 FPS | 0.5 FPS | Density of candidate frames extracted from prerecorded videos. |
| Max video frames sent to AI | 4–24 | 12 | Upper bound on images included in a single video analysis. Higher values can increase cost. |

Note: 0.2 FPS means **one screenshot every five seconds**, not 0.2 video frames per second of continuous streaming. Unchanged screens are generally skipped; static screens get rechecked about every 45 seconds. Higher capture and video rates can increase usage and API costs, and the frame cap can reduce actual submitted FPS in long videos.

The app shows **Issue detected**, **Possible issue**, **No confirmed issue**, or **Not enough evidence**, followed by the AI's transcription and the specific visual evidence / suggested fix. It does **not** assume that every program has a bug. Errors are not guaranteed to be recognized.

### Example: missing colon

```python
def greet_user(name)
    print("Hello, " + name)

greet_user("Alex")
```

The intended result is **Possible issue: Python function definition missing a colon**. The model should transcribe the missing colon accurately, and a local `ast.parse` check on the AI-transcribed code provides a second clue. Because transcription can be wrong, the result is not proof that the real source file has that error.

## Privacy and limitations

- No microphone, wake-word service, voice playback, file editing, or hidden background monitoring. Capturing starts only after explicit permission and button press.
- **Watch screen** masks its own window; move the application away from code you want analyzed. The masked region cannot be inspected. Only the primary monitor is captured.
- Each sampled screenshot/frame is sent to the configured OpenAI vision API. If video has audio, the audio is also sent for transcription. Screen and audio data may be sensitive, and model usage may incur costs. Turn off permission or stop watching when finished; an in-flight request might still finish.
- Only sampled video frames are inspected: short-lived or unsampled errors can be missed. Videos over ten minutes are not supported. Extracted media is stored in a temporary folder and removed after processing; your chosen video file is not modified.
- Screen text is **AI-generated transcription**, not byte-exact OCR; code punctuation may be wrong. The `ast.parse` check uses that transcription, not the real source file, and must be treated as a hint.
- The model cannot confirm runtime correctness without execution or traceback evidence. Real Windows screen capture and cloud-model accuracy require a manual desktop test.

## Tests

```powershell
py -m pip install pytest
py -m pytest tests/test_desktop.py -q
```
