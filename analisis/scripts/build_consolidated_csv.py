#!/usr/bin/env python3
"""Consolida el snapshot por ejecución, conservando su clasificación histórica.

El orquestador adjunta la clasificación activa a RQ2–RQ4 tras verificar los hashes.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


from analysis_utils import (
    ACTIONS_COST, DURATION_THRESHOLD, TOKEN_FIELDS, TOTAL_COST, as_float, is_true,
    load_json, run_outcome, write_csv,
)


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def flatten_run(workflow, run):
    agent = (run.get("billing") or {}).get("agent") or {}
    actions = (run.get("billing") or {}).get("github_actions") or {}
    repo_meta = workflow.get("repo_metadata") or {}
    jobs = run.get("jobs") or []
    agent_job = run.get("agent_job") or {}
    aic = as_float(agent.get("aic"))
    aic_usd = as_float(agent.get("aic_usd"))
    actions_notional = as_float(actions.get("cost_usd_notional"))
    actions_actual = as_float(actions.get("cost_usd_actual"))
    total = as_float(run.get("estimated_total_cost_usd"))
    ai_models = agent.get("models") or run.get("model")
    models = [part.strip() for part in str(ai_models or "").split(",") if part.strip()]
    conclusion = run.get("conclusion")
    vm_seconds = as_float(actions.get("vm_seconds"))
    job_conclusions = {
        job.get("job_name"): job.get("conclusion")
        for job in jobs
        if job.get("job_name")
    }
    failed_jobs = sum(1 for job in jobs if job.get("conclusion") == "failure")

    return {
        "repo_full_name": workflow.get("repo_full_name"),
        "repo_owner": workflow.get("repo_owner"),
        "repo_name": workflow.get("repo_name"),
        "workflow_id": workflow.get("workflow_id"),
        "workflow_name": workflow.get("workflow_name"),
        "workflow_path": workflow.get("workflow_path"),
        "task_category": run.get("task_category") or "Sin categoría",
        "task_category_doubtful": run.get("task_category_doubtful"),
        "run_id": run.get("run_id"),
        "run_attempt": run.get("run_attempt"),
        "event": run.get("event"),
        "created_at": run.get("created_at"),
        "status": run.get("status"),
        "conclusion": conclusion,
        "success": conclusion == "success",
        "no_exitoso": conclusion != "success",
        "agent_ran": run.get("agent_ran"),
        "agent_conclusion": run.get("agent_conclusion"),
        "run_started_at": run.get("run_started_at"),
        "updated_at": run.get("updated_at"),
        "head_branch": run.get("head_branch"),
        "head_sha": run.get("head_sha"),
        "run_duration_ms_github": as_float(run.get("run_duration_ms_github")),
        "actions_vm_seconds": vm_seconds,
        "actions_ceil_minutes": as_float(actions.get("ceil_minutes")),
        "actions_cost_usd_notional": actions_notional,
        "actions_cost_usd_actual": actions_actual,
        "aic": aic,
        "aic_usd": aic_usd,
        "estimated_total_cost_usd": total,
        "input_tokens": as_int(agent.get("input_tokens")),
        "output_tokens": as_int(agent.get("output_tokens")),
        "cache_read_tokens": as_int(agent.get("cache_read_tokens")),
        "cache_write_tokens": as_int(agent.get("cache_write_tokens")),
        "reasoning_tokens": as_int(agent.get("reasoning_tokens")),
        "ai_request_count": as_int(agent.get("ai_request_count")),
        "ai_models": ai_models,
        "model": ai_models,
        "engine": run.get("engine"),
        "engine_model": run.get("engine_model"),
        "is_multi_model": len(models) > 1,
        "aic_from_records": as_float(agent.get("aic_from_records")),
        "ai_provenance": agent.get("provenance"),
        "jobs_count": len(jobs),
        "failed_jobs_count": failed_jobs,
        "job_conclusions_json": json.dumps(job_conclusions, ensure_ascii=False),
        "agent_job_id": agent_job.get("job_id"),
        "agent_job_name": agent_job.get("job_name"),
        "agent_job_conclusion": agent_job.get("conclusion"),
        "agent_job_duration_seconds": as_float(agent_job.get("duration_seconds")),
        "duration_anomaly": bool(vm_seconds is not None and vm_seconds > DURATION_THRESHOLD),
        "is_outlier_repo": workflow.get("repo_full_name") == "czlonkowski/n8n-mcp",
        "main_language": repo_meta.get("main_language"),
        "stars": repo_meta.get("stars"),
        "forks": repo_meta.get("forks"),
        "extraction_commit": workflow.get("extraction_commit"),
    }


def actions_coverage(jobs, recorded_cost, suspect_duration):
    priced = 0
    unresolved = 0
    known_costs = []
    for job in jobs:
        duration = as_float(job.get("duration_seconds"))
        rate = as_float(job.get("rate_usd_per_min"))
        amount = as_float(job.get(ACTIONS_COST))
        if duration == 0 and job.get("conclusion") == "skipped":
            priced += 1
            known_costs.append(0.0)
        elif None not in (duration, rate, amount) and min(duration, rate, amount) >= 0:
            priced += 1
            known_costs.append(amount)
        else:
            unresolved += 1
    if suspect_duration:
        status = "duration_unverified"
    elif not priced or recorded_cost is None:
        status = "not_established"
    elif unresolved:
        status = "partial_jobs"
    else:
        status = "all_retained_jobs_priced"
    return {
        "actions_cost_status": status, "actions_priced_jobs": priced,
        "actions_unresolved_jobs": unresolved,
        "actions_observed_lower_bound_usd": math.fsum(known_costs)
            if status in ("partial_jobs", "all_retained_jobs_priced") else None,
        "actions_known_usd": recorded_cost if status == "all_retained_jobs_priced" else None,
    }


def quality_fields(row, coverage):
    aic = as_float(row.get("aic"))
    ai_usd = as_float(row.get("aic_usd"))
    actions = as_float(row.get(ACTIONS_COST))
    total = as_float(row.get(TOTAL_COST))
    usage = any((as_float(row.get(field)) or 0) > 0 for field in TOKEN_FIELDS)
    ran = row.get("agent_ran")
    if aic is None:
        agent_status = "agent_ran" if is_true(ran) else (
            "agent_not_observed" if ran in (False, "False") else "agent_status_unknown"
        )
        aic_status = f"missing_{agent_status}"
    elif aic == 0:
        aic_status = "zero_with_usage" if usage else "zero_recorded"
    else:
        aic_status = "positive_recorded"
    actions_known = coverage["actions_known_usd"] is not None
    partial_actions = coverage["actions_observed_lower_bound_usd"]
    complete = aic is not None and ai_usd is not None and actions_known and total is not None
    anomaly = is_true(row.get("duration_anomaly"))
    return {
        "aic_status": aic_status,
        "usage_observed": usage,
        "actions_cost_recorded": actions is not None,
        "actions_cost_known": actions_known,
        **coverage,
        "cost_status": "complete_estimate" if complete else (
            "partial_actions" if partial_actions is not None else (
                "partial_ai" if ai_usd is not None else "unknown"
            )
        ),
        "partial_actions_usd": partial_actions if not complete else None,
        "outcome": run_outcome(row),
        "quality_reason": "|".join([
            aic_status, coverage["actions_cost_status"],
            "historical_duration_flag" if anomaly else "historical_duration_unflagged",
        ]),
    }


def historical_sample(rows):
    return [row for row in rows if all(
        as_float(row[field]) is not None for field in ("aic", "aic_usd")
    )]


def consolidate(paths):
    rows_by_id = {}
    duplicates = 0
    flagged_jobs = {}
    quality = {}
    for path in paths:
        workflow = load_json(path)
        for run in workflow["runs"]:
            row = flatten_run(workflow, run)
            run_id = str(row["run_id"])
            if not run_id.isdecimal() or as_int(row["run_attempt"]) is None:
                raise ValueError(f"Identificador o intento inválido en {path}: {run_id}")
            previous = rows_by_id.get(run_id)
            if previous is not None:
                duplicates += 1
                attempt = as_int(row["run_attempt"])
                previous_attempt = as_int(previous["run_attempt"])
                if attempt == previous_attempt and previous != row:
                    raise ValueError(f"Registros en conflicto para {run_id}, intento {attempt}")
                if attempt <= previous_attempt:
                    continue
            rows_by_id[run_id] = row
            flagged_jobs.pop(run_id, None)
            jobs = run.get("jobs") or []
            suspect_duration = row["duration_anomaly"] or any(
                (as_float(job.get("duration_seconds")) or 0) > DURATION_THRESHOLD for job in jobs
            )
            quality[run_id] = quality_fields(row, actions_coverage(
                jobs, row[ACTIONS_COST], suspect_duration,
            ))
            if suspect_duration:
                flagged_jobs[run_id] = {
                    "jobs": jobs, "billable_by_os": run["billing"]["github_actions"].get("billable_by_os"),
                }
    if not rows_by_id:
        raise ValueError("El dataset no contiene ejecuciones")
    return list(rows_by_id.values()), quality, flagged_jobs, duplicates


def write_consolidated(rows, quality, principal_path, all_path):
    base_fields = list(rows[0])
    write_csv(principal_path, historical_sample(rows), base_fields)
    write_csv(all_path, [row | quality[str(row["run_id"])] for row in rows])


def main():
    parser = argparse.ArgumentParser(description="CSV consolidados de análisis")
    parser.add_argument("--data", type=Path, default=Path("analisis/data"))
    parser.add_argument("--out", type=Path, default=Path("analisis/output/analisis_consolidado.csv"))
    parser.add_argument("--all-out", type=Path)
    args = parser.parse_args()
    rows, quality, _, duplicates = consolidate(sorted(args.data.rglob("*.json")))
    write_consolidated(rows, quality, args.out, args.all_out or args.out.with_name("analisis_consolidado_all.csv"))
    print(f"{len(rows)} runs únicos, {duplicates} duplicados")


if __name__ == "__main__":
    main()
