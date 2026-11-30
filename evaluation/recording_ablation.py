"""Paired recording ablation using the production window/report pipeline.

Dry-run probes local files only. Execution requires explicit consent and a
global request cap; keep all media and raw reports in ignored directories.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace

from evaluation.metadata import collect_metadata
from evaluation.metrics import detection_metrics
from src import agent
from src.pipeline import align_segments, probe_duration

CONDITIONS = ("video", "audio", "combined", "single")
DEFAULT_CONDITIONS = CONDITIONS[:3]


def isolate(bundle, condition):
    """Build a fresh allowlisted bundle; never copy summaries, report or hints."""
    if condition not in CONDITIONS:
        raise ValueError("Unknown modality")
    frames = list(bundle["frames"]) if condition != "audio" else []
    if condition == "single":
        frames = frames[:1]
    speech = condition in ("audio", "combined")
    transcript = list(bundle["transcript"]) if speech else []
    result = {
        "duration": bundle["duration"], "segment_seconds": bundle["segment_seconds"],
        "frames": frames, "transcript": transcript,
        "untimed_transcript": bundle.get("untimed_transcript", "") if speech else "",
    }
    result["windows"] = align_segments(result["duration"], frames, transcript,
                                      result["segment_seconds"])
    return result


class CappedClient:
    """Count attempted model/transcription calls, including failures."""
    def __init__(self, client, cap):
        self.cap = cap
        self.calls = 0
        self.tokens = 0
        self.usage_calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(
            create=self._wrap(client.chat.completions.create)))
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(
            create=self._wrap(client.audio.transcriptions.create)))

    def _wrap(self, create):
        def call(**kwargs):
            if self.calls >= self.cap:
                raise RuntimeError("Request cap reached")
            self.calls += 1
            result = create(**kwargs)
            total = getattr(getattr(result, "usage", None), "total_tokens", None)
            if isinstance(total, int):
                self.tokens += total
                self.usage_calls += 1
            return result
        return call


def load_cases(manifest):
    raw = json.loads(manifest.read_text(encoding="utf-8"))
    if not raw.get("dataset_id") or not isinstance(raw.get("cases"), list) or not raw["cases"]:
        raise ValueError("Provide a dataset_id and nonempty cases")
    cases = []
    ids = set()
    for case in raw["cases"]:
        case_id = case["id"]
        if not isinstance(case_id, str) or not case_id or case_id in ids:
            raise ValueError("Case IDs must be unique nonempty strings")
        if case.get("consent") is not True or type(case.get("error_present")) is not bool:
            raise ValueError("Each case requires explicit consent and an independent boolean error label")
        path = (manifest.parent / case["recording"]).resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        ids.add(case_id)
        cases.append((case, path))
    return cases


def prediction(report):
    value = report.get("error_present")
    if type(value) is not bool or report.get("error_category") == "unknown":
        return None
    return value


def run_case(case, path, client, *, model, conditions, config):
    rows = []
    preparation_calls = client.calls
    started = time.perf_counter()
    try:
        with tempfile.TemporaryDirectory(prefix="iris-ablation-") as directory:
            bundle = agent.preprocess(path, directory, **config)
            if not bundle["frames"] or not bundle["audio_present"]:
                raise ValueError("Paired comparison requires video frames and audio")
            agent.transcribe(bundle, client)
            if not bundle["transcript"] and not bundle.get("untimed_transcript"):
                raise ValueError("Paired comparison requires usable speech")
            shared = {"preprocessing_and_transcription_s": time.perf_counter()-started,
                      "transcription_requests": client.calls-preparation_calls,
                      "transcription_timing": bundle.get("transcription_timing")}
            for condition in conditions:
                before = (client.calls, client.tokens, client.usage_calls)
                start = time.perf_counter()
                row = {"case_id": case["id"], "condition": condition,
                       "truth": case["error_present"], "prediction": None,
                       "error": None, "report": None}
                try:
                    evidence = isolate(bundle, condition)
                    report = agent.analyze(evidence, client, model=model)
                    row.update(report=report, prediction=prediction(report))
                except Exception as exc:
                    row["error"] = type(exc).__name__
                usage = client.usage_calls-before[2]
                row.update(latency_s=time.perf_counter()-start,
                           requests=client.calls-before[0],
                           tokens=client.tokens-before[1] if usage else None,
                           usage_calls=usage)
                rows.append(row)
            return rows, shared
    except Exception as exc:
        # Keep all conditions paired and explicitly unscored when shared setup fails.
        shared = {"error": type(exc).__name__, "transcription_requests": client.calls-preparation_calls,
                  "preprocessing_and_transcription_s": time.perf_counter()-started}
        return [{"case_id": case["id"], "condition": condition,
                 "truth": case["error_present"], "prediction": None,
                 "report": None, "error": "shared_preparation_failed", "requests": 0,
                 "latency_s": None, "tokens": None} for condition in conditions], shared


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--model", default="gpt-4o")
    parser.add_argument("--include-single", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    conditions = CONDITIONS if args.include_single else DEFAULT_CONDITIONS
    config = dict(fps=0.5, max_frames=24, hash_threshold=2, max_width=1280,
                  segment_seconds=30)
    cases = load_cases(args.manifest)
    # Upper bound: one shared transcription, at most one call per temporal
    # window plus final synthesis for each condition (single: one window).
    planned = 0
    for _, path in cases:
        duration = probe_duration(path)
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("Recording duration must be positive and finite")
        windows = math.ceil(duration / config["segment_seconds"])
        planned += 1 + 3 * (windows + 1) + (2 if args.include_single else 0)
    print(json.dumps({"cases": len(cases), "conditions": conditions,
                      "upper_bound_requests": planned, "execute": args.execute}))
    if not args.execute:
        return
    if args.max_calls is None or args.max_calls < planned or args.output is None:
        parser.error("Execution requires --output and --max-calls at least the printed upper bound")
    if args.output.exists():
        parser.error("Output already exists; use a fresh path")
    metadata = collect_metadata(args.manifest, experiment="recording_ablation",
        models=[args.model], config={**config, "conditions": conditions,
        "max_calls": args.max_calls}, trials=len(cases)*len(conditions), planned_calls=planned)
    client = CappedClient(agent.client_from_key(), args.max_calls)
    rows, preparation = [], {}
    for case, path in cases:
        trial_rows, shared = run_case(case, path, client, model=args.model,
                                      conditions=conditions, config=config)
        rows.extend(trial_rows)
        preparation[case["id"]] = shared
    summary = {c: detection_metrics([r for r in rows if r["condition"] == c])
               for c in conditions}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump({"metadata": metadata, "trials": rows, "shared_preparation": preparation,
                   "summary": summary, "requests": client.calls,
                   "reported_tokens": client.tokens if client.usage_calls else None,
                   "usage_calls": client.usage_calls}, out, indent=2)


if __name__ == "__main__":
    main()
