"""Casos unitarios para cómputos reproducibles y política de datos faltantes."""

import json
import math
import operator
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from analysis_utils import ACTIONS_COST, TOTAL_COST, apply_task_classification, as_float, percentile, run_outcome, samples, summarize
from analyze_rq1 import ccdf, concentration, threshold_rows
from analyze_rq2 import composition
from analyze_rq4 import rank, spearman
from analyze_rq5 import cost_rows, outcome_summary
from audit_data_quality import elapsed_seconds
from build_consolidated_csv import actions_coverage, consolidate, historical_sample, quality_fields
from generate_paper_tables import latex, pair_table
from plot_boxplots import box_stats


class StatisticsTests(unittest.TestCase):
    def test_summary_extremes_and_zero(self):
        sample = summarize([0, 2, 4, 100, None, "NaN", math.inf])
        self.assertEqual(sample["n"], 4)
        self.assertEqual(sample["n_zero"], 1)
        self.assertEqual(sample["mean"], 26.5)
        self.assertEqual(sample["median"], 3)
        self.assertEqual(sample["p25"], 1.5)
        self.assertEqual(sample["p75"], 28)
        self.assertEqual(sample["iqr"], 26.5)
        self.assertAlmostEqual(sample["std"], math.sqrt(7211 / 3))
        self.assertEqual(sample["max"], 100)
        self.assertIsNone(summarize([None])["mean"])
        self.assertIsNone(percentile([], .99))

    def test_ccdf_ties_zeros_and_tail(self):
        points = list(ccdf([0, 0, 2, 2, 999]))
        self.assertEqual([row["count_at_cost"] for row in points], [2, 2, 1])
        self.assertEqual([row["probability_ge"] for row in points], [1, .6, .2])
        self.assertEqual(list(ccdf([])), [])
        self.assertEqual(list(ccdf([0, 0]))[0]["probability_ge"], 1)

    def test_monetary_thresholds_distinguish_exact_boundaries(self):
        values = [0, .1, 1, 100, 200]
        rows = list(threshold_rows(values, [(">", operator.gt, 100), (">=", operator.ge, 100),
                                            ("<=", operator.le, 1)]))
        self.assertEqual([row["n"] for row in rows], [1, 2, 3])
        self.assertAlmostEqual(rows[1]["sum_usd"], 300)
        self.assertAlmostEqual(rows[2]["pct"], 60)

    def test_concentration_ceil_and_ties(self):
        rows = [{"run_id": str(i), TOTAL_COST: value, "duration_anomaly": i == 2}
                for i, value in enumerate([0, 20, 20, 10])]
        metrics = concentration(rows)
        self.assertEqual(metrics["top_1_n"], 1)
        self.assertEqual(metrics["top_10_share"], .4)
        self.assertEqual(metrics["anomaly_run_share"], .25)
        self.assertEqual(metrics["anomaly_cost_share"], .4)
        self.assertIsNone(concentration([])["top_1_share"])

    def test_spearman_average_ranks_and_pairwise_missingness(self):
        self.assertEqual(rank([7, 1, 1, 2]), [4, 1.5, 1.5, 3])
        rows = [{"x": x, "y": y} for x, y in [(1, 2), (1, 2), (4, 12), (9, float("inf"))]]
        self.assertEqual(spearman(rows, "x", "y"), {"n": 3, "rho": 1})
        self.assertIsNone(spearman(rows, "x", "absent")["rho"])
        self.assertIsNone(spearman([{"x": 1, "y": i} for i in range(3)], "x", "y")["rho"])

    def test_boxplot_draws_all_fliers(self):
        fliers = list(range(100, 551))
        data = [1] * 2000 + fliers
        self.assertEqual(box_stats(data)[-1], fliers)
        self.assertIsNone(box_stats([]))


