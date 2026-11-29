"""Pure metrics. Unknown ground truth and failed requests are not negatives."""
from statistics import mean, median


def ratio(n, d):
    return n / d if d else None


def detection_metrics(rows):
    """Rows require boolean truth and prediction; failed requests are separate."""
    valid = [r for r in rows if type(r.get("truth")) is bool
             and type(r.get("prediction")) is bool and r.get("error") is None]
    tp = sum(r["truth"] and r["prediction"] for r in valid)
    tn = sum(not r["truth"] and not r["prediction"] for r in valid)
    fp = sum(not r["truth"] and r["prediction"] for r in valid)
    fn = sum(r["truth"] and not r["prediction"] for r in valid)
    latencies = [r["latency_s"] for r in valid if r.get("latency_s") is not None]
    regions = [r["region_iou"] for r in valid if r.get("region_iou") is not None]
    expected_regions = sum(r.get("expected_region") is not None for r in valid)
    return {"trials": len(rows), "scored": len(valid), "unscored": len(rows)-len(valid),
            "failed_requests": sum(bool(r.get("error")) for r in rows),
            "uncertain_responses": sum(r.get("status") == "uncertain" for r in valid),
            "tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "accuracy": ratio(tp+tn, len(valid)), "precision": ratio(tp, tp+fp),
            "recall": ratio(tp, tp+fn), "f1": ratio(2*tp, 2*tp+fp+fn),
            "false_positive_rate": ratio(fp, fp+tn),
            "false_negative_rate": ratio(fn, fn+tp),
            "mean_request_latency_s": mean(latencies) if latencies else None,
            "median_request_latency_s": median(latencies) if latencies else None,
            "latency_sample_size": len(latencies),
            "localization_expected": expected_regions, "localization_scored": len(regions),
            "mean_region_iou": mean(regions) if regions else None,
            "median_region_iou": median(regions) if regions else None}


def iou(a, b):
    """Intersection over union for boxes in normalized 0..1000 coordinates."""
    if not a or not b:
        return None
    if any(len(box) != 4 or not (0 <= box[0] < box[2] <= 1000
                                 and 0 <= box[1] < box[3] <= 1000) for box in (a, b)):
        return None
    inter = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - inter
    return ratio(inter, union)


def episode_metrics(rows, episodes):
    """Replay timeline delay, not live end-to-end wall-clock latency."""
    delays = []
    for start, end in episodes:
        hits = [r["time_s"] for r in rows if start <= r["time_s"] < end
                and r.get("prediction") is True and not r.get("error")]
        if hits:
            delays.append(min(hits)-start)
    return {"episodes": len(episodes), "detected": len(delays),
            "missed": len(episodes)-len(delays),
            "mean_replay_detection_delay_s": mean(delays) if delays else None,
            "requests": len(rows), "failed_requests": sum(bool(r.get("error")) for r in rows)}


def consistency(rows):
    """Fraction of identical classifications over within-case trial pairs."""
    groups = {}
    for r in rows:
        if type(r.get("prediction")) is bool and not r.get("error"):
            groups.setdefault(r["case_id"], []).append(r["prediction"])
    pairs = matches = 0
    for values in groups.values():
        for i, a in enumerate(values):
            for b in values[i+1:]:
                pairs += 1
                matches += a == b
    return {"pairs": pairs, "agreement": ratio(matches, pairs)}
