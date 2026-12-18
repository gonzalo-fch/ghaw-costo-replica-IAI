#!/usr/bin/env python3
"""Publica las decisiones de clasificación revisadas sobre GHAW-H v0.1.2."""

import argparse
from collections import Counter
from pathlib import Path

from analysis_utils import is_true, read_csv, workflow_key, write_csv

MODULE = Path(__file__).resolve().parents[1]
DECISIONS = MODULE / "clasificacion/decisiones.csv"
TAXONOMY = MODULE / "clasificacion/taxonomia.csv"
HISTORICAL = MODULE / "output/workflow_categories.csv"
REGISTER = "workflow_classification.csv"


def classify(index, historical, decisions, taxonomy, principal, out):
    selected = {workflow_key(row): row for row in index
                if is_true(row["selected"]) and int(row["runs_in_window"]) > 0}
    reviewed = {workflow_key(row): row for row in decisions}
    old = {workflow_key(row): row for row in historical}
    labels = {row["category_id"]: row["name"] for row in taxonomy}
    included = {workflow_key(row) for row in principal}
    if (len(reviewed) != len(decisions) or reviewed.keys() != selected.keys()
            or old.keys() != selected.keys() or not included <= reviewed.keys()
            or len(labels) != len(taxonomy) or len(set(labels.values())) != len(labels)):
        raise ValueError("El registro de clasificación no coincide con los workflows seleccionados")
    records = []
    for key, decision in reviewed.items():
        source = selected[key]
        status = decision["status"]
        category = decision["category_id"]
        if (decision["source_markdown_file_snapshot_id"] != source["source_markdown_file_snapshot_id"]
                or category not in labels or status not in {"clasificada", "dudosa", "insuficiente"}
                or (category == "insuf") != (status == "insuficiente")
                or (not decision["purpose"]) != (status == "insuficiente")
                or not decision["justification"]):
            raise ValueError(f"Decisión inválida para {key}")
        records.append({
            "repo_full_name": key[0], "workflow_name": source["workflow_name"], "workflow_path": key[1],
            "historical_category": old[key]["task_category"],
            "task_category": labels[category], "doubtful": status != "clasificada",
            "in_analytical_sample": key in included,
            **{field: decision[field] for field in ("category_id", "purpose", "justification", "status",
                                                     "evidence_limit", "markdown_sha256")},
            "evidence_source": "GHAW-H v0.1.2: source_markdown_file_snapshot.content e índice histórico",
            "source_markdown_file_snapshot_id": source["source_markdown_file_snapshot_id"],
            "historical_description": source["task_description"], "safe_outputs": source["safe_outputs"],
        })
    write_csv(out / REGISTER, records)
    write_csv(out / "workflow_categories_doubtful.csv", [row for row in records if row["doubtful"]],
              list(records[0]))
    catalog = []
    for definition in taxonomy:
        members = [row for row in records if row["category_id"] == definition["category_id"]]
        catalog.append({**definition, "n_identified": len(members),
                        "n_analytical": sum(row["in_analytical_sample"] for row in members),
                        "examples": " | ".join(f"{row['repo_full_name']} · {row['workflow_name']}"
                                               for row in members[:3])})
    write_csv(out / "workflow_category_catalog.csv", catalog)
    transitions = Counter((row["historical_category"], row["task_category"], row["in_analytical_sample"])
                          for row in records)
    pairs = sorted({(before, after) for before, after, _ in transitions})
    write_csv(out / "workflow_category_transitions.csv", [
        {"historical_category": before, "task_category": after,
         "n_identified": transitions[before, after, True] + transitions[before, after, False],
         "n_analytical": transitions[before, after, True]} for before, after in pairs
    ])
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=MODULE.parent / "billing/dataset/workflows_index.csv")
    parser.add_argument("--runs", type=Path, default=MODULE / "output/analisis_consolidado.csv")
    parser.add_argument("--out", type=Path, default=MODULE / "output")
    args = parser.parse_args()
    classify(read_csv(args.index), read_csv(HISTORICAL), read_csv(DECISIONS), read_csv(TAXONOMY),
             read_csv(args.runs), args.out)


if __name__ == "__main__":
    main()
