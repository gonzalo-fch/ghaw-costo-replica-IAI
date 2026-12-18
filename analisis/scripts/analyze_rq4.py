#!/usr/bin/env python3
"""Calcula asociaciones entre características observables y costo para RQ4."""

from __future__ import annotations

import argparse
import math
import statistics
from collections import defaultdict
from pathlib import Path

from analysis_utils import ACTIONS_COST, PRINCIPAL, SENSITIVITY, TOTAL_COST, as_float, read_csv, samples, write_csv
from analysis_utils import summarize


NUMERIC_PREDICTORS = [
    "run_duration_ms_github",
    "actions_vm_seconds",
    "jobs_count",
    "failed_jobs_count",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "reasoning_tokens",
    "ai_request_count",
]

CATEGORICAL_PREDICTORS = [
    "ai_models",
    "engine",
    "engine_model",
    "conclusion",
    "event",
    "task_category",
    "main_language",
    "is_multi_model",
]


def rank(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position
        while end + 1 < len(order) and values[order[end + 1]] == values[order[position]]:
            end += 1
        average = (position + end) / 2.0 + 1.0
        for index in range(position, end + 1):
            ranks[order[index]] = average
        position = end + 1
    return ranks


def spearman(rows, predictor, outcome=TOTAL_COST):
    pairs = []
    for row in rows:
        x = as_float(row.get(predictor))
        y = as_float(row.get(outcome))
        if x is not None and y is not None:
            pairs.append((x, y))
    if len(pairs) < 3:
        return {"n": len(pairs), "rho": None}
    xs = [pair[0] for pair in pairs]
    ys = [pair[1] for pair in pairs]
    rx = rank(xs)
    ry = rank(ys)
    mean_x = statistics.mean(rx)
    mean_y = statistics.mean(ry)
    cov = sum((rx[i] - mean_x) * (ry[i] - mean_y) for i in range(len(pairs)))
    var_x = sum((value - mean_x) ** 2 for value in rx)
    var_y = sum((value - mean_y) ** 2 for value in ry)
    if var_x == 0 or var_y == 0:
        return {"n": len(pairs), "rho": None}
    rho = cov / math.sqrt(var_x * var_y)
    return {"n": len(pairs), "rho": max(-1.0, min(1.0, rho))}


def analyze(rows, out):
    numeric, groups = [], []
    cost_fields = (TOTAL_COST, "aic_usd", ACTIONS_COST)
    for sample, items in samples(rows).items():
        for predictor in NUMERIC_PREDICTORS:
            dist = summarize([row.get(predictor) for row in items])
            for outcome in cost_fields:
                corr = spearman(items, predictor, outcome)
                numeric.append({
                    "sample": sample, "predictor": predictor, "outcome": outcome,
                    **dist, "n": corr["n"], "rho": corr["rho"],
                })
        for variable in CATEGORICAL_PREDICTORS:
            grouped = defaultdict(list)
            for row in items:
                grouped[row.get(variable) or "(sin dato)"].append(row)
            for value, subset in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])):
                groups.append({"sample": sample, "variable": variable, "group": value,
                               **summarize([row[TOTAL_COST] for row in subset])})
    write_csv(out / "rq4_correlations.csv", numeric)
    for sample, name in ((PRINCIPAL, "rq4_numeric"), (SENSITIVITY, "rq4_spearman_sin_outliers")):
        write_csv(out / f"{name}.csv", [
            {key: value for key, value in row.items() if key not in ("sample", "outcome")}
            for row in numeric if row["sample"] == sample and row["outcome"] == TOTAL_COST
        ])
    write_csv(out / "rq4_groups_samples.csv", groups)
    write_csv(out / "rq4_groups.csv", [
        {key: value for key, value in row.items() if key != "sample"}
        for row in groups if row["sample"] == PRINCIPAL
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
