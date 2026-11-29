# Final development handoff

## Executive summary

The native Iris prototype and original recording pipeline are preserved.
Three consolidated development phases address action validation, consent,
voice and recurrence, and research/submission preparation. This is a
research prototype awaiting full verification, not a production release.

## Baseline and changes

- Initial memory contribution: 38307ca291ecc0fdcd239c7c9d4fe2a1b1ca9051.
- Push 1: 5c584fd3604e17b9b9db1d1e56dba66b0b02ff37. Unified action-plan
  allowlist and sequence validation, complete preview text, tests/docs.
- Push 2: 52e1c400e90d4d771c35847b67e1022945d57e4d. Revocable capture
  permission, guarded results, voice approval, recurrence, masking and
  preview-only MCP, with regression tests.
- Push 3: the commit containing this document. Use `git log -3 --oneline`
  for its final hash (a commit cannot contain its own hash).

Files in this phase: tests/test_desktop.py (headless GUI guard),
tests/test_evaluation.py (synthetic metric tests), evaluation/ (runner,
metrics, manifest schemas, judgment and interaction templates), docs/
(research protocol, architecture, manual tests, demonstration, limitations,
status), README files and .gitignore. No workflow changes.

## Verification status

| Area | Classification | Evidence / gap |
|---|---|---|
| Core automated suite | PARTIALLY IMPLEMENTED | User supplied pre-push-3 run: 95 passed, 1 failed creating Tk due to missing DISPLAY. No post-push-3 count yet. |
| Live screen capture and overlays | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | Actual Windows display test pending. |
| Vision model / recording pipeline | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | Real model and recording evaluation pending. |
| Cursor grounding | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | DPI and answer correctness pending. |
| Voice and follow-up | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | Real mic and synthesis tests pending. |
| Selective memory and recurrence | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | Logic tests exist; task switch and recurrence need live verification. |
| Native approval and Windows interaction | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | Backend, STOP, actual outcome and target validation pending. |
| Standalone MCP execution | UNSUPPORTED | Preview only; no reviewed target binding. |
| Evaluation framework | IMPLEMENTED — MANUAL VERIFICATION REQUIRED | Runner and metric tests added; real experiments not run. |
| Privacy and reliability | PARTIALLY IMPLEMENTED | Consent gating implemented; limitations and full audit remain. |

## Known test issue

The user reported 95 passing tests and one failure at tk.Tk() with
no DISPLAY in a headless Linux environment. The GUI test now skips only
recognized missing-display errors; other TclError exceptions and assertion
failures still fail. A real Windows display must run the same test.
New metric tests are synthetic and have not been run in this environment.

## Outstanding work before submission (priority order)

1. Pull final changes and run `py -m pytest -v --junitxml=test-results.xml`.
   Record actual pass, fail, error and skip counts; investigate any failure.
2. On Windows run MANUAL_TESTING.md; prioritize permission revocation,
   approval rejection, target binding, STOP, action verification and DPI.
3. Collect independently labeled and consented research media; run A–F
   using EVALUATION.md, respecting cost caps. Record results, sample sizes
   and failures, and review answer correctness.
4. Rehearse DEMONSTRATION.md on presentation hardware.
5. Report unresolved issues honestly in the project paper and presentation.

No manual Windows verification or paid API experiments were performed by
this commit. No fabricated scores, datasets or latency measurements.
Submission readiness is conditional on steps 1–4; outstanding issues include
real model compatibility, context isolation, action failure recovery,
resource behavior and graphical correctness. See LIMITATIONS.md.
