#!/usr/bin/env python3
"""Distribución por categoría y ponderación uniforme por workflow."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from analysis_utils import (
    PRINCIPAL, TOTAL_COST, apply_task_classification, is_true, ratio, read_csv, samples, workflow_key, write_csv,
)
from analysis_utils import summarize
from analyze_rq2 import composition


def analyze(rows, categories, out):
    totals = Counter(row["task_category"] for row in categories)
    doubtful = [row for row in categories if is_true(row["doubtful"])]
    doubtful_totals = Counter(row["task_category"] for row in doubtful)
    summary, workflows = [], []
    sample_rows = samples(rows)
    confirmed = [row for row in rows if not is_true(row["task_category_doubtful"])]
    if confirmed and doubtful:
        sample_rows["sin_dudosos"] = confirmed
    for sample, items in sample_rows.items():
        groups = defaultdict(list)
        for row in items:
            groups[row["task_category"]].append(row)
        for category in sorted(totals):
            subset = groups[category]
            by_workflow = defaultdict(list)
            for row in subset:
                by_workflow[workflow_key(row)].append(row)
            workflow_stats = []
            for (repo, path), runs in sorted(by_workflow.items()):
                costs = summarize([row[TOTAL_COST] for row in runs])
                comp = composition(runs)
                record = {
                    "sample": sample, "repo_full_name": repo, "workflow_path": path,
                    "workflow_name": runs[0]["workflow_name"], "task_category": category,
                    "task_category_doubtful": runs[0]["task_category_doubtful"],
                    "n_runs": len(runs), **costs,
                    **{key: comp[key] for key in ("actions_sum", "aic_sum", "pct_actions", "pct_aic")},
                }
                workflows.append(record)
                workflow_stats.append(costs)
            comp = composition(subset)
            stats = summarize([row[TOTAL_COST] for row in subset])
            duration = summarize([row.get("run_duration_ms_github") for row in subset])["median"]
            summary.append({
                "sample": sample, "category": category, "n_runs": len(subset),
                "n_workflows_sample": len(by_workflow), "n_workflows_total": totals[category],
                "n_workflows_doubtful": doubtful_totals[category],
                "n_repos": len({row["repo_full_name"] for row in subset}),
                "n_anomaly": sum(is_true(row["duration_anomaly"]) for row in subset),
                **stats,
                "pct_zero": ratio(100 * stats["n_zero"], stats["n"]),
                "mean_workflow_mean": summarize([row["mean"] for row in workflow_stats])["mean"],
                "median_workflow_median": summarize([row["median"] for row in workflow_stats])["median"],
                **{key: comp[key] for key in ("actions_sum", "aic_sum", "pct_actions", "pct_aic")},
                "median_duration_s": duration / 1000 if duration is not None else None,
                "median_requests": summarize([row.get("ai_request_count") for row in subset])["median"],
            })
    write_csv(out / "rq3_summary.csv", summary)
    write_csv(out / "rq3_by_workflow_samples.csv", workflows)
    write_csv(out / "rq3_by_workflow.csv", [
        {field: value for field, value in row.items() if field != "sample"}
        for row in workflows if row["sample"] == PRINCIPAL
    ])



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("analisis/output/analisis_consolidado.csv"))
    parser.add_argument("--categories", type=Path, default=Path("analisis/output/workflow_classification.csv"))
    parser.add_argument("--out", type=Path, default=Path("analisis/output"))
    args = parser.parse_args()
    categories = read_csv(args.categories)
    analyze(apply_task_classification(read_csv(args.runs), categories), categories, args.out)


if __name__ == "__main__":
    main()
