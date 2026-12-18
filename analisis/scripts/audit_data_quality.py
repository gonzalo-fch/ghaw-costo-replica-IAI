#!/usr/bin/env python3
"""Auditorías descriptivas y cobertura del snapshot de replicación."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from math import fsum

from analysis_utils import (
    ACTIONS_COST, DURATION_THRESHOLD, TOKEN_FIELDS, TOTAL_COST, as_float, is_true,
    ratio, workflow_key, write_csv,
)
from build_consolidated_csv import historical_sample


def coverage_rows(index, principal, all_runs):
    selected = [row for row in index if is_true(row["selected"])]
    with_runs = [row for row in selected if int(row["runs_in_window"] or 0) > 0]
    universe = {row["repo_full_name"] for row in index}
    anomalies = [row for row in principal if is_true(row["duration_anomaly"])]
    indicators = {
        "Repositorios GHAW-H": len(universe),
        "Workflows identificados en GHAW-H": len(index),
        "Repositorios con workflow seleccionado": len({row["repo_full_name"] for row in selected}),
        "Repositorios sin workflow seleccionado": len(universe - {row["repo_full_name"] for row in selected}),
        "Workflows seleccionados sin runs": len(selected) - len(with_runs),
        "Repositorios con runs según índice": len({row["repo_full_name"] for row in with_runs}),
        "Runs registrados en índice": sum(int(row["runs_in_window"]) for row in with_runs),
        "Runs consolidados únicos": len(all_runs) if all_runs is not None else None,
        "Runs con AIC nulo en consolidado": sum(as_float(row["aic"]) is None for row in all_runs)
            if all_runs is not None else None,
        "Runs en la muestra principal": len(principal),
        "Repositorios en la muestra principal": len({row["repo_full_name"] for row in principal}),
        "Workflows en la muestra principal": len({workflow_key(row) for row in principal}),
        "Marca histórica de duración en principal": len(anomalies),
        "Runs en sensibilidad": len(principal) - len(anomalies),
    }
    return [{"indicator": label, "n": n} for label, n in indicators.items()]


def markdown(path, headings, rows):
    def cell(value):
        return str(value if value is not None and value != "" else "—").replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(headings) + " |", "| " + " | ".join("---" for _ in headings) + " |"]
    lines.extend("| " + " | ".join(map(cell, row)) + " |" for row in rows)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def audit_aic(rows, out):
    records = []
    groups = Counter()
    for row in rows:
        aic = as_float(row["aic"])
        evidence = any((as_float(row[field]) or 0) > 0 for field in TOKEN_FIELDS)
        state = row.get("aic_status") or ("zero_with_usage" if aic == 0 and evidence else (
            "zero_recorded" if aic == 0 else "positive_recorded"
        ))
        agent = row["agent_ran"]
        model = row["ai_models"]
        review = "pending_primary_evidence" if aic is None or aic == 0 else "recorded_positive"
        result = {
            **{field: row[field] for field in ("repo_full_name", "workflow_path", "run_id", "run_attempt",
               "conclusion", "agent_ran", "aic", "aic_usd", "aic_from_records", "ai_provenance",
               "ai_models", *TOKEN_FIELDS)},
            "aic_status": state, "usage_observed": evidence,
            "model_observed": bool(model), "review": review,
            "primary_run_summary": "not_in_snapshot", "primary_token_usage": "not_in_snapshot",
            "model_price_available": None, "other_agentic_components": None,
        }
        records.append(result)
        groups[state, agent, bool(model), evidence] += 1
    summary = [
        {"aic_status": state, "agent_ran": ran, "model_observed": model,
         "usage_observed": evidence, "n": n}
        for (state, ran, model, evidence), n in sorted(groups.items(), key=lambda item: str(item[0]))
    ]
    write_csv(out / "audit_aic.csv", records)
    write_csv(out / "audit_aic_summary.csv", summary)
    markdown(out / "audit_aic.md", list(summary[0]), (row.values() for row in summary))


def elapsed_seconds(start, end):
    if not start or not end:
        return None
    try:
        elapsed = (datetime.fromisoformat(end.replace("Z", "+00:00"))
                   - datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds()
    except (TypeError, ValueError):
        return None
    return elapsed if elapsed >= 0 else None


DURATION_JOB_FIELDS = (
    "run_id", "run_attempt", "job_id", "job_name", "status", "conclusion", "started_at",
    "completed_at", "duration_seconds", "timestamp_interval_seconds", "runner_name",
    "runner_labels_raw", "runner_sku", "rate_usd_per_min", "ceil_minutes",
    ACTIONS_COST, "job_interval_over_6h", "billable_by_os_json",
)


def duration_jobs(records):
    rows = []
    for run_id, attempt, record in records:
        billable = record.get("billable_by_os")
        for job in record["jobs"]:
            interval = elapsed_seconds(job.get("started_at"), job.get("completed_at"))
            rows.append({
                **{field: job.get(field) for field in DURATION_JOB_FIELDS},
                "run_id": run_id, "run_attempt": attempt,
                "timestamp_interval_seconds": interval,
                "job_interval_over_6h": interval > DURATION_THRESHOLD if interval is not None else None,
                "billable_by_os_json": json.dumps(billable, sort_keys=True) if billable is not None else None,
            })
    return rows


def audit_duration(rows, jobs_by_run, out, job_rows=None):
    if jobs_by_run is not None:
        job_rows = duration_jobs([
            (str(row["run_id"]), row["run_attempt"], jobs_by_run[str(row["run_id"])])
            for row in rows if str(row["run_id"]) in jobs_by_run
        ])
    have_jobs = job_rows is not None
    grouped = defaultdict(list)
    for job in job_rows or []:
        grouped[str(job["run_id"])].append(job)
    findings = []
    for row in rows:
        run_id = str(row["run_id"])
        historical = is_true(row["duration_anomaly"])
        if not historical and run_id not in grouped:
            continue
        jobs = grouped[run_id]
        durations = [value for job in jobs if (value := as_float(job["timestamp_interval_seconds"])) is not None]
        max_job = max(durations, default=None)
        findings.append({
            **{field: row[field] for field in ("repo_full_name", "workflow_path", "run_id", "run_attempt",
               "conclusion", "run_started_at", "updated_at", "run_duration_ms_github", "actions_vm_seconds",
               "actions_ceil_minutes", ACTIONS_COST, TOTAL_COST, "aic", "aic_usd", "ai_models", *TOKEN_FIELDS)},
            "duration_anomaly": historical,
            "jobs_with_observed_interval": len(durations) if have_jobs else None,
            "max_job_interval_s": max_job,
            "jobs_interval_over_6h": sum(value > DURATION_THRESHOLD for value in durations)
                if durations else None,
            "job_interval_flag": max_job > DURATION_THRESHOLD if max_job is not None else None,
            "run_start_to_update_s": elapsed_seconds(row["run_started_at"], row["updated_at"]),
            "approval_wait_s": None, "effective_execution_s": None,
            "approval_evidence": "not_in_snapshot",
            "job_evidence": "derived_jobs" if jobs else "unavailable",
        })
    write_csv(out / "audit_duration_jobs.csv", job_rows or [], DURATION_JOB_FIELDS)
    write_csv(out / "audit_duration_anomalies.csv", findings)
    principal = historical_sample(rows)
    marked = [row for row in principal if is_true(row["duration_anomaly"])]
    amount = fsum(as_float(row[TOTAL_COST]) for row in marked if as_float(row[TOTAL_COST]) is not None)
    total = fsum(as_float(row[TOTAL_COST]) for row in principal if as_float(row[TOTAL_COST]) is not None)
    summary = [
        {"indicator": "Runs con marca histórica (principal)", "value": len(marked), "unit": "runs"},
        {"indicator": "Runs con intervalo individual > 6 h", "value":
         sum(is_true(row["job_interval_flag"]) for row in findings) if have_jobs else None, "unit": "runs"},
        {"indicator": "Runs auditados sin intervalo individual observable", "value":
         sum(row["max_job_interval_s"] is None for row in findings), "unit": "runs"},
        {"indicator": "Costo registrado con marca histórica (principal)", "value": amount, "unit": "USD"},
        {"indicator": "Participación en el costo registrado (principal)", "value": ratio(100 * amount, total),
         "unit": "%"},
    ]
    write_csv(out / "audit_duration_summary.csv", summary)
    markdown(out / "audit_duration_anomalies.md", list(summary[0]), (row.values() for row in summary))
