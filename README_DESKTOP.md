# Screen Assistant (simple desktop version)

A native Tkinter program, not Streamlit. It has **two actions**: optional **Record question** (manual start/stop speech transcription), and **Analyze screen** (one consented screenshot). There is **no wake phrase, background microphone, continuous screen surveillance, or voice playback**.

## Run on Windows

```powershell
cd multimodal-screen-context-assistant
git pull origin main
py -m pip install -r requirements-desktop.txt
py desktop.py
```

Enter your `OPENAI_API_KEY` in the window (or set it in your environment). Default image model is `gpt-4o`; the Model field can be changed.

1. Open your code or program in another window.
2. In Screen Assistant, check **I allow sending one screenshot**. Nothing is sent before you click Analyze.
3. Optionally type your question or click **Record question**. If you record, click **Stop recording** to finish. Speech is transcribed **locally with Vosk** and displayed as editable text. The speech model is downloaded on first use from alphacephei.com into `models/`.
4. Click **Analyze screen**. The assistant window hides briefly so the screenshot captures the work behind it.
5. Read **Text read from screen** (AI visual transcription), plus **Explanation and suggested fix**. Verify syntax punctuation against the actual editor before applying a fix.

Your manually recorded question is sent to the AI as text only when you click Analyze. Microphone audio is not uploaded. The current app uses a single screenshot, not a video history. Its interpretation may be wrong and it never executes or modifies code. The screenshot is held in memory and submitted to the OpenAI API only after explicit per-session permission and a click. Move sensitive content off the screen first.

## Example check

For `def greet_user(name)` without the trailing `:`, the screen transcription should preserve the missing colon and the explanation should identify a likely Python `SyntaxError` on the function definition. The independent local `ast.parse` check runs on AI-transcribed code, never on your original file, so it should be treated as a clue rather than proof.

## Tests

`py -m pytest tests/test_desktop.py -q`