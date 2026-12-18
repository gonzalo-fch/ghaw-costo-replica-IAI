#!/usr/bin/env python3
"""Dibuja la CCDF empírica del costo estimado por ejecución."""

import argparse
from pathlib import Path

from analysis_utils import read_csv
from plot_support import BLUE, GRAY, GRID, INK, Figure, number_es, scale_cost


def ccdf_chart(curve):
    points = [(float(row["cost_usd"]), float(row["pct_ge"]), float(row["pct_gt"])) for row in curve]
    transform, ticks, upper = scale_cost([points[-1][0] * 1.08])
    left, right, top, bottom = 111, 601, 69, 322
    figure = Figure("", "", height=433, width_inches=3.5)
    figure.text(320, 32, "Distribución acumulada complementaria del costo",
                anchor="middle", size=19, weight="bold")

    def x(value):
        return left + (right - left) * transform(value) / upper

    def y(pct):
        return bottom - (bottom - top) * pct / 100

    for pct in range(0, 101, 25):
        figure.line(left, y(pct), right, y(pct), GRID)
        figure.text(left - 12, y(pct) + 7, pct, anchor="end", size=20)
    figure.line(left, top, left, bottom, INK)
    figure.horizontal_axis(x, ticks, top, bottom, "Costo estimado por ejecución (USD)", number_es,
                           left=left, right=right, font_size=20)
    figure.text(28, 194, "Ejecuciones con costo ≥ x (%)", anchor="middle", size=21, rotation=-90)
    figure.text(355, 407, "Escala X: log₁₀(1 + x / 0,001 USD)", anchor="middle", size=20, fill=GRAY)
    step = [(x(cost), y(pct)) for cost, at, after in points for pct in (at, after)]
    figure.path([*step, (right, y(0))], BLUE)
    for cost, pct, _ in (points[0], points[-1]):
        figure.dot(x(cost), y(pct), BLUE, radius=3, value=cost)
    return figure


def generate(out, figures):
    path = figures / "rq1" / "ccdf.png"
    ccdf_chart(read_csv(out / "rq1_ccdf.csv")).save(path, path.stem, check_layout=True)
    return [("1", path, "rq1_ccdf.csv", "principal", "cost_usd|n_ge|n|pct_ge|pct_gt")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analisis/output"))
    parser.add_argument("--out", type=Path, default=Path("analisis/figuras"))
    args = parser.parse_args()
    generate(args.results, args.out)


if __name__ == "__main__":
    main()
