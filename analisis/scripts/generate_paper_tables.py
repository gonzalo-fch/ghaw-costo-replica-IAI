#!/usr/bin/env python3
"""Renderiza tablas de Markdown y LaTeX a partir de los CSV del análisis."""

import argparse
import textwrap
from pathlib import Path

from analysis_utils import PRINCIPAL, SENSITIVITY, read_csv, summarize, write_csv, TOTAL_COST
from audit_data_quality import markdown

SCOPE = "principal|sensibilidad"
COST = "estimated_total_cost_usd"
ESCAPES = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}", "—": "--", "ρ": r"$\rho$",
}


def fmt(value, decimals):
    if value is None or value == "":
        return "—"
    return f"{float(value):.{decimals}f}" if decimals is not None else value


def fmt_es(value, decimals):
    if value is None or value == "":
        return "—"
    return f"{float(value):,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def pair_table(data, metrics):
    samples = {row["sample"]: row for row in data if row["sample"] in (PRINCIPAL, SENSITIVITY)}
    return [
        [label, *(fmt(samples[sample][field], digits) for sample in (PRINCIPAL, SENSITIVITY))]
        for label, field, digits in metrics
    ]


def latex(path, caption, sources, headings, rows, *, label=None, compact=False):
    def cell(value):
        return "".join(ESCAPES.get(char, char) for char in str(value))
    wide = len(headings) > 3 and not compact
    env = "table*" if wide else "table"
    label = label or f"tab:{path.stem}"
    lines = ["% Entrada: " + sources, rf"\begin{{{env}}}[t]", r"\centering", r"\footnotesize",
             rf"\caption{{{cell(caption)}}}", rf"\label{{{label}}}"]
    def body(row):
        cells = list(map(cell, row))
        if not wide and len(str(row[0])) > (19 if compact else 29):
            pieces = textwrap.wrap(str(row[0]), 19 if compact else 29, break_long_words=False)
            cells[0] = r"\shortstack[l]{" + r"\\".join(map(cell, pieces)) + "}"
        return " & ".join(cells) + r" \\"

    lines += [r"\setlength{\tabcolsep}{" + ("2.5pt" if compact else "4pt") + "}", r"\begin{tabular}{@{}l" + "r" * (len(headings) - 1) + r"@{}}", r"\toprule",
              " & ".join(map(cell, headings)) + r" \\", r"\midrule"]
    lines += [body(row) for row in rows]
    lines += [r"\bottomrule", r"\end{tabular}", rf"\end{{{env}}}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def generate(out, tables, questions):
    tables.mkdir(parents=True, exist_ok=True)
    results = []
    source = lambda name: read_csv(out / f"{name}.csv")

    def save(name, rq, caption, csv_names, header, data, columns, sample=SCOPE, *, label=None, compact=False):
        paths = [tables / f"tabla_{name}.{extension}" for extension in ("md", "tex")]
        markdown(paths[0], header, data)
        if label or rq == "2":
            paths[0].write_text(f"# {caption}\n\n" + paths[0].read_text(encoding="utf-8"), encoding="utf-8")
        latex(paths[1], caption, csv_names, header, data, label=label, compact=compact)
        results.extend((rq, path, csv_names, sample, columns) for path in paths)

    def compare(rq, caption, metrics):
        save(f"rq{rq}", str(rq), caption, f"rq{rq}_summary.csv", ["Indicador", "Principal", "Sensib."],
             pair_table(source(f"rq{rq}_summary"), metrics), "|".join(field for _, field, _ in metrics))

    aic = source("audit_aic_summary")
    state_labels = {
        "zero_recorded": "Cero registrado", "zero_with_usage": "Cero con uso observado",
        "positive_recorded": "Positivo registrado", "missing_agent_ran": "Nulo con agente observado",
        "missing_agent_not_observed": "Nulo sin agente observado",
        "missing_agent_status_unknown": "Nulo, estado de agente ausente",
    }
    save("auditoria_aic", "general", "Disponibilidad y evidencia registrada de AIC", "audit_aic_summary.csv",
         ["Estado AIC", "Agente", "Modelo", "Uso", "n"],
         [(state_labels[row["aic_status"]], *(("Sí" if row[field] == "True" else "No") if row[field] in ("True", "False")
           else "—" for field in ("agent_ran", "model_observed", "usage_observed")), row["n"]) for row in aic],
         "aic_status|agent_ran|model_observed|usage_observed|n", "todos_disponibles")
    save("auditoria_duracion", "general", "Evidencia de duración de los jobs", "audit_duration_summary.csv",
         ["Indicador", "Valor", "Unidad"],
         [(row["indicator"], fmt(row["value"], 2 if row["unit"] != "runs" else None), row["unit"])
          for row in source("audit_duration_summary")], "indicator|value|unit", "todos_disponibles|principal")
    if 1 in questions:
        runs = next(row for row in source("rq1_summary") if row["sample"] == PRINCIPAL)
        repos = source("rq1_repo_summary")[0]
        metrics = [("Observaciones", "n"), ("Mínimo", "min"), ("Percentil 25", "p25"),
                   ("Mediana", "median"), ("Percentil 75", "p75"), ("Percentil 90", "p90"),
                   ("Media", "mean"), ("Máximo", "max")]
        fields = ["indicator", "per_run", "accumulated_per_repo"]
        write_csv(out / "rq1_table.csv", [
            dict(zip(fields, (indicator, runs[field], repos[field]))) for indicator, field in metrics
        ])
        data = [(row["indicator"], *(fmt_es(row[field], 0 if i == 0 else 4) for field in fields[1:]))
                for i, row in enumerate(source("rq1_table"))]
        save("rq1", "1", "Costo estimado por ejecución y costo acumulado por repositorio (USD).",
             "rq1_table.csv", ["Indicador", "Por ejecución", "Acumulado por repositorio"],
             data, "|".join(fields), "principal", label="tab:rq1")
    if 2 in questions:
        metrics = [
            ("Ejecuciones", "n", 0),
            ("Actions acumulado (USD)", "actions_sum", 2),
            ("Inferencia acumulada (USD)", "aic_sum", 2),
            ("Total acumulado (USD)", "total_sum", 2),
            ("Actions acumulado (%)", "pct_actions", 2),
            ("Inferencia acumulada (%)", "pct_aic", 2),
            ("Ejecuciones con costo positivo", "share_n", 0),
            ("Actions individual, media (%)", "individual_actions_mean", 2),
            ("Actions individual, mediana (%)", "individual_actions_median", 2),
            ("Inferencia individual, media (%)", "share_mean", 2),
            ("Inferencia individual, mediana (%)", "share_median", 2),
        ]
        by_sample = {row["sample"]: row for row in source("rq2_summary")}
        fields = ["indicator", "full_sample", "sensitivity"]
        write_csv(out / "rq2_table.csv", [
            dict(zip(fields, (title, by_sample[PRINCIPAL][field], by_sample[SENSITIVITY][field])))
            for title, field, _ in metrics
        ])
        data = [(row["indicator"], *(fmt_es(row[field], metric[2]) for field in fields[1:]))
                for row, metric in zip(source("rq2_table"), metrics)]
        save("rq2", "2", "Composición acumulada e individual del costo por conjunto de ejecuciones.",
             "rq2_table.csv", ["Indicador", "Muestra completa", "Sensibilidad"], data, "|".join(fields))
    if 3 in questions:
        rows = [row for row in source("rq3_summary") if row["sample"] == PRINCIPAL]
        runs = source("analisis_consolidado")
        global_cost = summarize([row[TOTAL_COST] for row in runs])
        fields = ["category", "n_workflows", "n_runs", "mean_usd", "median_usd"]
        write_csv(out / "rq3_table.csv", [
            dict(zip(fields, (row["category"], row["n_workflows_sample"], row["n_runs"],
                              row["mean"], row["median"]))) for row in rows
        ] + [dict(zip(fields, ("Total", len({(row["repo_full_name"], row["workflow_path"]) for row in runs}),
                               global_cost["n"], global_cost["mean"], global_cost["median"])))])
        data = [(row["category"], *(fmt_es(row[field], digits) for field, digits in zip(fields[1:], (0, 0, 4, 4))))
                for row in source("rq3_table")]
        save("rq3", "3", "Costo estimado por ejecución según el tipo de tarea (USD).",
             "rq3_table.csv", ["Tipo de tarea", "Workflows", "Ejecuciones", "Media", "Mediana"],
             data, "|".join(fields), "principal", label="tab:tarea", compact=True)
    if 4 in questions:
        from plot_comparisons import PREDICTORS
        data = source("rq4_correlations")
        primary = {row["predictor"]: row for row in data if row["sample"] == PRINCIPAL and row["outcome"] == COST}
        sensitivity = {row["predictor"]: row for row in data if row["sample"] == SENSITIVITY and row["outcome"] == COST}
        save("rq4", "4", "Spearman con costo total en principal (P) y sensibilidad (S)", "rq4_correlations.csv",
             ["Variable", "n P", "ρ P", "n S", "ρ S"], [
                 (label, primary[field]["n"], fmt(primary[field]["rho"], 3),
                  sensitivity[field]["n"], fmt(sensitivity[field]["rho"], 3))
                 for field, label in PREDICTORS.items()
             ], f"predictor|n|rho; outcome={COST}")
    if 5 in questions:
        compare(5, "Costo de las ejecuciones por resultado", [
            ("Runs analizados", "n", None), ("Runs no exitosos", "n_non_success", None),
            ("Runs con conclusión desconocida", "n_unknown", None),
            ("Runs no exitosos (%)", "pct_non_success_runs", 2),
            ("Costo no exitoso (USD)", "non_success_cost", 2),
            ("Costo no exitoso (%)", "pct_non_success_cost", 2),
        ])
        save("rq5_conclusion", "5", "Distribución del costo total por conclusión (USD)", "rq5_by_conclusion.csv",
             ["Muestra", "Conclusión", "Runs", "Media", "Mediana", "Suma"], [
                 (("P" if row["sample"] == PRINCIPAL else "S"), row["conclusion"], row["n"],
                  fmt(row["mean"], 4), fmt(row["median"], 4), fmt(row["cost_sum"], 2))
                 for row in source("rq5_by_conclusion") if row["sample"] in (PRINCIPAL, SENSITIVITY)
             ], "sample|conclusion|n|mean|median|cost_sum")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analisis/output"))
    parser.add_argument("--out", type=Path, default=Path("analisis/tablas"))
    parser.add_argument("--rq", type=int, choices=range(1, 6))
    args = parser.parse_args()
    generate(args.results, args.out, [args.rq] if args.rq else range(1, 6))


if __name__ == "__main__":
    main()
