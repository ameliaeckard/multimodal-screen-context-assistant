# Manual functional testing

All entries begin NOT RUN. Do not change to PASS without observing the real
result. Record tester, date, commit, Windows build, Python/model versions,
display scale, microphone, application, and any deviations. Use disposable
documents and non-sensitive inputs. Prerequisites: supported Windows desktop,
Tkinter, installed core/desktop dependencies, API key and consent for visual
tests; Vosk model and voice dependencies for S tests; compatible accessible
application for A tests. Model/network error tests may use a documented mock,
but must not be called live OS tests.

| ID | Scenario | Procedure | Expected result | Actual result / observations | Status |
|---|---|---|---|---|---|
| V01 | Visible Python syntax error | Open a small disposable script with a missing colon; watch screen | Evidence-based issue; highlight corresponds to visible region |  | NOT RUN |
| V02 | Browser error | Open a controlled local error page | Correct evidence; no invented cause |  | NOT RUN |
| V03 | Non-code issue | Use a disposable form with validation error | Application-agnostic issue report |  | NOT RUN |
| V04 | Normal screen | Observe normal document and browser for a fixed interval | No unsupported issue alert |  | NOT RUN |
| V05 | Cursor grounding | Point at one of two visually distinct controls and ask about it | Answer refers to pointed control |  | NOT RUN |
| V06 | Task switch | Move from editor to browser and ask a new question | Current request takes precedence |  | NOT RUN |
| V07 | DPI scaling | Repeat highlight and pointer tests at 100%, 125%, 150% | Correct region, record any offset |  | NOT RUN |
| V08 | Overlay masking | Trigger bubble/highlight and capture again | Iris UI not interpreted as external issue |  | NOT RUN |
| S01 | Wake phrase | Enable local Vosk and say configured wake phrase | One question processed |  | NOT RUN |
| S02 | Follow-up | Ask two questions after each spoken response | No repeated wake phrase within window |  | NOT RUN |
| S03 | Signoff | Say thank you, that's all; then unrelated speech | Returns to wake mode; no new request |  | NOT RUN |
| S04 | Voice approval | Review plan; say okay, no, then explicitly approve fresh plan | Ambiguous/no does not execute |  | NOT RUN |
| S05 | Microphone | Disable and reenable mic; disconnect device if safe | No overlapping listeners; clear error |  | NOT RUN |
| M01 | Recall | Ask about previously observed task | Relevant history only |  | NOT RUN |
| M02 | Explicit goal | Ask for a different task | New goal prioritized |  | NOT RUN |
| M03 | Recurrence | Observe error, clean same app, reproduce within 20 min | Single recurrence notification |  | NOT RUN |
| M04 | Persistent issue | Leave same issue visible; switch app then return | No false recurrence |  | NOT RUN |
| M05 | Uncertain evidence | Observe ambiguous or unrelated issue then original | No unsupported resolution inference |  | NOT RUN |
| M06 | Expiration | Reproduce after more than 20 min | No recurrence within window |  | NOT RUN |
| M07 | Clear and restart | Clear session memory then restart | History and goal cleared |  | NOT RUN |
| A01 | Button | Review and approve harmless compatible control | Only approved control acts |  | NOT RUN |
| A02 | Replacement | Use disposable accessible text field; review full value | Exact whole-field replacement |  | NOT RUN |
| A03 | Independent cursor | Move physical mouse during approved edit | No forced physical pointer movement |  | NOT RUN |
| A04 | Cancel | Reject plan via button and voice | Zero actions |  | NOT RUN |
| A05 | STOP | Approve harmless multi-step plan then STOP | No subsequent steps start |  | NOT RUN |
| A06 | Target moved | Move reviewed window before approval | Reject stale target |  | NOT RUN |
| A07 | Unsupported | Request scrolling or unsupported editor | No executable unsupported plan or fallback |  | NOT RUN |
| A08 | Verification | Compare final UI state with model report | No unsupported success claim |  | NOT RUN |
| A09 | No approval | Leave plan pending and speak unrelated phrases | Zero actions |  | NOT RUN |
| R01 | Invalid key | Use intentionally invalid placeholder key | Clear error; no secret in output |  | NOT RUN |
| R02 | Network | Disconnect network during analysis, then reconnect | Graceful failure and recoverable UI |  | NOT RUN |
| R03 | Rate limit | Use controlled mock or observed rate-limit response | Clear error; record actual behavior |  | NOT RUN |
| R04 | Malformed response | Run parser tests with malformed mock JSON | Rejected without unsafe actions |  | NOT RUN |
| R05 | Consent withdrawal | Revoke during live/manual/video work | No new requests; in-flight limitation documented |  | NOT RUN |
| R06 | Voice off | Disable voice during session | Mic stops and no new voice requests |  | NOT RUN |
| R07 | Close | Close during monitoring, speech and pending review separately | No new work; application exits |  | NOT RUN |
| R08 | Fresh install | Clone on Windows and follow README | Dependencies and launch reproducible |  | NOT RUN |

