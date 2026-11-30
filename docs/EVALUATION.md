# Research evaluation protocol

## Research questions and data

Does proactive visual analysis correctly identify visible issues? Does cursor
grounding or selective memory improve answers? What tradeoffs arise from
sampling rate, model selection and permission-gated computer interaction?

Collect real, consented screenshots and short screen recordings across
programming, browser, forms, spreadsheets or other accessible desktop apps.
Include both normal and issue screens, visible and transient errors, unrelated
task switches, and negative controls. Aim for 20–50 independent cases if time
permits, with balanced classes; report actual sample sizes and distributions.
Do not use private accounts, real passwords or customer data. Keep raw media
outside version control. Annotate labels before model calls, ideally with two
reviewers and adjudication. Record case ID, application, visible issue label,
evidence, question, expected answer, region and scenario where relevant.
Keep cases independent; variants of one screenshot are paired, not independent
examples. Do not treat illustrative fixtures or mocked tests as research data.

## Reproducibility

Record commit hash, operating system, display scale, Python version, model ID,
sampling rate, repeat count, manifest version, trial count and date. Freeze
inputs and criteria before comparison. Save raw structured outputs locally.
Report failed and unscored trials separately. Use the same model and cases
across ablations. Review response correctness without knowing the condition
where possible. Do not tune on the final evaluation set.

```powershell
py -m pip install -r requirements.txt -r requirements-desktop.txt
py -m evaluation.run --manifest evaluation/data/manifest.json --experiment detection --models gpt-4o gpt-4o-mini --repeats 2
```

The command is a dry run. Add `--execute --max-calls N --output evaluation/results/detection.json`
with an explicitly approved integer N to perform real requests. A key must
already be set through OPENAI_API_KEY. No costs are authorized by default.

## A. Visual issue detection

Use independently labeled positive and normal screens. Treat model statuses
issue and possible as positive; no_issue and uncertain as negative for this
operational threshold, and report uncertain counts separately from raw rows.
Exclude failed calls from the confusion matrix but include their failure rate.
Report TP, FP, TN, FN, accuracy, precision, recall, F1, FPR, FNR and model
request latency. Static-image request latency is not live detection delay.
Report undefined metrics as null, not zero.

## B. Model comparison

Run A with multiple compatible model IDs and identical inputs. Repeat each
case at least twice if budget permits. Report per-model metrics, latency,
within-case classification agreement, and SDK-reported tokens where available.
Estimate cost only using dated model pricing; no current prices are embedded.
Do not hide unsupported or failing model calls.

## C. Cursor grounding

Use a manifest with question, screenshot-pixel pointer and annotated target
region. Execute `--experiment cursor` using the same model and cases for
full screen, full screen + pointer, and full screen + pointer + crop. Compare
independently judged answer correctness and localization. The runner records
model-returned normalized box IoU; the desktop UI instead uses the crop-derived
region for user-pointed questions. Keep these two measures distinct.
Use judgments.template.csv to score responses against the prewritten rubric.

## D. Memory ablation

Use `--experiment memory` with prior observations in history (task,
application, status, evidence), a prior explicit goal when relevant, and a
current question. Compare identical inputs with and without SessionMemory
context. Do not insert the expected answer or future observations into history.
Score correctness, continuity, relevant recall and irrelevant-history use.
For recurrence, use the real desktop session and controlled resolve/return
scenarios in MANUAL_TESTING.md; measure true and false recurrence alerts.
Offline history replay tests retrieval, not live memory accuracy.

## E. Sampling frequency

Use sampling.example.json as a schema for time-stamped frames with independently
annotated half-open error episodes [start,end). Record frames at a higher rate
than the highest tested rate to capture short events. Use
`--experiment sampling --rates 0.1 0.2 0.5 1.0` and a sampling manifest.
The replay uses the desktop frame-difference threshold and periodic recheck
rule, simulated sampling ticks, and actual model calls. Measure requests,
episode detection/misses, simulated time-to-first-positive, and separate
request wall time. It does not simulate network blocking or GUI scheduling.
Measure live CPU/RAM and actual requests per minute manually on Windows,
recording a fixed interval and identical scenarios for each rate.

