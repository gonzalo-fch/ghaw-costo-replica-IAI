"""Figuras de composición, categorías, asociaciones y desenlaces (RQ2–RQ5)."""

import argparse
import math
from pathlib import Path

from analysis_utils import PRINCIPAL, SENSITIVITY, TOTAL_COST, as_float, read_csv, samples
from analyze_rq4 import NUMERIC_PREDICTORS
from plot_support import (
    BLUE, GRAY, GREEN, INK, LEFT, ORANGE, RED, RIGHT, Figure, bar_chart, number, scale_cost,
)

PREDICTORS = {
    "run_duration_ms_github": "Duración del run",
    "actions_vm_seconds": "Tiempo Actions",
    "jobs_count": "Jobs",
    "failed_jobs_count": "Jobs fallidos",
    "input_tokens": "Tokens de entrada",
    "output_tokens": "Tokens de salida",
    "cache_read_tokens": "Lectura de caché",
    "cache_write_tokens": "Escritura de caché",
    "reasoning_tokens": "Tokens de razonamiento",
    "ai_request_count": "Solicitudes",
}
COLORS = (BLUE, ORANGE)
LABELS = {PRINCIPAL: "Principal", SENSITIVITY: "Sensibilidad"}
SCOPE = "principal|sensibilidad"
CONCLUSION = {"success": "Éxito", "failure": "Fallo", "cancelled": "Cancelación"}


def values(row, fields):
    return [as_float(row[field]) for field in fields]


def scatter(rows, predictor, title):
    groups = [
        (LABELS[sample], [(x, y) for row in items
         if (x := as_float(row[predictor])) is not None and (y := as_float(row[TOTAL_COST])) is not None])
        for sample, items in samples(rows).items()
    ]
    factor = 3600 if predictor == "actions_vm_seconds" else 1
    points = [points for _, points in groups]
    max_input = max(x / factor for group in points for x, _ in group)
    max_transformed = math.log10(1 + max_input)
    x_ticks = [0] + [float(10 ** power) for power in range(0, int(max_transformed) + 1)]
    to_y, y_ticks, y_max = scale_cost([y for group in points for _, y in group])
    figure = Figure(title, "Pares observados · ejes transformados con cero · n por muestra", 336)
    bottom, top = 255, 83
    middle = 382
    right_start = middle + 19
    plot_regions = [(LEFT, middle - 19), (right_start, RIGHT)]
    def y(value):
        return bottom - (bottom - top) * to_y(value) / y_max
    for tick in y_ticks:
        figure.line(LEFT, y(tick), RIGHT, y(tick))
        figure.text(LEFT - 7, y(tick) + 4, number(tick), anchor="end", size=10)
    figure.text(23, 88, "USD", size=11)
    for (name, pairs), (left, right), color in zip(groups, plot_regions, COLORS):
        def x(value):
            return left + (right - left) * math.log10(1 + value) / (max_transformed or 1)
        figure.text((left + right) / 2, top - 10, f"{name} · n={len(pairs)}", anchor="middle", size=11)
        for tick in x_ticks:
            figure.line(x(tick), top, x(tick), bottom)
            figure.text(x(tick), bottom + 16, number(tick), anchor="middle", size=9)
        for raw_x, raw_y in pairs:
            figure.dot(x(raw_x / factor), y(raw_y), color, 1.1, .27)
    unit = "h" if factor != 1 else ("solicitudes" if predictor == "ai_request_count" else "tokens")
    figure.text((LEFT + RIGHT) / 2, 290, f"Eje X ({unit}, escala log(1 + x))", anchor="middle", size=11)
    figure.text((LEFT + RIGHT) / 2, 310, "Eje Y (USD, escala log(1 + costo / 0.001))", anchor="middle", size=11)
    return figure


