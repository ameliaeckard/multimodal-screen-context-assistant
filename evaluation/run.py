"""Evaluate real, user-supplied screen evidence through the desktop model path.

Dry run by default; explicitly authorize media upload and a hard request cap.
No computer actions are executed by this module.
"""
from __future__ import annotations
import argparse
import csv
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import time

from evaluation.metrics import detection_metrics, episode_metrics, consistency, iou
from evaluation.metadata import collect_metadata


def load_manifest(path, experiment):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Manifest must be an object.")
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Supply a nonempty cases list with independently annotated ground truth.")
    seen = set()
    def image(name):
        if not isinstance(name, str) or not name:
            raise ValueError("Image paths must be nonempty relative strings.")
        p = (path.parent / name).resolve()
        if Path(name).is_absolute() or not p.is_relative_to(path.parent.resolve()):
            raise ValueError("Media must be contained in the manifest directory.")
        if not p.is_file() or p.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise ValueError("Missing or unsupported image: " + str(p))
        from PIL import Image
        with Image.open(p) as im:
            im.verify()
        return p
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("Each case must be an object.")
        ident = case.get("id")
        if not isinstance(ident, str) or not ident or ident in seen:
            raise ValueError("Case IDs must be unique nonempty strings.")
        seen.add(ident)
        if experiment == "sampling":
            frames = case["frames"]
            if not frames:
                raise ValueError("A replay needs frames.")
            previous = -1
            for frame in frames:
                t = frame["time_s"]
                if not isinstance(t, (int, float)) or not math.isfinite(t) or t < 0 or t <= previous:
                    raise ValueError("Frame times must strictly increase from zero.")
                previous = t
                frame["_path"] = image(frame["image"])
                if type(frame["issue"]) is not bool:
                    raise ValueError("Frame issue label must be boolean.")
            if frames[0]["time_s"] != 0:
                raise ValueError("First frame must have time_s=0.")
            duration = case["duration_s"]
            if not math.isfinite(duration) or duration <= previous:
                raise ValueError("Duration must exceed the final frame time.")
            last_end = 0
            for start, end in case["episodes"]:
                if not (last_end <= start < end <= duration):
                    raise ValueError("Episodes must be ordered, disjoint, and inside duration.")
                last_end = end
            for f in frames:
                if f["issue"] != any(a <= f["time_s"] < b for a,b in case["episodes"]):
                    raise ValueError("Frame labels disagree with annotated episodes.")
        else:
            case["_path"] = image(case["image"])
            if "issue" not in case or (case["issue"] is not None and type(case["issue"]) is not bool):
                raise ValueError("Issue label must be boolean or null for an ambiguous/unscored case.")
            if experiment in ("cursor", "memory") and not case.get("question"):
                raise ValueError("Paired question experiments require a question.")
            if experiment == "cursor":
                from PIL import Image
                with Image.open(case["_path"]) as im:
                    w, h = im.size
                x, y = case["pointer"]
                if not (0 <= x < w and 0 <= y < h):
                    raise ValueError("Pointer must be in screenshot pixels.")
            if case.get("region") is not None and (not isinstance(case["region"], list) or iou(case["region"], case["region"]) != 1):
                raise ValueError("Region must be a valid normalized 0..1000 rectangle.")
            if experiment == "memory" and not isinstance(case.get("history"), list):
                raise ValueError("Memory experiment requires prior observation list.")
    return cases


def png(path):
    from io import BytesIO
    from PIL import Image
    with Image.open(path) as im:
        buf = BytesIO()
        im.convert("RGB").save(buf, format="PNG")
        return buf.getvalue()


