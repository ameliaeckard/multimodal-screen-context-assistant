# Presentation alignment — Iris

Reference: Final Demo: Screen-Context Assistant, 10 slides, supplied Nov 29,
2026. Reviewed main at 8767064931be0c1e6e3494a304c33cd8a420bff6. Baseline
[CI run](https://github.com/ameliaeckard/multimodal-screen-context-assistant/actions/runs/46232874227):
127 passed, 1 skipped (headless Tk popup), zero failures. Subsequent verified counts: 133 passed / 1 skipped at 6ccbb9e, and
137 passed / 1 skipped at 0aa0d09. Recheck exact final CI run.

| Slide | Implementation mapping and status | Test/manual evidence; correction |
|---|---|---|
| 1: Iris | desktop.py, src/context_memory.py, src/computer_use.py; implemented in source | Full end-to-end lifecycle unverified on hardware. Fill in author/course/date. |
| 2: Problem | Consent in src/capture_permission.py, pointer grounding in src/visual_focus.py, reviewed actions in src/window_actions.py | Consent revocation and exact approval checks in suite; manually test R05, A04, A09. No guarantee of perfect safety. |
| 3: Related work | src/live.py, src/visual_focus.py, src/context_memory.py, src/window_actions.py | Design inspiration, not reproduction of prior results; independently verify bibliographic/statistical claims before submission. |
| 4: Overview | desktop.py, src/visual_focus.py, src/voice.py, src/window_actions.py, src/execution_result.py | Windows source implemented, actual Windows and macOS unverified. Change heading to “Observation and reasoning: Windows prototype; macOS compatibility unverified.” Recheck is evidence assessment, not independent proof. |
| 5: Grounding | src/visual_focus.py defaults to 640-px crop; desktop.py handles normalized region, DPI mapping and structured output | Coordinate logic tests, including 100/125/150% synthetic scaling; V05, V07, V08, P06 on real machine. Type then point and press Enter; Iris's own UI is not a valid focus target. Say crop is included when available; physical alignment is unverified. |
| 6: Memory | src/context_memory.py; 48-event default, 12-hour retrieval, up to 5 recalled, 20-minute recurrence, 0.6 overlap | test_release_memory.py; M01–M08. Score also adds 4 for selected task; task/workspace/class matching and confirmed clean interval qualify recurrence. Redaction is best effort, not guaranteed. |
| 7: Voice/actions | src/voice.py (Iris, 35 s, Vosk/pyttsx3), src/interaction_flow.py, src/computer_use.py (128 max), src/window_actions.py | S01–S05, A01–A13; real microphone and UIA pending. Replace “Five step kinds: click, type, key, scroll, wait” with “Four reviewed step kinds: click, type, key, wait; semantic Ctrl+A for accessible whole-field replacement. Scrolling unsupported.” STOP prevents later steps, cannot interrupt an in-flight synchronous call. |
| 8: Live demo | tools/demo_app.py, tools/demo_form.html, tools/demo_native.ps1, docs/DEMONSTRATION.md | Five scenario procedures exist; execute all on actual Windows desktop, including cancel/STOP and external app observation. Not yet demonstrated here. |
| 9: Results | baseline CI above; evaluation/ and docs/EVALUATION.md | Replace 84 with 127 for starting commit, or exact newer verified number (137 at second refinement push). Record skipped graphical test. Manual smoke test placeholder must remain unfilled until run. macOS startup/support not verified. No accuracy benchmark yet. |
| 10: Next steps | evaluation/run.py, evaluation/recording_ablation.py, src/window_actions.py | Recording ablation protocol now supplied; real data/results pending. macOS action backend outside scope; explicit goals already supported, stronger injection resistance remains future work. |

## Paper alignment
Iris is a pretrained vision-language-model application, not a newly trained
vision model. The original recording path uses FFmpeg sampling, difference
hash deduplication, optional speech transcription and timestamped windows;
window summaries and transcripts feed structured report synthesis. The live
desktop path uses opt-in sampled screenshots, optional cursor crop, bounded
task-aware derived memory and turn-based local speech. Optional Windows UI
Automation execution requires an exact reviewed plan and revalidation; after
execution, structured outcomes and new visual evidence support assessment.

Separate automated logic/mocked integration checks from actual hardware
observations and model experiments. Compare recording video-only, audio-only
and combined modalities on the same independently labeled cases. Score
intent, steps and explanations with blinded human judgments; report binary
error detection, request counts, latency, failures and available token usage.
Do not report recording localization as measured: the current recording
report schema has no bounding-box output. Cursor localization belongs to the
separate existing cursor experiment.

No unrestricted scrolling, global input or macOS control backend was added.
No physical desktop/audio or paid model experiments were run during this
review. Local checkout was blocked by unavailable GitHub DNS; repository
files and prior CI were inspected through GitHub. New tests need CI execution.
