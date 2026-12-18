#!/usr/bin/env python3
"""Magnitud, distribución y concentración del costo."""

import argparse
import math
import operator
from collections import Counter, defaultdict
from pathlib import Path

from analysis_utils import (
    PRINCIPAL, TOTAL_COST, as_float, is_true, ratio, read_csv, samples, summarize, workflow_key, write_csv,
)


def concentration(rows):
    valid = [(as_float(row.get(TOTAL_COST)), str(row["run_id"]), row) for row in rows]
    ranked = sorted(
        (item for item in valid if item[0] is not None),
        key=lambda item: (-item[0], item[1]),
    )
    total = math.fsum(item[0] for item in ranked)
    anomalous = [item[0] for item in ranked if is_true(item[2]["duration_anomaly"])]
    n = len(ranked)
    anomaly_sum = math.fsum(anomalous)
    result = {
        "n_anomaly": len(anomalous), "anomaly_sum": anomaly_sum,
        "anomaly_cost_share": ratio(anomaly_sum, total),
        "anomaly_run_share": ratio(len(anomalous), n),
    }
    for top in (1, 5, 10):
        count = (n * top + 99) // 100
        cost = math.fsum(item[0] for item in ranked[:count])
        result.update({f"top_{top}_n": count, f"top_{top}_sum": cost, f"top_{top}_share": ratio(cost, total)})
    return result


def ccdf(values):
    counts = Counter(values)
    total = counts.total()
    remaining = total
    for value, count in sorted(counts.items()):
        yield {"cost_usd": value, "count_at_cost": count, "n_ge": remaining, "n": total,
               "probability_ge": remaining / total}
        remaining -= count


def group_summary(rows, key_fields, value_field):
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row.get(field, "") for field in key_fields)
        groups[key].append(row.get(value_field))
    output = [dict(zip(key_fields, key)) | summarize(values) for key, values in groups.items()]
    return sorted(output, key=lambda item: (item["sum"] is None, -(item["sum"] or 0)))


def workflow_summary(rows, value_field):
    names = defaultdict(Counter)
    for row in rows:
        names[workflow_key(row)][row.get("workflow_name", "")] += 1
    return [
        {"workflow_name": names[workflow_key(row)].most_common(1)[0][0], **row}
        for row in group_summary(rows, ("repo_full_name", "workflow_path"), value_field)
    ]


def threshold_rows(values, conditions):
    total = math.fsum(values)
    for symbol, compare, threshold in conditions:
        matched = [value for value in values if compare(value, threshold)]
        cost = math.fsum(matched)
        yield {"operator": symbol, "cost_usd": threshold, "n": len(matched),
               "pct": ratio(100 * len(matched), len(values)), "sum_usd": cost,
               "pct_total_cost": ratio(100 * cost, total)}


