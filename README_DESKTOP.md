# Native screen-context assistant (desktop prototype)

This is a **native Tkinter app**, not a Streamlit webpage. It listens for **"I don't know what's wrong"** while you explicitly leave listening enabled. Local Vosk recognition triggers one **authorized** screenshot; an image-capable OpenAI model replies with a short explanation and pyttsx3 speaks it aloud.

## Windows quick start

1. Open PowerShell in the repository's root folder.
2. Run `py -m pip install -r requirements-desktop.txt`.
3. Run `py desktop.py` (or double-click `run_desktop.bat`).
4. Click **Install voice model** once. This downloads the English small Vosk model from `alphacephei.com` to `models/`. You can also manually download `https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip` and extract its folder there.
5. Set `OPENAI_API_KEY` in your environment or enter a key in the window (not saved). Default image model: `gpt-4o-mini`.
6. Check **Allow screenshots to be sent to the AI when I trigger an analysis**. This is required for any screenshot transmission.
7. Click **Start listening**. Say **"I don't know what's wrong"** and pause. Or use **Analyze screen now** to bypass the microphone.
8. The assistant displays and speaks a short response. **Stop listening** ends microphone access; uncheck the screenshot permission to stop model transmission.

## Privacy / limitations

- Vosk processes microphone audio **offline**. No microphone recording is transmitted to the API.
- Only one screenshot per authorized trigger is transmitted to the selected AI model; the screenshot stays in memory and is not written to disk by the app.
- The screenshot may include sensitive information. Move or close sensitive windows before enabling sharing. Screen-analysis requests may cost money.
- The app takes the primary-display screenshot at the time of the trigger. It has **no visual memory**, doesn't continuously capture, doesn't edit code, and doesn't listen to a full conversation.
- The speech trigger may miss words depending on microphone and environmental noise. Vosk's small English model is imperfect.
- The offline recognizer requires the downloadable Vosk model. Internet is required for initial model installation and AI inference.
- Tkinter, sounddevice, the speech engine, and desktop capture must be tested on a **physical Windows PC**. Headless tests cannot verify microphone and speaker hardware.

## Tests

`py -m pytest tests/test_desktop.py -q`

## Packaging (optional)

To build a Windows `.exe` locally, install `pyinstaller` and run `py -m PyInstaller --noconfirm --onedir --windowed --name ScreenContextAssistant desktop.py`. The model will still download on first use into the executable's adjacent `models` folder; this build has not yet been validated on Windows.
