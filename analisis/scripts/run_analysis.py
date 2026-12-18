#!/usr/bin/env python3
"""Reproduce y verifica el paquete de análisis sobre el snapshot local."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
from tempfile import TemporaryDirectory

import analyze_rq1
import analyze_rq2
import analyze_rq3
import analyze_rq4
import analyze_rq5
import plot_boxplots
import plot_comparisons
import plot_rq1_distribution
from analysis_utils import (
    DURATION_THRESHOLD, PRINCIPAL, SENSITIVITY, USD_TOLERANCE, apply_task_classification,
    load_json, read_csv, samples, workflow_key, write_csv,
)
from audit_data_quality import audit_aic, audit_duration, coverage_rows
from build_consolidated_csv import consolidate, write_consolidated
from classify_workflows import DECISIONS, REGISTER, TAXONOMY, classify
from generate_paper_tables import generate as generate_tables
from plot_support import PNG_DPI, rendering_dependencies
from validate_analysis import validate

MODULE = Path(__file__).resolve().parents[1]
ROOT = MODULE.parent
SNAPSHOT = MODULE / "dataset_snapshot.json"
MAIN = "analisis_consolidado.csv"
ALL = "analisis_consolidado_all.csv"
JOBS = "audit_duration_jobs.csv"
CATEGORIES_FILE = "analisis/output/workflow_categories.csv"
INDEX = "billing/dataset/workflows_index.csv"
REGRESSION = MODULE / "tests" / "historical_regression.json"
ANALYZERS = {1: analyze_rq1.analyze, 2: analyze_rq2.analyze, 3: analyze_rq3.analyze,
             4: analyze_rq4.analyze, 5: analyze_rq5.analyze}
FILTERS = {
    "principal": "Último intento extraído por run_id con aic y aic_usd finitos",
    "sensibilidad": "Principal con duration_anomaly=False (actions_vm_seconds <= 21600 o ausente)",
    "universo": "Historiales presentes en el índice de selección de GHAW-H",
    "sin_dudosos": "Principal con task_category_doubtful=False según la clasificación activa",
    "todos_disponibles": "Todos los run_id en el consolidado de esta reproducción",
    "actions_conocido_todos": "Actions con detalle de tarifa/duración en todos los jobs retenidos y sin marca de duración",
    "actions_registrado_todos": "Importe histórico de Actions finito, con la cobertura de jobs de la extracción",
}


def digest(path):
    with path.open("rb") as handle:
        checksum = sha256()
        for block in iter(lambda: handle.read(1 << 20), b""):
            checksum.update(block)
    return checksum.hexdigest()


def require_hash(path, expected):
    if not path.is_file() or digest(path) != expected:
        raise ValueError(f"Archivo ausente o SHA-256 distinto del snapshot: {path}")
    return expected


def json_file(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def result_scripts(input_names):
    scripts = []
    for name in input_names.split("|"):
        if name.startswith(("coverage", "audit_")):
            script = "audit_data_quality.py"
        elif name.startswith("rq") and name.endswith("_table.csv"):
            script = "generate_paper_tables.py"
        elif name.startswith("rq"):
            script = f"analyze_{name[:3]}.py"
        elif name.startswith("workflow_"):
            script = "classify_workflows.py"
        else:
            script = "build_consolidated_csv.py"
        scripts.append("analisis/scripts/" + script)
    return "|".join(dict.fromkeys(scripts))


ARTICLE_IDS = {"ccdf": "fig:ccdf", "rq2_composicion_pct": "fig:comp",
               "boxplot_categoria": "fig:tarea", "tabla_rq1": "tab:rq1", "tabla_rq3": "tab:tarea"}


def evidence_index(artifacts, stage, dataset_id, mode, principal, classification, all_available):
    equivalence = {
        "principal_con_outliers": "principal", "sensibilidad_sin_outliers": "sensibilidad",
    }
    records = []
    n_by_sample = dict(zip(("principal", "sensibilidad"), map(len, samples(principal).values())))
    n_by_sample["todos_disponibles"] = len(all_available) if all_available is not None else len(principal)
    n_repos = len({row["repo_full_name"] for row in principal})
    for kind, generator, artifacts_in_group in artifacts:
        for rq, path, input_names, sample, columns in artifacts_in_group:
            scope = "|".join(equivalence.get(name, name) for name in sample.split("|"))
            inputs = "|".join("output/" + name for name in input_names.split("|"))
            upstream = ["output/coverage.csv"] if "coverage" in input_names else ["output/" + MAIN]
            if "audit_" in input_names and all_available is not None:
                upstream = ["output/" + ALL]
            if "duration" in input_names:
                upstream.append("output/" + JOBS)
            if rq == "3":
                upstream.append("output/" + REGISTER)
            table_sources = {
                "rq1_table.csv": ("rq1_summary.csv", "rq1_repo_summary.csv"),
                "rq2_table.csv": ("rq2_summary.csv",),
                "rq3_table.csv": ("rq3_summary.csv",),
            }
            upstream.extend("output/" + name for name in table_sources.get(input_names, ()))
            label = ARTICLE_IDS.get(path.stem, f"{'tab' if kind == 'table' else 'fig'}:{path.stem}")
            filters = " | ".join(FILTERS.get(part, part) for part in scope.split("|"))
            if kind == "table" and path.suffix != ".tex":
                continue
            paths = [path.with_suffix(".md"), path] if kind == "table" else [path]
            unit = {"fig:ccdf": "USD, %", "fig:comp": "%", "fig:tarea": "USD, cantidad, %",
                    "tab:rq1": "USD, cantidad", "tab:tarea": "USD, cantidad",
                    "tab:tabla_rq2": "USD, %, cantidad"}.get(label, "según indicador")
            count = "|".join(f"{key}={n_by_sample[key]}" for key in scope.split("|") if key in n_by_sample)
            if label == "tab:rq1":
                count += f"|repositorios={n_repos}"
            if label in ("tab:tarea", "fig:tarea"):
                count += f"|workflows={sum(row['in_analytical_sample'] for row in classification)}"
            observation = {"tab:rq1": "ejecución y repositorio", "tab:tarea": "ejecución y workflow",
                           "fig:tarea": "ejecución por tipo de tarea",
                           "fig:comp": "conjunto de ejecuciones",
                           "tab:tabla_rq2": "conjunto de ejecuciones y ejecución individual"}.get(label, "ejecución")
            if label == "fig:tarea":
                filters += " | Cajas y marcas: costo > 0; anotaciones: todos los costos del grupo"
            if label == "fig:comp":
                filters += " | Participaciones acumuladas con ambos componentes y total registrados"
            if label == "tab:tabla_rq2":
                filters += " | Participaciones individuales: costo total > 0"
            records.append({
                "artifact_id": label, "kind": kind, "rq": f"RQ{rq}" if rq.isdecimal() else rq,
                "artifacts": "|".join(str(item.relative_to(stage)) for item in paths), "generator_script": f"analisis/scripts/{generator}",
                "result_scripts": result_scripts(input_names),
                "indicator": columns, "analysis_unit": observation, "sample_size": count,
                "measurement_unit": unit,
                "source_csv": inputs, "columns_and_selectors": columns, "sample": scope, "filters": filters,
                "upstream": "|".join(upstream), "dataset_version": dataset_id, "input_mode": mode,
            })
    base = {row["artifact_id"]: row for row in records}
    if "tab:rq1" in base:
        original = base["tab:rq1"]
        for file, dimensions, selector, measure, size in (
            ("rq1_cost_thresholds.csv", "ejecución", "operator|cost_usd", "cantidad, %, USD", len(principal)),
            ("rq1_repo_thresholds.csv", "repositorio", "operator|cost_usd", "cantidad, %, USD", n_repos),
            ("rq1_repo_concentration.csv", "repositorio", "top", "cantidad, %, USD", n_repos),
        ):
            for row in read_csv(stage / "output" / file):
                term = " ".join(row[field] for field in selector.split("|"))
                records.append({**original, "artifact_id": f"rq1:{Path(file).stem}:{term}",
                                "kind": "indicator", "indicator": f"{Path(file).stem} [{term}]",
                                "analysis_unit": dimensions, "sample_size": size, "measurement_unit": measure,
                                "artifacts": f"output/{file}",
                                "source_csv": f"output/{file}",
                                "generator_script": "analisis/scripts/analyze_rq1.py",
                                "result_scripts": "analisis/scripts/analyze_rq1.py",
                                "columns_and_selectors": selector,
                                "filters": f"{original['filters']} | {term}"})
    write_csv(stage / "output/evidence_index.csv", records)
    lines = ["# Índice de evidencia", "",
             f"Versión del dataset: `{dataset_id}`.", "",
             "El [índice CSV](output/evidence_index.csv) registra el generador, las columnas de origen, "
             "las muestras y los filtros. El [manifiesto](output/analysis_manifest.json) registra los SHA-256 "
             "de los archivos de entrada y salida.", "",
             "| Identificador | Pregunta | Archivos | CSV de origen |", "| --- | --- | --- | --- |"]
    for entry in records:
        files = ", ".join(f"[{Path(path).suffix[1:]}]({path})" for path in entry["artifacts"].split("|"))
        sources = ", ".join(f"[`{Path(path).name}`]({path})" for path in entry["source_csv"].split("|"))
        lines.append(f"| `{entry['artifact_id']}` | {entry['rq']} | {files} | {sources} |")
    (stage / "evidencia_resultados.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def dataset(stage, csv_directory):
    snap = load_json(SNAPSHOT)
    inputs = {str(SNAPSHOT.relative_to(ROOT)): digest(SNAPSHOT), str(REGRESSION.relative_to(ROOT)): digest(REGRESSION)}
    for name in (INDEX, CATEGORIES_FILE):
        inputs[name] = require_hash(ROOT / name, snap["files"][name])
    out = stage / "output"
    out.mkdir()
    if csv_directory is not None:
        for name, key in ((MAIN, "historical_csv"), (ALL, "all_csv"), (JOBS, "duration_jobs_csv")):
            source = csv_directory / name
            if name != MAIN and not source.exists():
                continue
            inputs[f"csv/{name}"] = require_hash(source, snap[key])
            if name != JOBS:
                shutil.copyfile(source, out / name)
        principal = read_csv(out / MAIN)
        all_runs = read_csv(out / ALL) if (out / ALL).exists() else None
        jobs_csv = read_csv(csv_directory / JOBS) if (csv_directory / JOBS).is_file() else None
        return snap, inputs, principal, all_runs, None, jobs_csv, None
    paths = sorted(ROOT / name for name in snap["files"] if name.startswith("analisis/data/"))
    for path in paths:
        name = path.relative_to(ROOT).as_posix()
        inputs[name] = require_hash(path, snap["files"][name])
    rows, quality, jobs, duplicates = consolidate(paths)
    write_consolidated(rows, quality, out / MAIN, out / ALL)
    require_hash(out / MAIN, snap["historical_csv"])
    if "all_csv" in snap:
        require_hash(out / ALL, snap["all_csv"])
    return snap, inputs, read_csv(out / MAIN), read_csv(out / ALL), jobs, None, duplicates


def reproduce(args, stage):
    dependencies = rendering_dependencies()
    snap, inputs, principal, all_runs, jobs, jobs_csv, duplicates = dataset(stage, args.from_csv)
    index = read_csv(ROOT / INDEX)
    historical = read_csv(ROOT / CATEGORIES_FILE)
    for path in (DECISIONS, TAXONOMY):
        inputs[path.relative_to(ROOT).as_posix()] = digest(path)
    out, figures, tables = (stage / name for name in ("output", "figuras", "tablas"))
    categories = classify(index, historical, read_csv(DECISIONS), read_csv(TAXONOMY), principal, out)
    classified = apply_task_classification(principal, categories)
    rows = all_runs if all_runs is not None else principal
    write_csv(out / "coverage.csv", coverage_rows(index, principal, all_runs))
    audit_aic(rows, out)
    audit_duration(rows, jobs, out, jobs_csv)
    if (jobs is not None or jobs_csv is not None) and "duration_jobs_csv" in snap:
        require_hash(out / JOBS, snap["duration_jobs_csv"])
    questions = [args.rq] if args.rq else list(ANALYZERS)
    plot_artifacts = [("figure", "plot_boxplots.py", plot_boxplots.generate(classified, figures, questions))]
    for rq in questions:
        if rq == 1:
            ANALYZERS[rq](principal, out, sensitivity=args.sensitivity)
        elif rq == 3:
            ANALYZERS[rq](classified, categories, out)
        elif rq == 5:
            ANALYZERS[rq](principal, out, all_runs)
        else:
            ANALYZERS[rq](classified, out)
        if rq == 1:
            plot_artifacts.append(("figure", "plot_rq1_distribution.py", plot_rq1_distribution.generate(out, figures)))
        elif rq != 3:
            plot_artifacts.append(("figure", "plot_comparisons.py", plot_comparisons.generate(rq, out, figures, principal)))
    warnings = []
    mode = "csv" if args.from_csv else "json_congelado"
    if all_runs is None:
        warnings.append("Solo se proporcionó el CSV principal. Se omiten el universo por run y RQ5 complementaria.")
    if jobs is None and jobs_csv is None:
        warnings.append("Sin CSV de jobs auditados. Los campos de evidencia individual quedan vacíos.")
    warnings.extend([
        "La evidencia primaria de inferencia de estas ejecuciones no forma parte del snapshot.",
        "El snapshot no separa espera de aprobación de ejecución efectiva. Se conservan los importes históricos.",
    ])
    artifacts = [*plot_artifacts, ("table", "generate_paper_tables.py", generate_tables(out, tables, questions))]
    # La identidad del dataset depende de las entradas congeladas, no de las salidas derivadas.
    files_hash = sha256(json.dumps(snap["files"], sort_keys=True).encode()).hexdigest()
    dataset_id = f"{snap['extraction_commit']}+sha256:{files_hash}"
    evidence_index(artifacts, stage, dataset_id, mode, principal, categories, all_runs)
    checks = validate(principal, all_runs, index, historical, categories, stage, questions, load_json(REGRESSION), args.sensitivity)
    json_file(out / "validation_log.json", checks)
    failed = [item for item in checks if item["status"] == "failed"]
    if failed:
        shutil.copyfile(out / "validation_log.json", args.dest / "output/validation_failed.json")
        raise ValueError("Validaciones fallidas: " + ", ".join(f"{item['check']}: {item['detail']}" for item in failed))
    generated = {}
    for path in sorted(stage.rglob("*")):
        if path.is_file():
            item = {"sha256": digest(path), "bytes": path.stat().st_size}
            if path.suffix == ".csv":
                item["rows"] = len(read_csv(path))
            generated[path.relative_to(stage).as_posix()] = item
    sample_info = {}
    for name, items in samples(principal).items():
        sample_info[name] = {"rows": len(items), "repo_count": len({r["repo_full_name"] for r in items}),
                             "workflow_count": len({workflow_key(r) for r in items})}
    json_file(out / "analysis_manifest.json", {
        "dataset_version": dataset_id, "extraction_commit": snap["extraction_commit"],
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_mode": mode, "rq": questions,
        "parameters": {"figure_format": "png", "figure_dpi": PNG_DPI,
                       "rq1_sensitivity": args.sensitivity},
        "python": platform.python_version(), "platform": platform.platform(), "dependencies": dependencies,
        "inputs_sha256": inputs,
        "analysis_code_sha256": {path.name: digest(path) for path in sorted((MODULE / "scripts").glob("*.py"))},
        "duplicates_detected": duplicates,
        "coverage": {row["indicator"]: row["n"] for row in coverage_rows(index, principal, all_runs)},
        "samples": sample_info, "filters": FILTERS,
        "methods": {
            "missing_values": "Celdas vacías para valores ausentes/no finitos. Ceros históricos se preservan.",
            "duration_threshold_seconds": DURATION_THRESHOLD,
            "cost_abs_tolerance_usd": USD_TOLERANCE,
            "quantiles": "Interpolación lineal, posición (n-1)*q. CSV sin redondeo de presentación.",
            "display": "USD acumulados 2 decimales, estadísticas de costo 4, porcentajes 2, rho 3 en tablas.",
        },
        "validation_counts": {status: sum(item["status"] == status for item in checks)
                              for status in ("passed", "failed", "skipped")},
        "validation_file": "output/validation_log.json", "evidence_index": "output/evidence_index.csv",
        "generated": generated, "warnings": warnings,
    })
    return generated, len(checks)


def verify(dest):
    manifest = load_json(dest / "output/analysis_manifest.json")
    for name, record in manifest["generated"].items():
        require_hash(dest / name, record["sha256"])
    checks = load_json(dest / manifest["validation_file"])
    if manifest["validation_counts"]["failed"] or any(item["status"] == "failed" for item in checks):
        raise ValueError("El registro contiene validaciones fallidas")
    print(f"{len(manifest['generated'])} archivos verificados · {manifest['dataset_version']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rq", type=int, choices=ANALYZERS)
    parser.add_argument("--dest", type=Path, help="Raíz de salida con output/, tablas/ y figuras/")
    parser.add_argument("--from-csv", type=Path, help="Carpeta con el CSV histórico y CSV complementarios opcionales")
    parser.add_argument("--sensitivity", action="store_true", help="Incluye los CSV complementarios de RQ1")
    parser.add_argument("--verify", action="store_true", help="Verifica SHA-256 de las salidas registradas")
    args = parser.parse_args()
    default = MODULE if not args.rq else MODULE / "reproduccion" / f"rq{args.rq}"
    args.dest = (args.dest or default).resolve()
    if args.from_csv:
        args.from_csv = args.from_csv.resolve()
    try:
        if args.verify:
            verify(args.dest)
            return
        if any(args.dest.is_relative_to(path) for path in (ROOT / "billing", MODULE / "data")):
            raise ValueError("El directorio de salida debe estar fuera de las entradas congeladas")
        if args.from_csv and args.dest / "output" == args.from_csv:
            raise ValueError("Indica --dest para escribir en una ubicación distinta del CSV de entrada")
        (args.dest / "output").mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".replicacion-", dir=args.dest) as work:
            stage = Path(work)
            generated, validations = reproduce(args, stage)
            for name in [*generated, "output/analysis_manifest.json"]:
                target = args.dest / name
                target.parent.mkdir(parents=True, exist_ok=True)
                (stage / name).replace(target)
    except ImportError as exc:
        parser.exit(1, f"La generación de PNG requiere CairoSVG y Pillow: {exc}\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Error de reproducción: {exc}\n")
    print(f"{len(generated)} archivos · {validations} validaciones registradas · {args.dest}")


if __name__ == "__main__":
    main()
