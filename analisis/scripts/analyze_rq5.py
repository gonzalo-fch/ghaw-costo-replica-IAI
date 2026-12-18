#!/usr/bin/env python3
"""Costo acumulado por resultado y conclusión de ejecución."""

import argparse
import math
from collections import defaultdict
from pathlib import Path

from analysis_utils import ACTIONS_COST, TOTAL_COST, as_float, ratio, read_csv, run_outcome, samples, write_csv
from analysis_utils import summarize


def cost_rows(rows, field):
    items = []
    for row in rows:
        cost = as_float(row.get(field))
        if cost is None:
            continue
        outcome = run_outcome(row)
        failed_jobs = as_float(row.get("failed_jobs_count"))
        items.append({
            "cost": cost, "outcome": outcome,
            "conclusion": row.get("conclusion") if outcome != "unknown" else "(desconocida)",
            "partial_failure": outcome == "success" and failed_jobs is not None and failed_jobs > 0,
        })
    return items


def outcome_summary(items):
    costs = [item["cost"] for item in items]
    total = math.fsum(costs)
    result = {"n": len(items), "total_cost": total if items else None}
    for outcome in ("success", "non_success", "unknown"):
        group = [item["cost"] for item in items if item["outcome"] == outcome]
        cost = math.fsum(group)
        result.update({
            f"n_{outcome}": len(group), f"{outcome}_cost": cost if items else None,
            f"pct_{outcome}_cost": ratio(100 * cost, total),
            f"pct_{outcome}_runs": ratio(100 * len(group), len(items)),
        })
    partial = [item["cost"] for item in items if item["partial_failure"]]
    result.update(n_partial_failure=len(partial), partial_cost=math.fsum(partial) if items else None,
                  pct_partial_total=ratio(100 * math.fsum(partial), total),
                  pct_partial_success=ratio(100 * math.fsum(partial), result["success_cost"]))
    return result


def analyze(rows, out, all_runs=None):
    summary, conclusions = [], []
    selected = [(name, items, TOTAL_COST) for name, items in samples(rows).items()]
    if all_runs is not None:
        selected.extend([
            ("actions_conocido_todos", all_runs, "actions_known_usd"),
            ("actions_registrado_todos", all_runs, ACTIONS_COST),
        ])
    for name, rows_in_sample, field in selected:
        items = cost_rows(rows_in_sample, field)
        metadata = {"sample": name, "cost_field": field}
        metrics = outcome_summary(items)
        summary.append({**metadata, **metrics, "n_missing_cost": len(rows_in_sample) - len(items)})
        buckets = defaultdict(list)
        for item in items:
            buckets[item["conclusion"]].append(item["cost"])
        for conclusion, costs in sorted(buckets.items(), key=lambda item: -math.fsum(item[1])):
            stats = summarize(costs)
            conclusions.append({
                **metadata, "conclusion": conclusion, **stats, "cost_sum": stats["sum"],
                "pct_total": ratio(100 * stats["sum"], metrics["total_cost"]),
            })
    write_csv(out / "rq5_summary.csv", summary)
    write_csv(out / "rq5_by_conclusion.csv", conclusions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("analisis/output/analisis_consolidado.csv"))
    parser.add_argument("--all-runs", type=Path)
    parser.add_argument("--out", type=Path, default=Path("analisis/output"))
    args = parser.parse_args()
    analyze(read_csv(args.runs), args.out, read_csv(args.all_runs) if args.all_runs else None)


if __name__ == "__main__":
    main()