class DataTests(unittest.TestCase):
    def test_missing_cost_is_not_zero(self):
        for value in ("", None, "inf", "-inf", "nan"):
            self.assertIsNone(as_float(value))
        rows = [
            {ACTIONS_COST: 2, "aic_usd": 6, TOTAL_COST: 8},
            {ACTIONS_COST: 0, "aic_usd": 0, TOTAL_COST: 0},
            {ACTIONS_COST: "", "aic_usd": 3, TOTAL_COST: 3},
        ]
        data = composition(rows)
        self.assertEqual(data["n_complete"], 2)
        self.assertEqual(data["n_missing_actions"], 1)
        self.assertEqual(data["zero_total"], 1)
        self.assertEqual(data["pct_aic"], 75)
        self.assertEqual(data["share_n"], 1)
        self.assertIsNone(composition([rows[-1]])["actions_sum"])

    def test_actions_coverage_and_aic_zero_with_usage(self):
        jobs = [
            {"duration_seconds": 15, "rate_usd_per_min": .006, ACTIONS_COST: .006},
            {"duration_seconds": 17, "rate_usd_per_min": None, ACTIONS_COST: None},
        ]
        observed = actions_coverage(jobs, .006, False)
        row = {"aic": 0, "aic_usd": 0, ACTIONS_COST: .006, TOTAL_COST: .006, "ai_request_count": 1}
        quality = quality_fields(row, observed)
        self.assertEqual(quality["aic_status"], "zero_with_usage")
        self.assertFalse(quality["actions_cost_known"])
        self.assertEqual(quality["partial_actions_usd"], .006)
        self.assertIsNone(actions_coverage(jobs[:1], .006, True)["actions_known_usd"])
        self.assertIsNone(actions_coverage([], 0, False)["actions_known_usd"])
        self.assertEqual(actions_coverage(jobs[:1], .006, False)["actions_known_usd"], .006)

    def test_classification_join_keeps_snapshot_columns_and_cost(self):
        keys = {"repo_full_name": "owner/repo", "workflow_path": ".github/workflows/task.md"}
        row = {**keys, "task_category": "Código", TOTAL_COST: "12.5"}
        review = {**keys, "task_category": "Documentación", "doubtful": "False"}
        classified = apply_task_classification([row], [review])
        self.assertEqual(classified[0]["task_category"], "Documentación")
        self.assertFalse(classified[0]["task_category_doubtful"])
        self.assertEqual(classified[0][TOTAL_COST], row[TOTAL_COST])
        self.assertEqual(row["task_category"], "Código")
        with self.assertRaises(KeyError):
            apply_task_classification([row], [])

    def test_samples(self):
        rows = [
            {"aic": 0, "aic_usd": 0, "duration_anomaly": "True"},
            {"aic": .5, "aic_usd": .005, "duration_anomaly": "False"},
            {"aic": None, "aic_usd": None, "duration_anomaly": "False"},
        ]
        principal = historical_sample(rows)
        self.assertEqual(principal, rows[:2])
        self.assertEqual(list(samples(principal).values()), [rows[:2], rows[1:2]])

    def test_run_conclusion(self):
        rows = [
            {"status": "completed", "conclusion": "success", TOTAL_COST: 2, "failed_jobs_count": "1"},
            {"status": "completed", "conclusion": "skipped", TOTAL_COST: 3},
            {"status": "completed", "conclusion": None, TOTAL_COST: 5},
            {"status": "in_progress", "conclusion": "failure", TOTAL_COST: None},
        ]
        self.assertEqual([run_outcome(row) for row in rows], ["success", "non_success", "unknown", "unknown"])
        summary = outcome_summary(cost_rows(rows, TOTAL_COST))
        self.assertEqual(summary["total_cost"], 10)
        self.assertEqual(summary["pct_non_success_cost"], 30)
        self.assertEqual(summary["n_partial_failure"], 1)

    def test_duplicate_id_latest_attempt_and_conflict(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "data.json"
            doc = {"runs": [{"run_id": 1, "run_attempt": i, "event": str(i)} for i in (2, 1)]}
            path.write_text(json.dumps(doc))
            rows, _, _, duplicates = consolidate([path])
            self.assertEqual(rows[0]["run_attempt"], 2)
            self.assertEqual(duplicates, 1)
            doc["runs"].append({"run_id": 1, "run_attempt": 2, "event": "conflict"})
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "conflicto"):
                consolidate([path])

    def test_time_intervals(self):
        self.assertIsNone(elapsed_seconds("", "2026-11-06T10:01:00Z"))
        self.assertEqual(elapsed_seconds("2026-11-06T10:00:00Z", "2026-11-06T10:01:00Z"), 60)


class TableTests(unittest.TestCase):
    def test_display_precision_and_tex_escaping(self):
        data = [
            {"sample": "principal_con_outliers", "pct": "0.187123"},
            {"sample": "sensibilidad_sin_outliers", "pct": "0.1991"},
        ]
        rows = pair_table(data, [("Costo (%)", "pct", 2)])
        self.assertEqual(rows, [["Costo (%)", "0.19", "0.20"]])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "tabla_test.tex"
            latex(path, "A & B", "source.csv", ["Indicador", "P", "S"], rows)
            rendered = path.read_text()
            self.assertIn(r"\caption{A \& B}", rendered)
            self.assertIn(r"Costo (\%) & 0.19 & 0.20 \\", rendered)
            self.assertIn(r"\label{tab:tabla_test}", rendered)


if __name__ == "__main__":
    unittest.main()