def spearman_bars(correlations):
    figure = Figure("Correlación de Spearman con el costo total",
                    "n = pares válidos por variable · — = coeficiente no calculable", 401)
    top, bottom = 83, 346
    def x(value):
        return LEFT + (RIGHT - LEFT - 92) * (value + 1) / 2
    figure.horizontal_axis(x, (-1, -.5, 0, .5, 1), top, bottom, "ρ de Spearman")
    figure.text(573, 76, "n P / n S", anchor="middle", size=10)
    figure.legend(("P · Principal", "S · Sensibilidad"), COLORS, 65)
    for index, predictor in enumerate(NUMERIC_PREDICTORS):
        y = top + 25 * index + 10
        selected = [row for row in correlations if row["predictor"] == predictor and row["outcome"] == TOTAL_COST]
        figure.text(LEFT - 7, y + 7, PREDICTORS[predictor], anchor="end", size=11)
        figure.text(573, y + 7, " / ".join(row["n"] for row in selected), anchor="middle", size=10)
        for sample, (row, color) in enumerate(zip(selected, COLORS)):
            rho = as_float(row["rho"])
            if rho is None:
                figure.text(x(0) + 3, y + sample * 9 + 4, "—", size=9)
            else:
                figure.rect(min(x(rho), x(0)), y + sample * 9 - 3, abs(x(rho) - x(0)), 6, color)
                figure.dot(x(rho), y + sample * 9, color, 1.6)
    return figure


def spearman_matrix(correlations):
    figure = Figure("Matriz de asociaciones con los componentes del costo",
                    "ρ y n por pares válidos · — = coeficiente no calculable", 420)
    outcomes = (TOTAL_COST, "aic_usd", "actions_cost_usd_notional")
    cells = {(row["sample"], row["predictor"], row["outcome"]): row for row in correlations}
    for s, (sample, label) in enumerate(LABELS.items()):
        figure.text(251 + 225 * s, 71, label, anchor="middle", size=12, weight="bold")
        for index, component in enumerate(("Total", "IA", "Actions")):
            figure.text(177 + s * 225 + index * 74, 92, component, anchor="middle", size=11)
    for i, predictor in enumerate(NUMERIC_PREDICTORS):
        y = 100 + i * 30
        figure.text(140, y + 16, PREDICTORS[predictor], anchor="end", size=11)
        for s, sample in enumerate(LABELS):
            for index, outcome in enumerate(outcomes):
                x = 177 + s * 225 + index * 74
                row = cells[sample, predictor, outcome]
                rho = as_float(row["rho"])
                color = "#f4f5f6" if rho is None else ("#e3eaf1" if rho >= 0 else "#f1e4dc")
                figure.rect(x - 35, y, 70, 27, color)
                figure.text(x, y + 11, f"{rho:+.2f}" if rho is not None else "—", anchor="middle", size=10)
                figure.text(x, y + 22, "n=" + row["n"], anchor="middle", size=9, fill=GRAY)
    return figure


def composition_chart(summary):
    figure = Figure("", "", height=316, width_inches=3.5)
    dark, light = "#264b60", "#ccd7dd"
    left, right = 231, 607

    def x(value):
        return left + (right - left) * value / 100

    for xpos, color, label in ((124, dark, "GitHub Actions"), (350, light, "Inferencia de IA")):
        figure.rect(xpos, 25, 24, 16, color, stroke=dark)
        figure.text(xpos + 32, 40, label, size=21)
    figure.horizontal_axis(x, range(0, 101, 25), 57, 228, "",
                           left=left, right=right, font_size=20)
    figure.text(322, 299, "Participación en el costo acumulado (%)", anchor="middle", size=22)
    figure.text(26, 142, "Conjunto de ejecuciones", anchor="middle", size=20, rotation=-90)
    sets = ((PRINCIPAL, ("Muestra completa",)), (SENSITIVITY, ("Análisis de", "sensibilidad")))
    by_sample = {row["sample"]: row for row in summary}
    for index, (sample, lines) in enumerate(sets):
        row = by_sample[sample]
        y = 74 + 78 * index
        for j, label in enumerate(lines):
            figure.text(left - 12, y + 17 * j + 3, label, anchor="end", size=20)
        figure.text(left - 12, y + 17 * len(lines) + 6,
                    f"n = {int(row['n']):,}".replace(",", "."), anchor="end", size=19, fill=GRAY)
        start = 0
        for field, color, ink in (("pct_actions", dark, "#ffffff"), ("pct_aic", light, INK)):
            pct = float(row[field])
            stop = start + pct
            width = x(stop) - x(start)
            figure.rect(x(start), y + 7, width, 33, color)
            center = (x(start) + x(stop)) / 2
            label = f"{pct:.2f}%".replace(".", ",")
            if width < 80:
                anchor = "start" if start == 0 else "end"
                label_x = x(start) if start == 0 else x(stop)
                figure.line(center, y + 7, center, y - 4, dark)
                figure.text(label_x, y - 7, label, anchor=anchor, size=19)
            else:
                figure.text(center, y + 30, label, anchor="middle", size=20, fill=ink)
            start = stop
    return figure


