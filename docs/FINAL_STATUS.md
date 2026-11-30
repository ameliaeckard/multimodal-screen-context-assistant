# Iris engineering and validation handoff

## Release assessment

The baseline at `4f2b5db2152e2ad385998222cc9e9026f5a27a72` passed 160 local tests with one display-dependent skip. Its Linux workflow could not establish that Windows would bind or edit a real field. Three tests exercised a second executor with a simulated backend that accepted clicks without the identities required by the runtime.

Planning also depended on playback becoming idle. Typed offers and spoken offers followed different paths. A whole-field correction required the model to express three mechanical steps. The previous executor read the provider value immediately after issuing a write. In the hosted Edge test, inventory and preflight succeeded and the final write step failed its confirmation check. These are observed code or test findings. The precise cause of any individual earlier failure on a user's machine cannot be reconstructed from an exception class alone.

## Changes and ownership

| Responsibility | Current implementation |
|---|---|
| Turn management | Tk owns the active foreground operation, review, and event queue. Requested reviews run independently of speech completion. Revocation and session clearing discard stale read operations. Voice input that began before the current review cannot approve it. |
| Perception and memory | Live observation uses the primary image and an optional cursor crop. Failed grounding removes the pointer hint. Automatic recall excludes unrelated tasks unless the user requests history. Live action planning requires a matching observed window. |
| Proposal | The model may reference an inventoried field by ID and supply its complete new value. The validator expands the replacement into selection, semantic select-all and writing before review. Replacement values and target identities are checked locally. |
| Execution | Only the reviewed executor in `src/execution_result.py` drives actions. UI Automation uses writable Value or, where available, a writable legacy accessible text role. Field fingerprints include a local digest of the original value. Revalidation detects intervening edits. Writes are issued once and read back for up to two seconds. |
| Verification | Per-step results distinguish completion, interruption and failure. A separate model call evaluates visible evidence. Local fingerprints stay out of the verification request. Windows fixture tests independently inspect application state. |
| Consolidation | Removed the unused alternate executor, its three mock-only tests, unreachable ComboBox dispatch, and unused MCP approval dialog. Shared OpenAI/Pillow declarations moved to `requirements-common.txt`. Desktop, voice, MCP and research entry points keep their own requirements. Playwright is a browser-test dependency. |
| Academic material | The recording pipeline, notebook, Streamlit interface, optional live demo, skills, evaluation manifests and team contributions retain their existing locations. The desktop guide replaces accumulated release notes with installation and operating instructions. |

## Validation evidence

- First change, `e734f9afbd775644395f5e03416d8c2ea339808e`. Linux and native Windows jobs passed. The synthetic WinForms app independently reported a valid configuration after the production executor edited it.
- Second change, `1c59c96360210de8d84df0c5892284de96ddcdbe`. Linux ran 159 passing tests with three Windows-only skips. Windows passed the native backend test and the full typed Tk workflow with deterministic model responses. The Edge test failed at write confirmation.
- The final change adds bounded readback, a delayed-provider regression and cleanup. Consult the Python tests run for the exact commit being evaluated. The Windows job exercises WinForms, Edge and the Tk workflow. The Ubuntu job runs Tk with a virtual display. [Python tests on main](https://github.com/ameliaeckard/multimodal-screen-context-assistant/actions/workflows/tests.yml?query=branch%3Amain)
- The CI workflow uses disposable fixtures and simulated model responses. Physical microphone quality, live model decisions, visual cursor alignment across display scales, user interruption timing and accuracy on novel tasks require separate trials.

## Demonstration and academic evaluation

Follow the [desktop guide](../README_DESKTOP.md) for installation and the directory repair, then use the [manual protocol](MANUAL_TESTING.md) for cancellation, revision, STOP, consent withdrawal and recurrence after a clean interval. For the presentation, report the independent form status alongside Iris's own verification. Unsupported custom editors and scrolling remain outside the action backend.

For research, populate a consented manifest and independent labels. Run the dry run before authorizing any calls. Compare recording video-only, audio-only and combined conditions on identical cases. Report detection metrics, runtime failures and human scoring separately from integration-test results. [Evaluation instructions](../evaluation/README.md)