def replay_schedule(case, fps):
    """Sample latest available frame at each simulated tick; match watcher dedup."""
    from desktop import difference_score, RECHECK_UNCHANGED_SECONDS
    frames = case["frames"]
    cache = {}
    last_image, last_call, idx = None, -float("inf"), 0
    step = 0
    while (t := step / fps) < case["duration_s"]:
        while idx+1 < len(frames) and frames[idx+1]["time_s"] <= t:
            idx += 1
        if idx not in cache:
            cache = {idx: png(frames[idx]["_path"])}
        image = cache[idx]
        if difference_score(last_image, image) > 0.12 or t-last_call > RECHECK_UNCHANGED_SECONDS:
            yield t, image, any(a <= t < b for a,b in case["episodes"])
            last_image, last_call = image, t
        step += 1


def build_jobs(cases, experiment, models, repeats, rates):
    modes = {"detection": ("full",), "cursor": ("full", "pointer", "crop"),
             "memory": ("without", "with"), "sampling": tuple(rates)}[experiment]
    for case in cases:
        for model in models:
            for mode in modes:
                for repeat in range(1, repeats+1):
                    if experiment == "sampling":
                        for t, image, truth in replay_schedule(case, mode):
                            yield case, model, mode, repeat, t, image, truth
                    else:
                        yield case, model, mode, repeat, None, None, case["issue"]


class MeasuredClient:
    def __init__(self, client):
        from types import SimpleNamespace
        self.usage = None
        def create(**kwargs):
            response = client.chat.completions.create(**kwargs)
            usage = getattr(response, "usage", None)
            if usage:
                self.usage = {k: getattr(usage, k, None) for k in
                              ("prompt_tokens", "completion_tokens", "total_tokens")}
            return response
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


def execute_job(job, experiment, client):
    from desktop import ask_model
    case, model, mode, repeat, t, image, truth = job
    row = {"case_id": case["id"], "model": model, "mode": mode, "trial": repeat,
           "time_s": t, "truth": truth, "prediction": None, "error": None}
    try:
        image = image if image is not None else png(case["_path"])
        frames = [("full screen", image, "image/png")]
        pointer = None
        context = ""
        question = case.get("question", "") if experiment in ("cursor", "memory") else ""
        if experiment == "cursor" and mode != "full":
            pointer = tuple(case["pointer"])
            if mode == "crop":
                from PIL import Image
                from io import BytesIO
                from src.visual_focus import focused_capture
                with Image.open(BytesIO(image)) as im:
                    size = im.size
                crop, _ = focused_capture(image, pointer, size)
                frames.append(("cursor-focused region, preferred for the user request", crop, "image/png"))
        if experiment == "memory" and mode == "with":
            from src.context_memory import SessionMemory
            memory = SessionMemory()
            for event in case["history"]:
                memory.record(event)
                if event.get("user_question"):
                    memory.record_exchange(event["user_question"], event.get("assistant_answer", ""), observation=event.get("evidence", ""))
            if case.get("prior_goal"):
                memory.note_user_goal(case["prior_goal"])
            context = memory.context(question)
        measured = MeasuredClient(client)
        start = time.perf_counter()
        try:
            report = ask_model(frames, measured, model=model, context=context,
                               question=question, pointer=pointer)
        finally:
            row["latency_s"] = time.perf_counter()-start
            row["usage"] = measured.usage
        row.update(status=report["status"], prediction=report["status"] in ("issue", "possible"),
                   answer=report.get("reply") or report.get("explanation") or report.get("fix"),
                   evidence=report.get("evidence"), region=report.get("region"),
                   expected_region=case.get("region"))
        row["region_iou"] = iou(row["region"], row["expected_region"])
    except Exception as exc:
        # Avoid saving exception bodies that can contain credentials or media.
        row["error"] = type(exc).__name__
        row["prediction"] = None
    return row


