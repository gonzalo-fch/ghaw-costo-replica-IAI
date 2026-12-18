#!/usr/bin/env python3
"""Composición acumulada e individual de Actions e inferencia."""

import argparse
import math
from collections import defaultdict
from pathlib import Path

from analysis_utils import (
    ACTIONS_COST, PRINCIPAL, TOTAL_COST, as_float, ratio, read_csv, samples, write_csv,
)
from analysis_utils import summarize


def composition(rows, total_field=TOTAL_COST):
    components = [
        tuple(as_float(row.get(field)) for field in (ACTIONS_COST, "aic_usd", total_field))
        for row in rows
    ]
    complete = [(a, i, t) for a, i, t in components if None not in (a, i, t)]
    actions = math.fsum(a for a, _, _ in complete) if complete else None
    ai = math.fsum(i for _, i, _ in complete) if complete else None
    total = math.fsum(t for _, _, t in complete) if complete else None
    shares = [100 * i / t for _, i, t in complete if t > 0]
    stats = summarize(shares)
    action_stats = summarize([100 * a / t for a, _, t in complete if t > 0])
    return {
        "n": len(rows), "n_complete": len(complete),
        "n_missing_actions": sum(a is None for a, _, _ in components),
        "n_missing_aic": sum(i is None for _, i, _ in components),
        "n_missing_total": sum(t is None for _, _, t in components),
        "actions_sum": actions, "aic_sum": ai, "total_sum": total,
        "pct_actions": ratio(100 * actions, total) if actions is not None else None,
        "pct_aic": ratio(100 * ai, total) if ai is not None else None,
        "zero_total": sum(t == 0 for _, _, t in complete),
        "zero_aic": sum(i == 0 for _, i, _ in complete),
        "zero_actions": sum(a == 0 for a, _, _ in complete),
        **{f"share_{key}": stats[key] for key in (
            "n", "min", "p10", "p25", "median", "p75", "p90", "p95", "p99", "max", "mean"
        )},
        "individual_actions_mean": action_stats["mean"],
        "individual_actions_median": action_stats["median"],
        "share_zero": shares.count(0),
        "share_0_50": sum(0 < x < 50 for x in shares),
        "share_50_90": sum(50 <= x < 90 for x in shares),
        "share_90_100": sum(90 <= x < 100 for x in shares),
        "share_100": sum(x >= 100 for x in shares),
    }


def analyze(rows, out):
    summary, individuals = [], []
    groups = {name: [] for name in ("repo", "workflow", "category")}
    for sample, items in samples(rows).items():
        summary.append({"sample": sample, **composition(items)})
        for row in items:
            actions, ai, total = (as_float(row[field]) for field in (ACTIONS_COST, "aic_usd", TOTAL_COST))
            if None not in (actions, ai, total) and total > 0:
                individuals.append({"sample": sample, "run_id": row["run_id"], "pct_aic": 100 * ai / total,
                                    "pct_actions": 100 * actions / total})
        for group, fields in (("repo", ("repo_full_name",)), ("workflow", ("repo_full_name", "workflow_path")),
                              ("category", ("task_category",))):
            buckets = defaultdict(list)
            for row in items:
                buckets[tuple(row[field] for field in fields)].append(row)
            for key, subset in buckets.items():
                labels = dict(zip(fields, key))
                if group == "workflow":
                    labels["workflow_name"] = subset[0]["workflow_name"]
                groups[group].append({"sample": sample, **labels, **composition(subset)})
    write_csv(out / "rq2_summary.csv", summary)
    write_csv(out / "rq2_individual.csv", individuals, ["sample", "run_id", "pct_aic", "pct_actions"])
    for name, items in groups.items():
        ordered = sorted(items, key=lambda row: (row["sample"], -(row["total_sum"] or 0)))
        write_csv(out / f"rq2_by_{name}_samples.csv", ordered)
        write_csv(out / f"rq2_by_{name}.csv", [
            {field: value for field, value in row.items() if field != "sample"}
            for row in ordered if row["sample"] == PRINCIPAL
        ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("analisis/output/analisis_consolidado.csv"))
    parser.add_argument("--out", type=Path, default=Path("analisis/output"))
    args = parser.parse_args()
    from analysis_utils import apply_task_classification
    from classify_workflows import MODULE, REGISTER

    rows = apply_task_classification(read_csv(args.runs), read_csv(MODULE / "output" / REGISTER))
    analyze(rows, args.out)


if __name__ == "__main__":
    main()
