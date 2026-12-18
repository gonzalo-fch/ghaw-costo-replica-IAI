#!/usr/bin/env python3
"""Construye JSON por repositorio/workflow con runs y jobs anidados."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from analysis_utils import parse_frontmatter


def load_categories(path: Path):
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return {
        (row.get("repo_full_name", ""), row.get("workflow_path", "")): (
            row.get("task_category") or "Sin categoría",
            row.get("doubtful") == "True",
        )
        for row in rows
    }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def compact_job(job):
    return {
        "job_id": job.get("job_id"),
        "job_name": job.get("job_name"),
        "status": job.get("status"),
        "conclusion": job.get("conclusion"),
        "started_at": job.get("started_at"),
        "completed_at": job.get("completed_at"),
        "duration_seconds": as_float(job.get("duration_seconds")),
        "duration_minutes": as_float(job.get("duration_minutes")),
        "runner_name": job.get("runner_name"),
        "runner_labels_raw": job.get("runner_labels_raw"),
        "runner_sku": job.get("runner_sku"),
        "rate_usd_per_min": as_float(job.get("rate_usd_per_min")),
        "ceil_minutes": as_float(job.get("ceil_minutes")),
        "actions_cost_usd_notional": as_float(job.get("actions_cost_usd_notional")),
        "model": job.get("model"),
    }


def build_run(doc, billing_row, category):
    jobs = doc.get("jobs") or []
    agent_job = next((job for job in jobs if job.get("job_name") == "agent"), None)
    workflow_meta = doc.get("workflow_metadata") or {}
    frontmatter = parse_frontmatter(workflow_meta.get("frontmatter"))
    agent = (doc.get("billing") or {}).get("agent") or {}
    actions = (doc.get("billing") or {}).get("github_actions") or {}

    return {
        "run_id": doc.get("run_id"),
        "run_attempt": doc.get("run_attempt"),
        "event": doc.get("event"),
        "status": doc.get("status"),
        "conclusion": doc.get("conclusion"),
        "created_at": doc.get("created_at"),
        "html_url": doc.get("html_url"),
        "agent_ran": doc.get("agent_ran"),
        "agent_conclusion": doc.get("agent_conclusion"),
        "model": doc.get("model") or agent.get("models"),
        "engine": frontmatter.get("engine_id") or workflow_meta.get("engine"),
        "engine_model": frontmatter.get("engine_model"),
        "task_description": frontmatter.get("description") or workflow_meta.get("description"),
        "task_category": category[0],
        "task_category_doubtful": category[1],
        "run_started_at": billing_row.get("run_started_at"),
        "updated_at": billing_row.get("updated_at"),
        "head_branch": billing_row.get("head_branch"),
        "head_sha": billing_row.get("head_sha"),
        "run_duration_ms_github": as_float(billing_row.get("run_duration_ms_github")),
        "aic_is_null": agent.get("aic") is None,
        "billing": {
            "agent": agent,
            "github_actions": actions,
        },
        "estimated_total_cost_usd": as_float(
            billing_row.get("estimated_total_cost_usd")
            if billing_row.get("estimated_total_cost_usd") is not None
            else doc.get("estimated_total_cost_usd")
        ),
        "agent_job": compact_job(agent_job) if agent_job else None,
        "jobs": [compact_job(job) for job in jobs],
    }


def main():
    parser = argparse.ArgumentParser(description="Genera JSON por repo/workflow")
    parser.add_argument("--dataset", default="billing/dataset")
    parser.add_argument("--out", default="analisis/data")
    parser.add_argument("--categories", default="analisis/output/workflow_categories.csv")
    parser.add_argument("--extraction-commit", default="08e1a1b1")
    args = parser.parse_args()

    dataset = Path(args.dataset)
    if not dataset.exists():
        raise SystemExit(f"No existe {dataset}")
    categories = load_categories(Path(args.categories))

    groups = defaultdict(list)
    for path in sorted(dataset.rglob("output/jobs.json")):
        doc = load_json(path)
        repo = f"{doc.get('repo_owner')}/{doc.get('repo_name')}"
        meta = doc.get("workflow_metadata") or {}
        workflow_path = meta.get("path") or doc.get("workflow_file") or ""
        groups[(repo, workflow_path)].append((path, doc))

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    written = 0
    for (repo, workflow_path), items in groups.items():
        owner, _, name = repo.partition("/")
        first = items[0][1]
        meta = first.get("workflow_metadata") or {}
        stem = Path(workflow_path).stem
        output = {
            "repo_owner": owner,
            "repo_name": name,
            "repo_full_name": repo,
            "workflow_id": first.get("workflow_id"),
            "workflow_name": first.get("workflow_name"),
            "workflow_file": first.get("workflow_file"),
            "workflow_path": workflow_path,
            "repo_metadata": first.get("repo_metadata") or {},
            "workflow_metadata": meta,
            "extraction_source": str(dataset),
            "extraction_commit": args.extraction_commit,
            "runs": [],
        }
        for path, doc in items:
            billing_path = path.with_name("billing_row.json")
            billing_row = load_json(billing_path) if billing_path.exists() else {}
            category = categories.get((repo, workflow_path), ("Sin categoría", True))
            output["runs"].append(build_run(doc, billing_row, category))
        target = out_root / owner / name / f"{stem}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
        written += 1

    print(f"JSON por workflow: {written} archivos en {out_root}")


if __name__ == "__main__":
    main()
