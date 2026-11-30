# Final demonstration

## Rehearse on the presentation machine

Install core/desktop dependencies, optional voice requirements and a local
Vosk model. Use a real Windows desktop and consented disposable inputs.
Choose a vision model that works with the installed API key. Never use a
production account or real personal data. Check actual UIA patterns before
demonstrating changes.

```powershell
py tools/demo_app.py --native
# Browser fallback if the native form cannot launch:
py tools/demo_app.py
py desktop.py
```

## Controlled sequence

1. Launch the controlled form and Iris. Select a compatible model and grant
   capture permission; enable optional voice. Choose **Load valid example**.
   Confirm the form independently reports READY. Observe the normal state.
2. Click **Reproduce directory error** manually, leaving the visible
   validation message on screen. Watch for Iris's issue bubble and highlight.
3. Point at the output field and ask, "Iris, what is wrong with this field?"
   For text, type the question in Iris, move the pointer to the output field
   without clicking, then press Enter. Clicking Iris's own button yields
   full-screen analysis rather than a misleading crop of Iris.
   Ask a follow-up ("Why did you suggest that?"). Check the answer against the
   actual form rule. Say "Thank you, that's all" to end the conversation.
4. Correct the field manually to demo:/output. Allow a clean observation.
   Reproduce the same error within 20 minutes and observe whether it is
   recognized as a recurrence. Repeat a different error as a negative control.
5. Request a harmless whole-field replacement. Inspect expected outcome,
   target and locally bound control names in the review dialog. Cancel once;
   verify no change. Generate a fresh plan, approve explicitly and move the
   physical mouse independently. Watch the blue marker, then compare the
   actual READY/error state with the structured step results and verification.
6. Demonstrate STOP or a deliberately moved target only on harmless actions.
   Verify remaining steps did not start. Manually export the synthetic
   interaction log if useful for independent evidence.
7. Demonstrate generalization separately in an external app: use a disposable
   Python editor with an explicit syntax error, a browser's local error page,
   or a spreadsheet validation warning. Ask a read-only question about the
   visible issue and compare with actual evidence. Do not claim a controlled
   form result proves generalization to that external app.
8. Show memory clearing, disable consent and voice, and close Iris.

## Fallbacks

- Microphone: type the cursor question and use UI approval buttons.
- API/network: display clearly labeled previously collected outputs or
  independently captured screenshots; do not present them as live analysis.
- Unsupported accessibility controls: show the safe refusal and switch to
  a preverified standard control, or demonstrate observation only.
- Incorrect localization: acknowledge the error, ask at the cursor, record
  the mismatch; never approve based on incorrect visual grounding.
- Failed/partial interaction: inspect the real state and execution report.
  Do not retry without a fresh plan and approval.
- No graphical environment: run headless tests, show architecture and genuine
  prerecorded evidence. The live Windows accessibility demo remains unverified.

The forms are controlled synthetic environments. Their actual observed
results must be distinguished from external application generalization and
from mocked software tests. See [tools/README.md](../tools/README.md).
