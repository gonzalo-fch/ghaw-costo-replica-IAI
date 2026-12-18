# Índice de evidencia

Versión del dataset: `08e1a1b1+sha256:21bab63940fd4fc75b22eecc652f6afb4ac0943e1b134f4edaca2115a4a7d312`.

El [índice CSV](output/evidence_index.csv) registra el generador, las columnas de origen, las muestras y los filtros. El [manifiesto](output/analysis_manifest.json) registra los SHA-256 de los archivos de entrada y salida.

| Identificador | Pregunta | Archivos | CSV de origen |
| --- | --- | --- | --- |
| `fig:tarea` | RQ3 | [png](figuras/rq3/boxplot_categoria.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv), [`workflow_classification.csv`](output/workflow_classification.csv) |
| `fig:boxplot_costo_por_engine` | RQ4 | [png](figuras/boxplot_costo_por_engine.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:boxplot_costo_por_engine_sensibilidad` | RQ4 | [png](figuras/boxplot_costo_por_engine_sensibilidad.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:boxplot_costo_por_modelo` | RQ4 | [png](figuras/boxplot_costo_por_modelo.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:boxplot_costo_por_modelo_sensibilidad` | RQ4 | [png](figuras/boxplot_costo_por_modelo_sensibilidad.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:boxplot_costo_por_resultado` | RQ5 | [png](figuras/boxplot_costo_por_resultado.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:boxplot_costo_por_resultado_sensibilidad` | RQ5 | [png](figuras/boxplot_costo_por_resultado_sensibilidad.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:ccdf` | RQ1 | [png](figuras/rq1/ccdf.png) | [`rq1_ccdf.csv`](output/rq1_ccdf.csv) |
| `fig:comp` | RQ2 | [png](figuras/rq2/rq2_composicion_pct.png) | [`rq2_summary.csv`](output/rq2_summary.csv) |
| `fig:rq4_spearman` | RQ4 | [png](figuras/rq4/rq4_spearman.png) | [`rq4_correlations.csv`](output/rq4_correlations.csv) |
| `fig:rq4_matriz` | RQ4 | [png](figuras/rq4/rq4_matriz.png) | [`rq4_correlations.csv`](output/rq4_correlations.csv) |
| `fig:rq4_dispersion_actions` | RQ4 | [png](figuras/rq4/rq4_dispersion_actions.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:rq4_dispersion_tokens` | RQ4 | [png](figuras/rq4/rq4_dispersion_tokens.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:rq4_dispersion_solicitudes` | RQ4 | [png](figuras/rq4/rq4_dispersion_solicitudes.png) | [`analisis_consolidado.csv`](output/analisis_consolidado.csv) |
| `fig:rq5_media_mediana` | RQ5 | [png](figuras/rq5/rq5_media_mediana.png) | [`rq5_by_conclusion.csv`](output/rq5_by_conclusion.csv) |
| `fig:rq5_acumulado` | RQ5 | [png](figuras/rq5/rq5_acumulado.png) | [`rq5_by_conclusion.csv`](output/rq5_by_conclusion.csv) |
| `fig:rq5_costo_resultado` | RQ5 | [png](figuras/rq5/rq5_costo_resultado.png) | [`rq5_summary.csv`](output/rq5_summary.csv) |
| `fig:rq5_runs_y_costo` | RQ5 | [png](figuras/rq5/rq5_runs_y_costo.png) | [`rq5_summary.csv`](output/rq5_summary.csv) |
| `tab:tabla_auditoria_aic` | general | [md](tablas/tabla_auditoria_aic.md), [tex](tablas/tabla_auditoria_aic.tex) | [`audit_aic_summary.csv`](output/audit_aic_summary.csv) |
| `tab:tabla_auditoria_duracion` | general | [md](tablas/tabla_auditoria_duracion.md), [tex](tablas/tabla_auditoria_duracion.tex) | [`audit_duration_summary.csv`](output/audit_duration_summary.csv) |
| `tab:rq1` | RQ1 | [md](tablas/tabla_rq1.md), [tex](tablas/tabla_rq1.tex) | [`rq1_table.csv`](output/rq1_table.csv) |
| `tab:tabla_rq2` | RQ2 | [md](tablas/tabla_rq2.md), [tex](tablas/tabla_rq2.tex) | [`rq2_table.csv`](output/rq2_table.csv) |
| `tab:tarea` | RQ3 | [md](tablas/tabla_rq3.md), [tex](tablas/tabla_rq3.tex) | [`rq3_table.csv`](output/rq3_table.csv) |
| `tab:tabla_rq4` | RQ4 | [md](tablas/tabla_rq4.md), [tex](tablas/tabla_rq4.tex) | [`rq4_correlations.csv`](output/rq4_correlations.csv) |
| `tab:tabla_rq5` | RQ5 | [md](tablas/tabla_rq5.md), [tex](tablas/tabla_rq5.tex) | [`rq5_summary.csv`](output/rq5_summary.csv) |
| `tab:tabla_rq5_conclusion` | RQ5 | [md](tablas/tabla_rq5_conclusion.md), [tex](tablas/tabla_rq5_conclusion.tex) | [`rq5_by_conclusion.csv`](output/rq5_by_conclusion.csv) |
| `rq1:rq1_cost_thresholds:= 0` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_cost_thresholds:<= 0.1` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_cost_thresholds:<= 1` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_cost_thresholds:> 100` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_cost_thresholds:>= 0.1` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_cost_thresholds:>= 1` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_cost_thresholds:>= 100` | RQ1 | [csv](output/rq1_cost_thresholds.csv) | [`rq1_cost_thresholds.csv`](output/rq1_cost_thresholds.csv) |
| `rq1:rq1_repo_thresholds:<= 10` | RQ1 | [csv](output/rq1_repo_thresholds.csv) | [`rq1_repo_thresholds.csv`](output/rq1_repo_thresholds.csv) |
| `rq1:rq1_repo_thresholds:> 100` | RQ1 | [csv](output/rq1_repo_thresholds.csv) | [`rq1_repo_thresholds.csv`](output/rq1_repo_thresholds.csv) |
| `rq1:rq1_repo_concentration:1` | RQ1 | [csv](output/rq1_repo_concentration.csv) | [`rq1_repo_concentration.csv`](output/rq1_repo_concentration.csv) |
| `rq1:rq1_repo_concentration:2` | RQ1 | [csv](output/rq1_repo_concentration.csv) | [`rq1_repo_concentration.csv`](output/rq1_repo_concentration.csv) |
| `rq1:rq1_repo_concentration:5` | RQ1 | [csv](output/rq1_repo_concentration.csv) | [`rq1_repo_concentration.csv`](output/rq1_repo_concentration.csv) |
| `rq1:rq1_repo_concentration:10` | RQ1 | [csv](output/rq1_repo_concentration.csv) | [`rq1_repo_concentration.csv`](output/rq1_repo_concentration.csv) |
