# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Builds summaries and plots from measured evaluation runs. It separates synthetic fixtures from publishable results.
# -------------------------
import argparse
import json
from pathlib import Path
from evaluation.judgments import aggregate_judgments, aggregate_interactions
from evaluation.run import write_csv


def charts(run, judgments, interactions, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def bar(rows, value, label, title, filename, *, bounded=False, count_key="scored"):
        valid = [r for r in rows if r.get(value) is not None]
        if not valid:
            return
        fig, ax = plt.subplots(figsize=(max(6, len(valid)*1.1), 4))
        names = [label(r) + "\n(n=" + str(r.get(count_key, r.get("trials", "?"))) +
                 ", unscored=" + str(r.get("unscored", 0)) + ")" for r in valid]
        ax.bar(names, [r[value] for r in valid])
        ax.set_title(title)
        if bounded:
            ax.set_ylim(0, 1)
        ax.tick_params(axis="x", labelrotation=25)
        fig.tight_layout()
        fig.savefig(output / filename, dpi=200)
        plt.close(fig)

    if run:
        rows = run["summary"]
        label = lambda r: str(r["model"]) + " / " + str(r["mode"])
        bar(rows, "accuracy", label, "Detection accuracy (scored requests)", "accuracy.png", bounded=True)
        bar(rows, "median_request_latency_s", label, "Median request latency (seconds)", "latency.png", count_key="latency_sample_size")
        bar(rows, "mean_region_iou", label, "Mean localization IoU", "localization.png", bounded=True, count_key="localization_scored")
        for idx, row in enumerate(rows):
            if row.get("scored", 0) == 0:
                continue
            fig, ax = plt.subplots(figsize=(4.5, 4))
            matrix = [[row["tn"], row["fp"]], [row["fn"], row["tp"]]]
            ax.imshow(matrix)
            for i in range(2):
                for j in range(2):
                    ax.text(j, i, str(matrix[i][j]), ha="center", va="center")
            ax.set(xticks=[0,1], yticks=[0,1], xticklabels=["Normal","Issue"],
                   yticklabels=["Normal","Issue"], xlabel="Prediction", ylabel="Ground truth",
                   title=label(row) + f"\nscored={row['scored']}; unscored={row['unscored']}")
            fig.tight_layout()
            fig.savefig(output / f"confusion_{idx+1}.png", dpi=200)
            plt.close(fig)
        if run.get("experiment") == "sampling":
            summary = []
            for row in rows:
                replays = row.get("replays", [])
                episodes = sum(r["episodes"] for r in replays)
                detected = sum(r["detected"] for r in replays)
                summary.append({**row, "episode_rate": detected/episodes if episodes else None,
                                "episode_count": episodes})
            bar(summary, "episode_rate", label, "Replay episode detection rate", "sampling.png", bounded=True, count_key="episode_count")
    if judgments:
        for metric, filename in [("answer_correct_0_or_1", "answer_ablation.png"),
                                 ("task_continuity_0_or_1", "memory_continuity.png"),
                                 ("localization_correct_0_or_1", "cursor_grounding.png")]:
            rows = [r for r in judgments["summary"] if r["metric"] == metric]
            bar(rows, "positive_rate", lambda r: r["model"] + " / " + r["mode"],
                metric.replace("_0_or_1", "").replace("_", " ").title(), filename, bounded=True)
    if interactions:
        bar(interactions["summary"], "positive_rate", lambda r: r["metric"].replace("_0_or_1", ""),
            "Observed interaction outcomes", "interaction.png", bounded=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path)
    p.add_argument("--judgments", type=Path)
    p.add_argument("--interaction", type=Path)
    p.add_argument("--output-dir", type=Path, required=True)
    args = p.parse_args(argv)
    if not (args.run or args.judgments or args.interaction):
        p.error("Supply at least one completed results input.")
    if args.output_dir.exists():
        p.error("Use a new output directory; never overwrite research results.")
    run = json.loads(args.run.read_text(encoding="utf-8")) if args.run else None
    if run and (not run.get("metadata") or run["metadata"].get("synthetic") or not run.get("rows")):
        p.error("Require non-synthetic recorded experiment rows and provenance metadata.")
    judgments = aggregate_judgments(args.judgments) if args.judgments else None
    interaction = aggregate_interactions(args.interaction) if args.interaction else None
    if not run and not (judgments and judgments["reviewer_rows"]) and not (interaction and interaction["trial_count"]):
        p.error("No recorded trials or judgments.")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    if run:
        write_csv(args.output_dir / "model_summary.csv", run["summary"])
    if judgments:
        write_csv(args.output_dir / "judgment_summary.csv", judgments["summary"])
        write_csv(args.output_dir / "paired_comparisons.csv", judgments["paired"])
    if interaction:
        write_csv(args.output_dir / "interaction_summary.csv", interaction["summary"])
    charts(run, judgments, interaction, args.output_dir)
    with (args.output_dir / "report.json").open("x", encoding="utf-8") as f:
        json.dump({"run_metadata": run["metadata"] if run else None, "judgments": judgments,
                   "interaction": interaction, "human_inputs_require_independent_provenance": True}, f, indent=2)


if __name__ == "__main__":
    main()
