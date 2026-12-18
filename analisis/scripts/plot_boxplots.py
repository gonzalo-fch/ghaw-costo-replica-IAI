#!/usr/bin/env python3
"""Boxplots logarítmicos para costos positivos, con ceros por grupo."""

import argparse
from collections import defaultdict
import math
import textwrap
from pathlib import Path

from analysis_utils import (PRINCIPAL, TOTAL_COST, apply_task_classification, as_float, percentile, read_csv, samples)
from classify_workflows import MODULE, REGISTER
from plot_support import BLUE, GRAY, INK, LEFT, ORANGE, RIGHT, Figure, number, number_es


def box_stats(positive):
    if not positive:
        return None
    q1, median, q3 = (percentile(positive, q) for q in (.25, .50, .75))
    iqr = q3 - q1
    inside = [value for value in positive if q1 - 1.5 * iqr <= value <= q3 + 1.5 * iqr]
    low, high = (min(inside), max(inside)) if inside else (q1, q3)
    return q1, median, q3, low, high, [value for value in positive if value < low or value > high]


def model_family(row):
    model = (row.get("ai_models") or "").casefold()
    if not model:
        return "Sin medición"
    if "," in model:
        return "Multi-modelo"
    if "claude" in model:
        return "Claude"
    if "gpt" in model or "o1" in model or "o3" in model:
        return "GPT"
    if "gemini" in model:
        return "Gemini"
    return "Otros observados"


def grouped_costs(rows, kind):
    groups = defaultdict(list)
    fields = {"categoria": "task_category", "engine": "engine", "resultado": "conclusion"}
    for row in rows:
        if kind == "modelo":
            group = model_family(row)
        else:
            group = row.get(fields[kind]) or "Sin medición"
        groups[group].append(as_float(row.get(TOTAL_COST)))
    return dict(sorted(groups.items()))


def render(groups, title, subtitle):
    bottom = 82 + 43 * len(groups)
    figure = Figure(title, subtitle, bottom + 64)
    positives = [value for costs in groups.values() for value in costs if value is not None and value > 0]
    lo = math.floor(math.log10(min(positives, default=.001)))
    hi = max(lo + 1, math.ceil(math.log10(max(positives, default=1))))
    def x(value):
        return LEFT + (RIGHT - LEFT) * (math.log10(value) - lo) / (hi - lo)
    figure.horizontal_axis(x, [10 ** power for power in range(lo, hi + 1)], 65, bottom,
                           "Costo positivo por run (USD, escala logarítmica)", number)
    for index, (group, costs) in enumerate(groups.items()):
        y = 79 + index * 43
        positive = [value for value in costs if value is not None and value > 0]
        zeros = costs.count(0)
        missing = costs.count(None)
        n = len(costs) - missing
        figure.text(LEFT - 8, y, group, anchor="end", size=12)
        annotation = f"n={n} · 0: {zeros} ({100 * zeros / n:.1f}%)" if n else "n=0"
        if missing:
            annotation += f" · ND:{missing}"
        figure.text(LEFT - 8, y + 14, annotation, anchor="end", size=10, fill=GRAY)
        stats = box_stats(positive)
        if stats is None:
            continue
        draw_box(figure, x, y, positive, stats)
    figure.text(23, bottom + 53, "Caja y mediana de positivos · bigotes de Tukey · punto azul: máximo", size=11)
    return figure


def draw_box(figure, x, y, positive, stats):
    q1, median, q3, low, high, fliers = stats
    figure.line(x(low), y, x(high), y, INK, 1.3)
    for value in (low, high):
        figure.line(x(value), y - 5, x(value), y + 5, INK)
    figure.rect(x(q1), y - 8, max(1, x(q3) - x(q1)), 16, "#c6d5df", BLUE)
    figure.line(x(median), y - 8, x(median), y + 8, INK, 2)
    for point, value in enumerate(fliers):
        figure.dot(x(value), y + (point % 7 - 3) * 1.2, ORANGE, 1.65, .52)
    figure.dot(x(max(positive)), y, BLUE, 2.2, value=max(positive))


