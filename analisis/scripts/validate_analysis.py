"""Validaciones de consistencia y regresión del paquete."""

from collections import Counter
import json
from math import fsum, isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis_utils import (
    ACTIONS_COST, DURATION_THRESHOLD, PRINCIPAL, SENSITIVITY, TOTAL_COST, USD_TOLERANCE, as_float,
    apply_task_classification, is_true, read_csv, samples, summarize, workflow_key,
)
from analyze_rq1 import ccdf
from build_consolidated_csv import historical_sample
from generate_paper_tables import generate as generate_tables
from plot_support import PNG_DPI


def close(a, b):
    return isclose(a, b, abs_tol=USD_TOLERANCE, rel_tol=0)


def validate(principal, all_runs, index, historical, categories, stage, questions, baselines, rq1_sensitivity):
    validations = []
    out = stage / "output"
    def record(name, passed, detail=""):
        status = "skipped" if passed is None else ("passed" if passed else "failed")
        validations.append({"check": name, "status": status, "detail": detail})

    runs = all_runs if all_runs is not None else principal
    record("run_id_unique", len(runs) == len({row["run_id"] for row in runs}))
    record("extraction_commit", all(row["extraction_commit"] == "08e1a1b1" for row in runs))
    record("finite_nonnegative_costs", all(
        row[field] == "" or (as_float(row[field]) is not None and float(row[field]) >= 0)
        for row in runs for field in ("aic", "aic_usd", ACTIONS_COST, TOTAL_COST)
    ))
    record("historical_anomaly_formula", all(
        (float(row["actions_vm_seconds"]) > DURATION_THRESHOLD if row["actions_vm_seconds"] else False)
        == is_true(row["duration_anomaly"]) for row in runs
    ))
    record("cost_components", all(
        close(float(row[TOTAL_COST]), float(row[ACTIONS_COST]) + float(row["aic_usd"])) for row in principal
    ), f"tolerancia absoluta {USD_TOLERANCE} USD por run")
    record("unknown_inference_preserved", all(
        row["aic"] or (not row["aic_usd"] and not row[TOTAL_COST]) for row in runs
    ))
    selected = [row for row in index if is_true(row["selected"])]
    selected_repos = {row["repo_full_name"] for row in selected}
    universe = {row["repo_full_name"] for row in index}
    nonempty = [row for row in selected if int(row["runs_in_window"]) > 0]
    record("coverage_partition", len(selected) == len(selected_repos) and (
        len(nonempty) + (len(selected) - len(nonempty)) + len(universe - selected_repos) == len(universe)
    ))
    record("all_count_and_workflow_counts", None if all_runs is None else
           Counter(workflow_key(row) for row in runs) ==
           {workflow_key(row): int(row["runs_in_window"]) for row in nonempty})
    record("principal_from_all", None if all_runs is None else (
        [run["run_id"] for run in historical_sample(all_runs)] == [run["run_id"] for run in principal]
        and len(principal) + sum(not row["aic"] for row in all_runs) == len(all_runs)
    ))
    record("known_actions_requires_priced_job_evidence", None if all_runs is None else all(
        (not row["actions_known_usd"] and not is_true(row["actions_cost_known"]))
        or (is_true(row["actions_cost_known"]) and row["actions_known_usd"] != "" and
            row["actions_cost_status"] == "all_retained_jobs_priced" and int(row["actions_priced_jobs"]) > 0
            and int(row["actions_unresolved_jobs"]) == 0)
        for row in all_runs
    ))
    expected_categories = {workflow_key(row): (row["task_category"], row["doubtful"]) for row in historical}
    record("frozen_categories_match_runs", all(
        expected_categories.get(workflow_key(row)) == (row["task_category"], row["task_category_doubtful"])
        for row in runs
    ))
    record("active_classification_coverage", len(categories) == len(nonempty) and
           {workflow_key(row) for row in categories} == {workflow_key(row) for row in nonempty}
           and all(row["task_category"] and row["status"] for row in categories))
    recorded_sample = {workflow_key(row) for row in categories if row["in_analytical_sample"]}
    record("classification_sample_membership", recorded_sample == {workflow_key(row) for row in principal})
    classified = apply_task_classification(principal, categories)
    category_runs = Counter(row["task_category"] for row in classified)
    category_workflows = Counter((row["task_category"], workflow_key(row)) for row in classified)
    record("unique_category_per_execution", sum(category_runs.values()) ==
           len({row["run_id"] for row in classified}) == len(classified))
    aic_rows = read_csv(out / "audit_aic.csv")
    aic_groups = read_csv(out / "audit_aic_summary.csv")
    record("aic_audit_partitions", len(aic_rows) == len(runs) == sum(int(row["n"]) for row in aic_groups))
    duration_jobs = read_csv(out / "audit_duration_jobs.csv")
    duration_runs = read_csv(out / "audit_duration_anomalies.csv")
    flagged_jobs = {row["run_id"] for row in duration_jobs if is_true(row["job_interval_over_6h"])}
    record("duration_jobs_reconcile", None if not duration_jobs else
           flagged_jobs == {row["run_id"] for row in duration_runs if is_true(row["job_interval_flag"])})
    selected_samples = samples(principal)
    record("sensitivity_partition", len(principal) == len(selected_samples[SENSITIVITY]) +
           sum(is_true(row["duration_anomaly"]) for row in principal))

    for sample, items in selected_samples.items():
        suffix = f"/{sample}"
        costs = [float(row[TOTAL_COST]) for row in items]
        total = fsum(costs)
        if 1 in questions and sample == PRINCIPAL:
            rows = read_csv(out / "rq1_ccdf.csv")
            expected = list(ccdf(costs))
            record("ccdf_frequencies", len(rows) == len(expected) and all(
                row["sample"] == PRINCIPAL and int(row["n"]) == len(costs)
                and float(row["cost_usd"]) == point["cost_usd"]
                and int(row["n_ge"]) == sum(value >= float(row["cost_usd"]) for value in costs)
                and close(float(row["probability_ge"]), int(row["n_ge"]) / len(costs))
                and close(float(row["pct_gt"]), 100 * sum(value > float(row["cost_usd"])
                                                          for value in costs) / len(costs))
                and close(float(row["pct_ge"]), 100 * int(row["n_ge"]) / len(costs))
                and int(row["count_at_cost"]) == point["count_at_cost"]
                for row, point in zip(rows, expected)
            ))
            record("ccdf_endpoints", float(rows[0]["cost_usd"]) == 0 and float(rows[0]["pct_ge"]) == 100
                   and close(float(rows[0]["pct_gt"]), 100 * (len(costs) - costs.count(0)) / len(costs))
                   and float(rows[-1]["cost_usd"]) == max(costs) and float(rows[-1]["pct_gt"]) == 0)
            record("ccdf_maximum_in_png", png_points_include(stage / "figuras/rq1/ccdf.png", max(costs)))
            repos = read_csv(out / "rq1_by_repo.csv")
            record("repo_cost_and_counts_reconcile", close(fsum(float(row["sum"]) for row in repos), total)
                   and sum(int(row["n"]) for row in repos) == len(items)
                   and len(repos) == len({row["repo_full_name"] for row in items}))
            record("repo_interval_partition", sum(int(row["n_repos"]) for row in
                                                  read_csv(out / "rq1_repo_intervals.csv")) == len(repos))
        if 2 in questions:
            row = next(row for row in read_csv(out / "rq2_summary.csv") if row["sample"] == sample)
            record("composition_percent_total" + suffix, close(
                float(row["pct_aic"]) + float(row["pct_actions"]), 100,
            ) and close(float(row["total_sum"]), total) and
                int(row["share_n"]) == sum(value > 0 for value in costs))
        if 3 in questions:
            rows = [row for row in read_csv(out / "rq3_summary.csv") if row["sample"] == sample]
            record("categories_reconcile" + suffix, close(fsum(float(row["sum"]) for row in rows if row["sum"]), total)
                   and sum(int(row["n_runs"]) for row in rows) == len(items))
            if sample == PRINCIPAL:
                record("rq3_category_coverage", all(
                    int(row["n_runs"]) == category_runs[row["category"]]
                    and int(row["n_workflows_sample"]) == sum(key[0] == row["category"] for key in category_workflows)
                    for row in rows
                ) and sum(int(row["n_workflows_sample"]) for row in rows) == len(recorded_sample))
                record("category_boxplot_maximum", png_points_include(
                    stage / "figuras/rq3/boxplot_categoria.png", max(costs)))
                table = read_csv(out / "rq3_table.csv")[-1]
                global_stats = summarize(costs)
                record("rq3_total_from_all_runs", int(table["n_runs"]) == len(costs)
                       and int(table["n_workflows"]) == len(recorded_sample)
                       and close(float(table["mean_usd"]), global_stats["mean"])
                       and close(float(table["median_usd"]), global_stats["median"]))
        if 5 in questions:
            rows = [row for row in read_csv(out / "rq5_by_conclusion.csv") if row["sample"] == sample]
            summary = next(row for row in read_csv(out / "rq5_summary.csv") if row["sample"] == sample)
            record("conclusions_reconcile" + suffix, close(fsum(float(row["cost_sum"]) for row in rows), total)
                   and sum(int(row["n"]) for row in rows) == len(items)
                   and sum(int(summary[f"n_{key}"]) for key in ("success", "non_success", "unknown")) == len(items))

    evidence = read_csv(out / "evidence_index.csv")
    record("stable_artifact_ids", len(evidence) == len({row["artifact_id"] for row in evidence}))
    record("artifact_sources_and_files", all(
        (stage / name).is_file()
        for row in evidence for field in ("artifacts", "source_csv") for name in row[field].split("|")
    ))
    record("figure_metadata", all(
        png_metadata_valid(stage / row["artifacts"].split("|")[0], Path(row["artifacts"].split("|")[0]).stem)
        for row in evidence if row["kind"] == "figure"
    ))
    for row in evidence:
        if row["artifact_id"] in {"fig:ccdf", "fig:comp", "fig:tarea"}:
            from PIL import Image

            with Image.open(stage / row["artifacts"]) as image:
                record("paper_figure_layout/" + row["artifact_id"], image.info.get("TextLayout") == "validated")
    record("article_table_labels", all(
        rf"\label{{{row['artifact_id']}}}" in
        (stage / next(path for path in row["artifacts"].split("|") if path.endswith(".tex"))).read_text(encoding="utf-8")
        for row in evidence if row["artifact_id"] in {"tab:rq1", "tab:tarea"}
    ))
    # Re-render from the CSV in a second directory and require the two formats to agree byte for byte.
    with TemporaryDirectory() as location:
        regenerated = Path(location)
        tables = generate_tables(out, regenerated, questions)
        record("tables_match_csv", all(
            path.read_bytes() == (stage / "tablas" / path.name).read_bytes()
            for _, path, *_ in tables
        ))
    for baseline in baselines:
        file = baseline["file"]
        selector = baseline["where"]
        name = f"regression/{file}/" + "/".join(selector.values())
        if (not (out / file).exists() or (all_runs is None and baseline.get("all_runs"))
                or (file == "rq1_summary.csv" and selector.get("sample") == SENSITIVITY and not rq1_sensitivity)):
            record(name, None, "fuera del alcance de esta ejecución")
            continue
        if baseline.get("historical_categories"):
            items = selected_samples[selector["sample"]]
            values = [row[TOTAL_COST] for row in items if row["task_category"] == selector["category"]]
            stats = summarize(values)
            candidates = [{"n_runs": stats["n"], **stats}]
            name = name.replace("regression/", "regression/historical_categories/")
        else:
            candidates = [row for row in read_csv(out / file) if all(row[key] == value for key, value in selector.items())]
        mismatches = []
        if len(candidates) == 1:
            for field, expected in baseline["values"].items():
                observed = candidates[0][field]
                if isinstance(expected, str) and observed:
                    digits = len(expected.partition(".")[2])
                    observed = f"{float(observed):.{digits}f}"
                if str(expected) != str(observed):
                    mismatches.append(f"{field} esperado={expected} obtenido={observed}")
        else:
            mismatches.append(f"{len(candidates)} filas para el selector")
        record(name, not mismatches, ", ".join(mismatches))
    return validations


def png_points_include(path, value):
    from PIL import Image

    with Image.open(path) as image:
        return value in json.loads(image.info.get("MarkedValuesUSD", "[]"))


def png_metadata_valid(path, title):
    from PIL import Image

    with Image.open(path) as image:
        image.verify()
        dpi = image.info.get("dpi", ())
        return (path.suffix == ".png" and image.format == "PNG" and image.info.get("Title") == title
                and len(dpi) == 2 and all(abs(value - PNG_DPI) < 0.02 for value in dpi))