def generate(rq, out, figures, rows):
    records = []
    def source(name):
        return read_csv(out / f"{name}.csv")

    def save(name, figure, inputs, fields, sample=SCOPE):
        path = figures / f"rq{rq}" / f"rq{rq}_{name}.png"
        figure.save(path, path.stem)
        records.append((str(rq), path, inputs, sample, fields))

    if rq == 2:
        path = figures / "rq2/rq2_composicion_pct.png"
        composition_chart(source("rq2_summary")).save(path, path.stem, check_layout=True)
        records.append(("2", path, "rq2_summary.csv", SCOPE, "sample|n|pct_actions|pct_aic"))
    if rq == 4:
        data = source("rq4_correlations")
        save("spearman", spearman_bars(data), "rq4_correlations.csv", "predictor|outcome|rho|n")
        save("matriz", spearman_matrix(data), "rq4_correlations.csv", "predictor|outcome|rho|n")
        for predictor, name, title in (
            ("actions_vm_seconds", "dispersion_actions", "Costo frente al tiempo acumulado de Actions"),
            ("output_tokens", "dispersion_tokens", "Costo frente a los tokens de salida"),
            ("ai_request_count", "dispersion_solicitudes", "Costo frente a las solicitudes al modelo"),
        ):
            save(name, scatter(rows, predictor, title), "analisis_consolidado.csv", f"{predictor}|{TOTAL_COST}; pares válidos")
    if rq == 5:
        summary = [row for row in source("rq5_summary") if row["sample"] in LABELS]
        data = [row for row in source("rq5_by_conclusion") if row["sample"] == PRINCIPAL]
        n = sum(int(row["n"]) for row in data)
        for name, title, fields, labels, cost_scale in (
            ("media_mediana", "Media y mediana por conclusión", ("mean", "median"), ("Media", "Mediana"), True),
            ("acumulado", "Costo acumulado por conclusión", ("cost_sum",), ("Costo",), False),
        ):
            groups = [(f"{CONCLUSION.get(row['conclusion'], row['conclusion'])} · n={row['n']}",
                       values(row, fields)) for row in data]
            save(name, bar_chart(title, f"Principal · n={n} runs", groups, labels, COLORS[:len(labels)],
                 "USD (escala log(1 + costo / 0.001))" if cost_scale else "USD",
                 cost_scale=cost_scale), "rq5_by_conclusion.csv", "|".join(fields), PRINCIPAL)
        outcomes = ("success", "non_success", "unknown")
        labels = ("1 · Éxito", "2 · No exitoso", "3 · Desconocido")
        for name, title, units in (
            ("costo_resultado", "Participación del costo por resultado", ("cost",)),
            ("runs_y_costo", "Participación en runs y costo por resultado", ("runs", "cost")),
        ):
            grouped = [(f"{('Principal' if row['sample'] == PRINCIPAL else 'Sensib.')} · {('runs' if unit == 'runs' else 'USD')} · n={row['n']}",
                        values(row, [f"pct_{outcome}_{unit}" for outcome in outcomes]))
                       for row in summary for unit in units]
            save(name, bar_chart(title, "Principal y sensibilidad · denominador según muestra y métrica",
                 grouped, labels, (GREEN, RED, GRAY), "%", stacked=True), "rq5_summary.csv",
                 "|".join(f"pct_{outcome}_{unit}" for unit in units for outcome in outcomes))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rq", type=int, choices=(2, 4, 5), required=True)
    parser.add_argument("--results", type=Path, default=Path("analisis/output"))
    parser.add_argument("--out", type=Path, default=Path("analisis/figuras"))
    args = parser.parse_args()
    generate(args.rq, args.results, args.out, read_csv(args.results / "analisis_consolidado.csv"))


if __name__ == "__main__":
    main()