def category_boxplot(groups):
    top, left, right = 45, 263, 604
    bottom = top + 76 * len(groups) + 12
    figure = Figure("", "", height=bottom + 120, width_inches=3.5)
    positive_all = [value for costs in groups.values() for value in costs if value > 0]
    lo = math.floor(math.log10(min(positive_all, default=.001)))
    hi = max(lo + 1, math.ceil(math.log10(max(positive_all, default=1))))
    span = hi - lo
    pad = .09 * span

    def x(value):
        return left + (right - left) * (math.log10(value) - lo + pad) / (span + 2 * pad)

    ticks = [10.0 ** power for power in range(lo, hi + 1, max(1, math.ceil(span / 4)))]
    figure.horizontal_axis(x, ticks, top, bottom, "Costo estimado por ejecución (USD)",
                           number_es, left=left, right=right, font_size=19)
    figure.text(left - 10, 30, "Tipo de tarea", anchor="end", size=22, weight="bold")
    for index, (group, costs) in enumerate(groups.items()):
        y = top + 76 * index + 36
        positive = [value for value in costs if value > 0]
        zeros = costs.count(0)
        lines = textwrap.wrap(group, 22, break_long_words=False)
        for j, label in enumerate(lines):
            figure.text(left - 12, y + 19 * (j - len(lines) + 1), label, anchor="end", size=20)
        annotation = f"n={len(costs):,} · 0: {zeros} ({100 * zeros / len(costs):.1f}%)"
        figure.text(left - 12, y + 22, annotation.translate(str.maketrans(",.", ".,")),
                    anchor="end", size=17, fill=GRAY)
        stats = box_stats(positive)
        if stats:
            draw_box(figure, x, y, positive, stats)
        else:
            figure.text((left + right) / 2, y + 5, "Solo costos cero", anchor="middle", size=20)
    figure.text(320, bottom + 78, "Escala X: log₁₀ · Cajas y bigotes de Tukey: costos positivos",
                anchor="middle", size=18)
    figure.text(320, bottom + 101, "Punto oscuro: máximo · 0: ejecuciones de costo cero",
                anchor="middle", size=18, fill=GRAY)
    return figure


def generate(rows, out, questions=range(1, 6)):
    variants = {
        "engine": ("4", "Costos por engine configurado"),
        "modelo": ("4", "Costos por familia de modelo observado"),
        "resultado": ("5", "Costos por conclusión"),
    }
    figures = []
    if 3 in questions:
        name = "boxplot_categoria"
        path = out / "rq3" / f"{name}.png"
        category_boxplot(grouped_costs(rows, "categoria")).save(path, name, check_layout=True)
        figures.append(("3", path, "analisis_consolidado.csv|workflow_classification.csv", PRINCIPAL,
                        f"{TOTAL_COST}|task_category|n|n_zero|pct_zero"))
    for kind, (rq, title) in variants.items():
        if int(rq) not in questions:
            continue
        for (sample, items), short, suffix in zip(samples(rows).items(), ("Principal", "Sensibilidad"), ("", "_sensibilidad")):
            name = f"boxplot_costo_por_{kind}{suffix}"
            groups = grouped_costs(items, kind)
            path = out / f"{name}.png"
            render(groups, title, f"{short} · n={len(items)} runs").save(path, name)
            figures.append((rq, path, "analisis_consolidado.csv", sample,
                            f"{TOTAL_COST}; positivos en cajas, ceros contados; grupo={kind}"))
    return figures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("analisis/output/analisis_consolidado.csv"))
    parser.add_argument("--out", type=Path, default=Path("analisis/figuras"))
    args = parser.parse_args()
    rows = apply_task_classification(read_csv(args.runs), read_csv(MODULE / "output" / REGISTER))
    generate(rows, args.out)


if __name__ == "__main__":
    main()
