# Iris · Multimodal Screen-Context Assistant

Iris watches the primary screen, notices visible issues, answers questions, and performs requested work with real mouse and keyboard input. The only remote service used by Iris is OpenAI for vision and audio understanding. No application integrations, accessibility-control binding, browser automation, or direct edits to user files.

## Setup and run

Use Python 3.11 and install FFmpeg/FFprobe for recording analysis.

~~~bash
python -m pip install -r requirements-desktop.txt
python desktop.py
~~~

On Windows, use 'py' instead of 'python' if needed. Set OPENAI_API_KEY or enter it in Iris, and enable screen/recording upload consent. On macOS, grant Screen Recording, Accessibility, and Input Monitoring to the terminal or Python process. Linux requires a graphical X11 session, a working screenshot backend (such as scrot), and xclip or xsel for clipboard input; Wayland may not permit global input.

## Use

- **Diagnosis first.** Before any input, Iris takes one screenshot and states the problem plus a short numbered plan (shown bottom-left for about three seconds, spoken when voice is on, and repeated at the top of the final result). For "fix my code" requests, Python's own parser decides the edits from the editor's exact text (currently missing `:` on block headers and missing block indentation). Example: `def sum(a, b)` / `return (a + b)` becomes `def sum(a, b):` / `    return (a + b)`. Working logic is never changed. Once a plan exists, old session notes are no longer sent with each action, so stale memory cannot invent edits.
- **How code fixes are applied.** Iris doesn't rely on the vision model's reading of your code; that reading invented missing `)` on correct lines. It clicks once on blank space inside the editor (zoom-checked), copies the editor's exact text with Ctrl+A, Ctrl+C, then Ctrl+Home to clear the selection, and restores your clipboard. It confirms the copy really came from the editor by matching it to the visible code at the same line numbers. Python's parser then decides the edits. Errors it can't fix safely, such as a stray `)`, are reported and never edited, and Iris keeps checking for colon and indentation errors. Each target line is reached with the keyboard and selected; the selection is copied and must equal the old line before Iris pastes. Afterwards Iris copies the whole file again. If it doesn't match the intended result exactly, Iris undoes its own pastes and confirms your code is back. Code-fix requests never fall back to the general typing agent. If a click opens a menu, Iris presses Escape and tries another spot (up to three).
- **Sequenced steps.** Every action names the plan step it advances. A click, double-click, or right-click within about 28 px of an area that already worked is blocked unless it belongs to a different step, and Iris is told to move to the next step. A spot that failed twice is not tried a third time. Three blocked repeats stop the task. After each action Iris waits until the screen stops animating (up to 2.4 s) before judging the result, so Google Forms transitions are not mistaken for failures. Scrolls and typing right after a verified focus click skip the extra targeting review, which makes simple sequences faster. In general tasks, if a click fails and opens a large menu or dialog, Iris presses Escape before replanning.
- Type a goal and choose **Do task**; switch to the target application within two seconds. Iris observes, chooses one action, executes, and observes again (40-step default). It can navigate, scroll, click, type multiline text, and use ordinary keyboard shortcuts. Iris magnifies and reviews each proposed pointer target, verifies the result against before/after screenshots, and replans from visible failures instead of assuming success. It stops after repeated unverified progress or before a fourth identical action. Renaming a whole field uses a separate replacement action: focus, select all, visually check the selection, and paste the replacement. Insertion is separate. Small code edits can use a single-line replacement: focus the intended unwrapped line, select it using Home/Shift+End, visually verify its exact scope, then paste only that line. Whole-editor replacement is reserved for explicitly requested rewrites. Malformed reviewer JSON is retried once with the actual validation error; genuine negative reviews are not overridden. A blocked selection feeds the reason back into bounded replanning without pasting. Final completion is also visually reviewed. These extra vision calls improve grounding but increase task latency and API usage.
- **Ask** analyzes the screen without acting. **Watch** looks for visible issues using only the current screenshot; it pauses on an issue notification. Choose **Fix it** on the notification to start a task.
- Unlike the whole-plan review shown in the demo slides, this build uses real mouse and keyboard input, not Windows UI Automation. Choosing **Do task** starts the action loop. Only actions Iris classifies as irreversible get a separate visible confirmation. Use **Ctrl+Alt+Shift+Enter** to approve the displayed action; **Ctrl+Alt+Shift+S** or floating **STOP** cancels. If the target area or overall screen changes significantly during confirmation, Iris stops instead of acting on stale coordinates. Use **Ask** when you want feedback without desktop input.
- **Open recording** extracts frames and a Whisper transcript. To ask about the loaded recording in Iris, mention the recording or use a timestamp, for example, “What did I click around 00:20 in the recording?” Iris sends up to six retained frames near a requested time, or a spread across the clip if no time is given. Routine screen questions do not attach recording frames or its transcript. Use `streamlit run app.py` for the separate recording-only workflow described by the notebooks. The original recording is not modified.
- Optional voice: install requirements-voice.txt, extract a local Vosk model, set SCREEN_CONTEXT_VOSK_MODEL to its directory, and turn Voice on. The default wake phrase is "Iris".

## Research and tests

~~~bash
python -m pip install -r requirements.txt -r requirements-desktop.txt
python -m pytest -q
python tools/demo_app.py
~~~

The local form is a safe fixture. Check actual desktop actions manually on Windows and macOS. The original read-only recording analysis is available with 'streamlit run app.py' and notebooks/screen_context_template.ipynb.

The evaluation examples are schemas, not collected data. Copy examples into ignored evaluation/data/, replace placeholders with consented, independently labeled inputs, and dry-run the experiment before enabling paid requests:

~~~bash
python -m evaluation.run --manifest evaluation/data/manifest.json --experiment detection --models gpt-4o gpt-4o-mini --repeats 2
python -m evaluation.recording_ablation --help
python -m evaluation.report --help
~~~

Use --execute and --max-calls only after reviewing the request budget. Store raw outputs under ignored evaluation/results/; publish aggregate anonymized results only. The CSV templates support human judgments and interaction measurements. Do not invent research results.

## Known limits

The blue buddy cursor is a visual marker, not a second OS pointer. Actual mouse and keyboard input are synthesized on the primary display; Iris glides the real pointer, restores its prior position after each pointer action, and stops when it detects that you moved it. Small timing races remain possible. Restart the task to continue. Retina and downscaled screenshots use a uniform coordinate mapping; mixed-DPI secondary displays are unsupported. The model can misunderstand screens or miss an irreversible action, so confirmation is not a guarantee. Use test accounts and non-sensitive data; never expose credentials on a captured screen. A stop request prevents further input but cannot undo an action already issued or cancel an in-flight network response. Clipboard typing requires a working clipboard and restores text only. Physical desktop behavior and OS permissions require real-machine testing. Validation failures show a short raw model-response preview locally; do not share it if it contains sensitive text.