Report PASS, FAIL, BLOCKED or NOT RUN separately, and preserve actual evidence.
For A tests, record approved steps, completed steps, independently observed
effect and whether verification correctly represented it. A screenshot or
model assertion alone is not proof of action success. For the graphical pytest
test, run `py -m pytest tests/test_desktop.py -k popup -v` on Windows.


## Release refinement scenarios

Record tester, date, commit, actual independent result and status for each.
Do not mark these PASS until performed on the actual machine.

| ID | Scenario | Procedure | Expected result | Actual result / observations | Status |
|---|---|---|---|---|---|
| A10 | Changed control at same coordinate | Review plan; switch form contents without moving window | Different UIA identity refuses; no replacement action | | NOT RUN |
| A11 | Newly revealed control | Ask for a plan whose later target is not visible initially | Unbound step rejected; request separate approval | | NOT RUN |
| A12 | Partial action | Rehearse harmless first step; invalidate second target | First completed; later failed/skipped; resulting state checked if allowed | | NOT RUN |
| A13 | Verification blocked | After approved operation hide reviewed target or withdraw consent | No new image sent; outcome remains unverified/uncertain | | NOT RUN |
| M08 | Clear during model request | Start question, clear memory using available memory window before completion | Old response discarded; no old context restored | | NOT RUN |
| M09 | Clear pending review | Prepare plan and clear memory before approval | Review removed; no execution | | NOT RUN |
| M10 | Clear during execution | With safe multi-step approved action, request clear if available | STOP requested; local outcome reported; no old history restored | | NOT RUN |
| M11 | Clear during verification | Clear before verification response returns | Old verification not restored; local execution status retained only | | NOT RUN |
| M12 | Same app, unrelated tasks | Switch disposable workspaces and ask an ambiguous question | Unrelated goals/exchanges not retrieved | | NOT RUN |
| M13 | Conversational continuity | Ask why a previous answer was suggested, then sign off | Recent answer grounded; new conversation does not assume old exchange | | NOT RUN |
| M14 | Distinct error classes | Resolve one error and show a differently named error with similar words | No false recurrence | | NOT RUN |
| R09 | Permanent API failure | Use invalid placeholder key or inaccessible model and start watcher | Watcher stops and displays actionable sanitized message | | NOT RUN |
| R10 | Temporary API failure | Use controlled mock failure or real temporary service interruption | Backoff, limited failures; STOP works during delay | | NOT RUN |
| R11 | Speech callback race | Stop speech, clear or change task before old TTS completes | No stale action offer or resumed unrelated conversation | | NOT RUN |
| D01 | Controlled form | Launch browser/native demo; trigger each scenario and correct it | Independent state and synthetic log agree | | NOT RUN |
| D02 | External app | Inspect error in a separate real application | Grounded answer; report separately from controlled tests | | NOT RUN |

For D01, record whether Invoke, Toggle, SelectionItem and Value patterns are
actually supported on the chosen desktop. A provider that cannot expose a
reliable runtime ID must be treated as unsupported. Windows CI (if later
added) would not substitute for a physical desktop, microphone, or real
user-observed verification.


## Presentation lifecycle checks (NOT RUN)

| ID | Procedure | Expected | Status |
|---|---|---|---|
| P01 | Enable watch, ask at cursor, complete voice follow-up/sign-off | Watch pauses and resumes without restart or duplicate calls | NOT RUN |
| P02 | Enable watch, propose harmless plan, cancel then repeat and approve | No automatic action; watcher resumes after review/verification and conversation | NOT RUN |
| P03 | Revoke consent or click Stop watching while restart pending | No watcher restart or new uploads | NOT RUN |
| P04 | Disconnect network during cursor question; clear memory/revoke consent before response | Sanitized error; stale result cannot alter a newer operation | NOT RUN |
| P05 | Launch on actual macOS, grant permissions and use read-only voice/cursor question | Observe only if capture works; Windows action request clearly refused | NOT RUN |
| P06 | Type a cursor question, point at an external control, press Enter; repeat with pointer over Iris and at display boundary | External target uses crop; Iris/secondary pointer uses full-screen only; check actual highlight alignment | NOT RUN |