def summarize(rows, cases, experiment):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["model"], row["mode"])].append(row)
    summary = []
    for (model, mode), group in groups.items():
        result = {"model": model, "mode": mode, "case_count": len({r["case_id"] for r in group}), **detection_metrics(group)}
        usages = [r["usage"] for r in group if r.get("usage")]
        tokens = [u["total_tokens"] for u in usages if isinstance(u.get("total_tokens"), int)]
        result["token_usage_reported_trials"] = len(tokens)
        result["total_tokens"] = sum(tokens) if tokens else None
        if experiment == "detection":
            result["consistency"] = consistency(group)
        if experiment == "sampling":
            episodes = {c["id"]: c["episodes"] for c in cases}
            runs = defaultdict(list)
            for r in group:
                runs[(r["case_id"], r["trial"])].append(r)
            result["replays"] = [{"case_id": cid, "trial": trial,
                                  **episode_metrics(rs, episodes[cid])}
                                 for (cid, trial), rs in runs.items()]
        summary.append(result)
    return summary


def write_csv(path, rows):
    fields = sorted({key for row in rows for key in row})
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
                             for key, value in row.items()})


def main(argv=None, *, client_factory=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--experiment", choices=["detection", "cursor", "memory", "sampling"], required=True)
    p.add_argument("--models", nargs="+", default=["gpt-4o"])
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--rates", nargs="+", type=float, default=[0.1, 0.2, 0.5, 1.0])
    p.add_argument("--max-calls", type=int, default=20)
    p.add_argument("--output", type=Path, default=Path("evaluation/results/run.json"))
    p.add_argument("--execute", action="store_true", help="Authorize the specified media uploads and paid API calls")
    args = p.parse_args(argv)
    if args.repeats < 1 or args.max_calls < 1 or any(not 0.1 <= r <= 1 for r in args.rates):
        p.error("Positive repeats and max-calls; sampling rates 0.1..1.0.")
    try:
        cases = load_manifest(args.manifest, args.experiment)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        p.error("Invalid manifest: " + str(exc))
    # Count without materializing every image in RAM.
    def jobs():
        return build_jobs(cases, args.experiment, args.models, args.repeats, args.rates)
    count = sum(1 for _ in jobs())
    print(json.dumps({"experiment": args.experiment, "planned_calls": count,
                      "max_calls": args.max_calls, "execute": args.execute}, indent=2))
    if not args.execute:
        return {"planned_calls": count, "execute": False}
    if count > args.max_calls:
        p.error("Plan exceeds cap; reduce cases/models/repeats or explicitly increase cap.")
    if not os.getenv("OPENAI_API_KEY"):
        p.error("Set OPENAI_API_KEY locally; never commit it.")
    if args.output.suffix.lower() != ".json":
        p.error("Output must use a .json extension.")
    journal = args.output.with_suffix(".jsonl")
    summary_csv = args.output.with_suffix(".summary.csv")
    trials_csv = args.output.with_suffix(".trials.csv")
    if any(path.exists() for path in (args.output, journal, summary_csv, trials_csv)):
        p.error("Output or companion file exists; choose a new filename to preserve prior runs.")
    if client_factory is None:
        from openai import OpenAI
        client = OpenAI(timeout=60, max_retries=0)
    else:
        client = client_factory()
    rows = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Append each completed trial to a separate journal for interruption recovery.
    with journal.open("x", encoding="utf-8") as f:
        for job in jobs():
            if len(rows) >= args.max_calls:
                raise RuntimeError("Request cap reached.")
            row = execute_job(job, args.experiment, client)
            rows.append(row)
            f.write(json.dumps(row) + "\n")
            f.flush()
    metadata = collect_metadata(args.manifest, experiment=args.experiment, models=args.models,
                                config={"repeats": args.repeats, "rates": args.rates, "max_calls": args.max_calls},
                                trials=len(rows), planned_calls=count, synthetic=client_factory is not None)
    result = {"metadata": metadata, "experiment": args.experiment, "models": args.models, "repeats": args.repeats,
              "rates": args.rates, "manifest": str(args.manifest), "planned_calls": count,
              "positive_statuses": ["issue", "possible"], "rows": rows,
              "summary": summarize(rows, cases, args.experiment)}
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    write_csv(summary_csv, result["summary"])
    write_csv(trials_csv, rows)
    print("Results saved to", args.output)
    return result


if __name__ == "__main__":
    main()