## F. Computer interaction

Run controlled harmless tasks on Windows (compatible accessible buttons,
whole-field replacement, cancellation, STOP, moved target, unsupported
controls). Before every trial record expected effect and approval condition.
Use interaction.template.csv. Observe actual application state independently,
then score completion, incorrect interactions, unsupported handling, approval
enforcement and outcome verification. Report actual attempts and partial
completion, not just the number of steps. Never perform destructive actions.

## Results and limitations

No genuine experimental measurements have been collected by this change.
Fill results from the runner and human judgments. Include denominators,
excluded trials, sample bias, model nondeterminism, cost, and hardware
limitations. Compare conditions per case rather than treating repetitions
as independent samples. Distinguish automated regression tests, live manual
testing and research experiments.


## Release evaluation outputs and human scoring

See [dataset collection guidelines](../evaluation/DATASET.md). Manifests must
reference images inside their own directory. Ambiguous static cases may use
issue=null and are unscored, not normal negatives. Sampling frames require
boolean labels aligned to independent episode intervals. Do not place
ground-truth answers into prompt history.

The existing runner now writes a JSON run, incremental JSONL journal,
.summary.csv and .trials.csv. Output names are exclusive; choose a new
filename for each run. Metadata includes experiment UUID, UTC timestamp,
Git commit/dirty status, Python/OS, model/configuration, dependency versions,
manifest ID/SHA256, planned calls and actual trial count. Git provenance is
null if Git is unavailable. Synthetic mock runs are explicitly marked.
Metrics include confusion counts, precision, recall, F1, FPR/FNR, mean/median
latency, failures/unscored counts, per-condition case counts, localization
IoU with denominator, token usage when reported, and repeat consistency.

After a real run, copy judgments.template.csv and interaction.template.csv
to evaluation/results and independently score them. Use 0 or 1 only,
blank for missing/not applicable. Reviewer disagreement is unscored until
adjudicated; duplicate reviewer/trial identifiers are rejected. The
aggregator reports conflicts and matched-pair denominators, including
delta between paired conditions. Scores for irrelevant history and
unauthorized actions are error rates (lower is better). Preserve raw
reviewer judgments; record an adjudicated version separately.

```powershell
py -m evaluation.report --run evaluation/results/detection.json --output-dir evaluation/results/detection-report
py -m evaluation.report --judgments evaluation/results/judgments.csv --interaction evaluation/results/interaction.csv --output-dir evaluation/results/human-report
```

The report generator rejects synthetic model-run JSON and produces charts only
when scored data exist. Human CSV provenance must be verified by the team;
do not enter fictional values to populate figures. Report actual sample
sizes, unscored/failure counts, and distinguish replay delay from live
latency. Controlled-form trials and real external-app trials must be
reported separately.


## G. Recording modality ablation

Create an ignored manifest using evaluation/recording.example.json as a
schema; use real consented recordings with speech and independently annotated
ground truth. Run locally with FFmpeg/ffprobe on PATH:

```powershell
py -m evaluation.recording_ablation --manifest evaluation/data/recordings.json
```

The dry run checks inputs and probes duration without remote calls. To execute,
add --execute --max-calls N --output evaluation/results/recording-ablation.json,
where N is an authorized integer at least the printed upper bound. Use
--include-single to include a deterministic first-retained-frame baseline.
Each recording is preprocessed once and transcribed once; each condition uses
a fresh allowlisted bundle with no previous reports or task hints. Video and
single conditions omit all speech, audio condition omits all images, and
combined receives both. Shared preprocessing/transcription costs are reported
separately. Failed shared preparation leaves every paired condition unscored.
Uncertain/malformed binary predictions are unscored. Report coverage alongside
precision/recall/F1. For an unbiased paired comparison, report results on
cases successfully scored in all conditions as well as full-condition coverage.
Latency includes window and synthesis calls, not shared preprocessing.
Token counts are partial where SDK usage is unavailable. No localization is
available from the current recording report schema; evaluate localization in
the cursor experiment. Score intent, chronological actions, error evidence
and explanation independently using recording.judgments.template.csv; hide
condition from reviewers when feasible. No measured results are supplied.
