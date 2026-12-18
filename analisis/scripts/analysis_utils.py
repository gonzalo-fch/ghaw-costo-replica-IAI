#!/usr/bin/env python3
"""Utilidades compartidas para el análisis del dataset de billing."""

from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _inline_list(value: str) -> list[str]:
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return [_strip_quotes(part) for part in value.split(",") if _strip_quotes(part)]


def parse_frontmatter(frontmatter: str | None) -> dict:
    """Parser mínimo de frontmatter YAML para metadata de gh-aw."""
    result = {
        "description": None,
        "name": None,
        "engine": None,
        "engine_id": None,
        "engine_model": None,
        "source": None,
        "timeout_minutes": None,
        "on": [],
        "safe_outputs": [],
        "frontmatter": frontmatter,
    }
    if not frontmatter:
        return result

    lines = frontmatter.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or _indent(line) != 0 or ":" not in line:
            index += 1
            continue

        key, _, inline = line.partition(":")
        key = key.strip()
        inline = inline.strip()

        if key in ("on", "safe-outputs", "safe_outputs"):
            target = "on" if key == "on" else "safe_outputs"
            values: list[str] = []
            if inline and inline not in ("|", ">", "|-", ">-", "|+", ">+"):
                values = _inline_list(inline)
                index += 1
            else:
                child = index + 1
                while child < len(lines):
                    current = lines[child]
                    if current.strip() and _indent(current) == 0:
                        break
                    text = current.strip()
                    if text and not text.startswith("#") and _indent(current) == 2:
                        if text.startswith("- "):
                            values.append(_strip_quotes(text[2:].strip()))
                        elif ":" in text:
                            values.append(_strip_quotes(text.partition(":")[0].strip()))
                    child += 1
                index = child
            result[target] = values
            continue

        if key == "engine":
            if inline and inline not in ("|", ">", "|-", ">-", "|+", ">+"):
                result["engine"] = _strip_quotes(inline)
                result["engine_id"] = _strip_quotes(inline)
                index += 1
                continue

            engine_id = None
            engine_model = None
            child = index + 1
            while child < len(lines):
                current = lines[child]
                if current.strip() and _indent(current) == 0:
                    break
                text = current.strip()
                if text and ":" in text:
                    child_key, _, child_value = text.partition(":")
                    child_key = child_key.strip()
                    child_value = _strip_quotes(child_value.strip())
                    if child_key in ("id", "name", "engine") and engine_id is None:
                        engine_id = child_value
                    elif child_key == "model":
                        engine_model = child_value
                child += 1
            result["engine"] = engine_id
            result["engine_id"] = engine_id
            result["engine_model"] = engine_model
            index = child
            continue

        if key == "description":
            if inline in ("|", ">", "|-", ">-", "|+", ">+") or inline == "":
                block: list[str] = []
                child = index + 1
                while child < len(lines):
                    current = lines[child]
                    if current.strip() and _indent(current) == 0:
                        break
                    block.append(current.strip())
                    child += 1
                result["description"] = "\n".join(block).strip() or None
                index = child
                continue
            result["description"] = _strip_quotes(inline) or None
            index += 1
            continue

        if key in ("name", "source", "timeout-minutes", "timeout_minutes"):
            target = "timeout_minutes" if key in ("timeout-minutes", "timeout_minutes") else key
            result[target] = _strip_quotes(inline) or None
        index += 1

    return result


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_json_lines(path: Path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# Nombres históricos de las muestras en los CSV.
PRINCIPAL = "principal_con_outliers"
SENSITIVITY = "sensibilidad_sin_outliers"
TOTAL_COST = "estimated_total_cost_usd"
ACTIONS_COST = "actions_cost_usd_notional"
TOKEN_FIELDS = (
    "input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens",
    "reasoning_tokens", "ai_request_count",
)
DURATION_THRESHOLD = 6 * 3600
USD_TOLERANCE = 1e-8
CONCLUSIONS = {
    "success", "failure", "cancelled", "skipped", "action_required",
    "neutral", "timed_out", "startup_failure", "stale",
}


def as_float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, fields=None):
    if fields is None:
        fields = list(rows[0])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def is_true(value):
    return value is True or value == "True"


def workflow_key(row):
    return row["repo_full_name"], row["workflow_path"]


def samples(rows):
    return {
        PRINCIPAL: rows,
        SENSITIVITY: [row for row in rows if not is_true(row["duration_anomaly"])],
    }


def run_outcome(row):
    conclusion = row.get("conclusion")
    if row.get("status") != "completed" or conclusion not in CONCLUSIONS:
        return "unknown"
    return "success" if conclusion == "success" else "non_success"


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def apply_task_classification(rows, classification):
    """Adjunta las decisiones activas sin reescribir las filas del snapshot."""
    decisions = {workflow_key(row): row for row in classification}
    return [
        {**row, "task_category": decisions[workflow_key(row)]["task_category"],
         "task_category_doubtful": is_true(decisions[workflow_key(row)]["doubtful"])}
        for row in rows
    ]


def percentile(values, q):
    return sorted_percentile(sorted(values), q)


def sorted_percentile(values, q):
    if not values:
        return None
    position = (len(values) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


def summarize(values):
    clean = sorted(number for value in values if (number := as_float(value)) is not None)
    n = len(clean)
    q1 = sorted_percentile(clean, .25)
    q3 = sorted_percentile(clean, .75)
    zero = clean.count(0)
    return {
        "n": n, "sum": math.fsum(clean) if n else None,
        "mean": statistics.mean(clean) if n else None,
        "std": statistics.stdev(clean) if n > 1 else None,
        "min": clean[0] if n else None, "p10": sorted_percentile(clean, .10),
        "p25": q1, "median": sorted_percentile(clean, .50), "p75": q3,
        "p90": sorted_percentile(clean, .90), "p95": sorted_percentile(clean, .95),
        "p99": sorted_percentile(clean, .99), "max": clean[-1] if n else None,
        "iqr": q3 - q1 if n else None, "n_zero": zero, "share_zero": ratio(zero, n),
    }
