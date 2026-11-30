# Limitations and future work

- Vision-language predictions are probabilistic and can hallucinate evidence,
  miss small or transient issues, or give wrong coordinates. OCR syntax checks
  operate on transcribed text, not the actual source file.
- Capture is sampled, primarily single-monitor; frame deduplication can miss
  changes. DPI and click-through overlays require real Windows verification.
- Local speech uses Vosk phrase matching, not a robust dedicated wake detector;
  background noise and half-duplex turns limit accuracy. Voice is optional.
- Memory is bounded RAM-only derived context. Similarity, app identity and
  recurrence are heuristic; missing evidence cannot establish resolution.
  Redaction is best effort, not guaranteed secret removal. Do not capture
  sensitive screens. Clearing memory is not deletion of previously sent data.
- The cloud model receives opted-in images and, for recordings, optional audio
  transcription input. Revocation checks gate subsequent calls; in-flight
  network operations cannot be recalled. No privacy guarantee for all
  third-party API retention.
- Windows UI Automation supports selected accessible controls only. Some
  applications and editors are unsupported. Blue cursor is visual, not a
  second OS pointer. STOP cannot undo actions or interrupt a synchronous
  accessibility call already running. Approval is necessary but not proof
  of safety or intended outcome; use harmless tasks. The standalone MCP
  adapter is preview-only.
- Model compatibility, screen localization, real voice, resource cleanup,
  post-action verification and action failure recovery require hands-on tests.
- No authentic performance results are claimed until real experiments are run.
  A headless GUI skip is not a passing graphical test.

Future work: stronger grounding/temporal modeling, more robust evaluation,
broader provider coverage, privacy-preserving local inference, multi-monitor and other OS
support. These are outside the present submission scope.


## Release refinement limitations

- Control fingerprints are strict and provider-dependent. Runtime ID,
  hierarchy or bounds changes can cause conservative refusal; an action that
  reveals a new control needs another reviewed plan. The preflight compares
  immediate click regions and validates currently exposed patterns; it is
  not proof of all semantic safety, and destructive-name filtering is
  best effort. No unrestricted coordinate or global-input fallback.
- Execution logs distinguish attempted, completed and skipped actions. A
  failing synchronous call may have side effects; an interrupted operation
  cannot be automatically undone. Model-visible confirmation is not an
  independent test result. Verification is unavailable when target visibility
  or permission is lost.
- Task/context matching uses local window identity when available, inferred
  app/activity and text overlap. It can split related tasks or merge similar
  ones and may miss recurrences; no unrestricted 20-minute memory. History
  is bounded, temporary and redacted best-effort. Clearing stops new work
  from the old session, but cannot recall already-sent data.
- The controlled browser/WinForms demo has not been executed on a physical
  Windows machine in this development environment. Actual accessibility
  patterns, DPI, microphone, model behavior and hardware remain validation
  requirements. Report controlled and generalization outcomes separately.
- Reproducibility tools and synthetic fixtures are not a collected dataset,
  and do not establish model accuracy, latency, cost or task success.

Presentation refinement: scrolling is unsupported; macOS read-only startup,
permissions, voice and capture are unverified on actual hardware. The watcher
pauses across foreground questions/reviews, speech and active follow-up
windows; explicit stop/revocation cancels restart. A cursor over Iris's own
windows or outside the primary display cannot establish a grounded target.
Synthetic coordinate tests do not establish physical highlight accuracy.

Accessibility repair: desktop planning now receives a bounded read-only inventory of compatible controls within the reviewed window. Model selections must reference listed control IDs; exact fingerprints are checked at preflight and execution. DPI awareness is requested before Tk startup on Windows. Physical Windows provider compatibility and the controlled native form still require hands-on verification. No global-input fallback was added.

Hosted Windows tests exercise the synthetic native form, browser form and Tk review path. Run results are tracked per commit. Local audio devices, monitor configurations and live model performance still require physical trials.
