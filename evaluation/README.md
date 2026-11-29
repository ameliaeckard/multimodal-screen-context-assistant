# Local evaluation

Use [the protocol](../docs/EVALUATION.md). Examples are empty/illustrative
schemas, not collected data. Do not use them to report performance.

1. Copy manifest examples into the ignored `evaluation/data/` directory.
2. Replace every placeholder with approved screenshots and independent labels.
3. Install core and desktop dependencies from the root.
4. Dry run to validate files and see planned API request counts.
5. Execute only after reviewing consent, cost and the explicit call cap.
6. Keep raw outputs in ignored `evaluation/results/`. Fill in judgment and
   interaction templates manually. Publish aggregate anonymized results only.

```powershell
py -m evaluation.run --manifest evaluation/data/manifest.json --experiment detection --models gpt-4o gpt-4o-mini --repeats 2
```

Add `--execute --max-calls N --output evaluation/results/detection.json` only
after replacing N with an approved budget. Actual SDK retries are disabled.
Results preserve failures as unscored records, not true negatives. The runner
calls the actual desktop analysis function, not a mock model. No desktop
computer actions are invoked. A replay uses simulated time and is not a live
latency benchmark.
