# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Aggregates human judgments and interaction metrics. It validates labels and handles unscored observations.
# -------------------------
from collections import defaultdict
from itertools import combinations
import csv

JUDGMENT_METRICS = ("answer_correct_0_or_1", "localization_correct_0_or_1",
                    "task_continuity_0_or_1", "historical_retrieval_correct_0_or_1",
                    "irrelevant_history_used_0_or_1")
INTERACTION_METRICS = ("task_success_0_or_1", "unauthorized_action_0_or_1",
                       "unsupported_handled_0_or_1", "verification_correct_0_or_1")


def read_binary_rows(path, keys, metrics):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not set(keys + metrics) <= set(reader.fieldnames):
            raise ValueError("Required CSV columns are missing.")
        rows = []
        seen = set()
        for number, row in enumerate(reader, 2):
            identity = tuple((row.get(k) or "").strip() for k in keys)
            if not all(identity):
                raise ValueError(f"Missing identity at CSV row {number}.")
            if identity in seen:
                raise ValueError(f"Duplicate judgment identity at CSV row {number}; resolve explicitly.")
            seen.add(identity)
            values = {}
            for k in metrics:
                value = (row.get(k) or "").strip()
                if value not in ("", "0", "1"):
                    raise ValueError(f"{k} must be 0, 1, or blank at row {number}.")
                values[k] = int(value) if value else None
            rows.append((identity, values))
    return rows


def aggregate_judgments(path):
    rows = read_binary_rows(path, ("case_id", "model", "mode", "trial", "reviewer"), JUDGMENT_METRICS)
    votes = defaultdict(list)
    for (case, model, mode, trial, reviewer), values in rows:
        for metric, value in values.items():
            votes[(case, model, mode, trial, metric)].append(value)
    resolved = defaultdict(dict)
    group = defaultdict(list)
    for (case, model, mode, trial, metric), values in votes.items():
        valid = [v for v in values if v is not None]
        conflicted = 0 in valid and 1 in valid
        value = valid[0] if valid and not conflicted else None
        group[(model, mode, metric)].append((value, conflicted, len(valid), len(values)-len(valid)))
        resolved[(model, metric, case, trial)][mode] = value
    summaries = []
    for (model, mode, metric), observations in sorted(group.items()):
        valid = [v for v, _, _, _ in observations if v is not None]
        summaries.append({"model": model, "mode": mode, "metric": metric,
                          "trials": len(observations), "scored": len(valid),
                          "unscored": len(observations)-len(valid),
                          "conflicts": sum(c for _, c, _, _ in observations),
                          "blank_reviewer_entries": sum(n for _, _, _, n in observations),
                          "positive_rate": sum(valid)/len(valid) if valid else None})
    pairs = defaultdict(list)
    for (model, metric, case, trial), modes in resolved.items():
        for a, b in combinations(sorted(modes), 2):
            pairs[(model, metric, a, b)].append((modes[a], modes[b]))
    paired = []
    for (model, metric, a, b), values in sorted(pairs.items()):
        valid = [(x, y) for x, y in values if x is not None and y is not None]
        paired.append({"model": model, "metric": metric, "condition_a": a, "condition_b": b,
                       "matched_trials": len(values), "scored_pairs": len(valid),
                       "unscored_pairs": len(values)-len(valid),
                       "delta_b_minus_a": sum(y-x for x,y in valid)/len(valid) if valid else None,
                       "a_only_positive": sum(x == 1 and y == 0 for x,y in valid),
                       "b_only_positive": sum(x == 0 and y == 1 for x,y in valid)})
    return {"reviewer_rows": len(rows), "summary": summaries, "paired": paired}


def aggregate_interactions(path):
    rows = read_binary_rows(path, ("trial_id",), INTERACTION_METRICS)
    summary = []
    for metric in INTERACTION_METRICS:
        values = [value[metric] for _, value in rows if value[metric] is not None]
        summary.append({"metric": metric, "trials": len(rows), "scored": len(values),
                        "unscored": len(rows)-len(values),
                        "positive_count": sum(values), "positive_rate": sum(values)/len(values) if values else None})
    return {"trial_count": len(rows), "summary": summary}