def analyze(rows, out, *, sensitivity=False):
    summaries, curves, lorenz, workflows, repos, equal = [], [], [], [], [], []
    for sample, items in (samples(rows) if sensitivity else {PRINCIPAL: rows}).items():
        values = [value for row in items if (value := as_float(row[TOTAL_COST])) is not None]
        by_workflow = workflow_summary(items, TOTAL_COST)
        total = math.fsum(values)
        selected = {row["repo_full_name"]: row for row in by_workflow}
        by_repo = [
            {**row, "workflow_name": selected[row["repo_full_name"]]["workflow_name"],
             "workflow_path": selected[row["repo_full_name"]]["workflow_path"],
             "pct_sample_cost": ratio(100 * row["sum"], total)}
            for row in group_summary(items, ("repo_full_name",), TOTAL_COST)
        ]
        workflows.extend({"sample": sample, **row} for row in by_workflow)
        repos.extend({"sample": sample, **row} for row in by_repo)
        summaries.append({
            "sample": sample, "metric": TOTAL_COST, **summarize(values),
            "n_workflows": len(by_workflow), "n_repos": len(by_repo), **concentration(items),
            "pct_zero": ratio(100 * values.count(0), len(values)),
        })
        if sample == PRINCIPAL:
            points = list(ccdf(values))
            if points and points[0]["cost_usd"] > 0:
                points.insert(0, {"cost_usd": 0, "count_at_cost": 0, "n_ge": len(values),
                                  "n": len(values), "probability_ge": 1})
            curves = [
                {"sample": sample, **row, "pct_ge": 100 * row["probability_ge"],
                 "pct_gt": 100 * (row["n_ge"] - row["count_at_cost"]) / row["n"]}
                for row in points
            ]
            repo_values = [row["sum"] for row in by_repo]
            repo_summary = summarize(repo_values)
            write_csv(out / "rq1_repo_summary.csv", [repo_summary])
            run_conditions = [("=", operator.eq, 0), ("<=", operator.le, .10),
                              ("<=", operator.le, 1), (">", operator.gt, 100),
                              (">=", operator.ge, .10), (">=", operator.ge, 1),
                              (">=", operator.ge, 100)]
            write_csv(out / "rq1_cost_thresholds.csv", list(threshold_rows(values, run_conditions)))
            repo_conditions = [("<=", operator.le, 10), (">", operator.gt, 100)]
            write_csv(out / "rq1_repo_thresholds.csv", list(threshold_rows(repo_values, repo_conditions)))
            bounds = (0, 1, 10, 100)
            bins = [{"lower_exclusive_usd": lo, "upper_inclusive_usd": hi,
                     "n_repos": sum(lo < value <= hi for value in repo_values)}
                    for lo, hi in zip(bounds, bounds[1:])]
            write_csv(out / "rq1_repo_intervals.csv", [
                {"lower_exclusive_usd": None, "upper_inclusive_usd": 0, "n_repos": repo_values.count(0)},
                *bins, {"lower_exclusive_usd": bounds[-1], "upper_inclusive_usd": None,
                        "n_repos": sum(value > bounds[-1] for value in repo_values)},
            ])
            concentration_rows = []
            for top in (1, 2, 5, 10):
                leading = by_repo[:top]
                cost = math.fsum(row["sum"] for row in leading)
                concentration_rows.append({"top": top, "n_repos": len(leading), "sum_usd": cost,
                                           "pct_total_cost": ratio(100 * cost, total),
                                           "repos": "|".join(row["repo_full_name"] for row in leading)})
            write_csv(out / "rq1_repo_concentration.csv", concentration_rows)
        cumulative = 0
        if total:
            lorenz.append({"sample": sample, "share_runs": 0, "share_cost": 0})
            for index, value in enumerate(sorted(values), 1):
                cumulative += value
                lorenz.append({"sample": sample, "share_runs": index / len(values),
                               "share_cost": 1 if index == len(values) else cumulative / total})
        for metric in ("mean", "median"):
            equal.append({"sample": sample, "workflow_metric": metric,
                          **summarize([row[metric] for row in by_workflow])})
    write_csv(out / "rq1_summary.csv", summaries)
    write_csv(out / "rq1_ccdf.csv", curves, ["sample", "cost_usd", "count_at_cost", "n_ge", "n", "probability_ge", "pct_ge", "pct_gt"])
    write_csv(out / "rq1_lorenz.csv", lorenz, ["sample", "share_runs", "share_cost"])
    for suffix, grouped in (("workflow", workflows), ("repo", repos)):
        write_csv(out / f"rq1_by_{suffix}_samples.csv", grouped)
        write_csv(out / f"rq1_by_{suffix}.csv", [
            {field: value for field, value in row.items() if field != "sample"}
            for row in grouped if row["sample"] == PRINCIPAL
        ])
    write_csv(out / "rq1_equal_workflow.csv", equal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("analisis/output/analisis_consolidado.csv"))
    parser.add_argument("--out", type=Path, default=Path("analisis/output"))
    parser.add_argument("--sensitivity", action="store_true")
    args = parser.parse_args()
    analyze(read_csv(args.runs), args.out, sensitivity=args.sensitivity)


if __name__ == "__main__":
    main()
