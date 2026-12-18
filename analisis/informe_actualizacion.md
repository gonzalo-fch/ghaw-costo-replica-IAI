# Informe técnico de actualización del módulo de análisis

## Implementación

- `analysis_utils.py` centraliza estadísticos y aplica la clasificación revisada a las filas en memoria. `classify_workflows.py` convierte las decisiones versionadas en el registro, catálogo y matriz de transiciones. `build_consolidated_csv.py` documenta que el consolidado conserva los campos históricos.
- `analyze_rq1.py` calcula descriptivos por ejecución y repositorio, intervalos, concentración y comparaciones monetarias. `analyze_rq2.py` calcula composición acumulada e individual. `analyze_rq3.py` recalcula por tarea, workflow y subconjunto. `analyze_rq4.py` aplica las etiquetas activas en su entrada directa. `analyze_rq5.py` importa los estadísticos desde el módulo compartido.
- `plot_rq1_distribution.py`, `plot_comparisons.py` y `plot_boxplots.py` generan las tres figuras definitivas. `plot_support.py` exporta las figuras en PNG de 300 DPI. `generate_paper_tables.py` genera CSV, Markdown y LaTeX.
- `run_analysis.py` verifica las entradas, orquesta la reproducción y genera el manifiesto y el índice. `validate_analysis.py`, `test_replication.py` y `historical_regression.json` comprueban resultados y artefactos.
- Los generadores existentes se reutilizaron. Las nuevas entradas son [decisiones revisadas](clasificacion/decisiones.csv) y [taxonomía](clasificacion/taxonomia.csv).

## Resultados de RQ1

El costo acumulado fue **13.399,65 USD** en **3.625 ejecuciones**. La media por ejecución fue 3,6965 USD, la mediana 0,0917 USD y la desviación estándar muestral 29,0673 USD. Se conservaron 245 costos cero (6,76 %) y 49 duraciones acumuladas superiores a seis horas. [CSV por ejecución](output/rq1_summary.csv)

Entre los 107 repositorios, el costo acumulado medio del workflow seleccionado fue 125,2304 USD y la mediana fue 1,5921 USD. El máximo por ejecución fue 259,2120 USD y el máximo acumulado por repositorio fue 12.160,6720 USD. [CSV de descriptivos por repositorio](output/rq1_repo_summary.csv)

Hubo 3.267 ejecuciones con costo de hasta 1 USD y 47 con costo superior a 100 USD. 76 repositorios acumularon hasta 10 USD y 2 superaron los 100 USD. Los cinco repositorios con mayor costo concentraron 93,95 % del total (12.588,74 USD). [Comparaciones por ejecución](output/rq1_cost_thresholds.csv) · [Comparaciones por repositorio](output/rq1_repo_thresholds.csv) · [Concentración](output/rq1_repo_concentration.csv)

## Resultados de RQ2

| Conjunto | Ejecuciones | Costo positivo | Actions (USD) | Inferencia (USD) | Actions (%) | Inferencia (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Muestra completa | 3.625 | 3.380 | 12.261,83 | 1.137,82 | 91,51 | 8,49 |
| Sensibilidad | 3.576 | 3.331 | 101,20 | 1.137,82 | 8,17 | 91,83 |

[Respaldo con medias y medianas individuales](tablas/tabla_rq2.md) · [Participaciones por ejecución](output/rq2_individual.csv)

## Resultados de RQ3

### Clasificación histórica

| Categoría anterior | Workflows identificados | Workflows en muestra |
| --- | ---: | ---: |
| Código | 23 | 18 |
| Documentación | 14 | 13 |
| Issues/PR | 77 | 63 |
| Mantenimiento/Otros | 15 | 13 |

### Clasificación revisada y costos por ejecución

| Categoría revisada | Workflows identificados | Workflows en muestra | Ejecuciones | Media (USD) | Mediana (USD) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Documentación | 20 | 19 | 507 | 0,4483 | 0,1859 |
| Gestión de issues y PR | 26 | 23 | 983 | 12,4763 | 0,1093 |
| Diseño y revisión de código | 10 | 7 | 135 | 0,4692 | 0,1542 |
| Mantenimiento de código | 8 | 8 | 203 | 1,2655 | 0,0200 |
| Monitoreo e informes | 10 | 10 | 572 | 0,1198 | 0,0160 |
| Dependencias y versiones | 12 | 9 | 327 | 0,3295 | 0,1773 |
| Seguridad | 5 | 3 | 116 | 0,2159 | 0,2201 |
| Pruebas y diagnóstico | 18 | 11 | 293 | 0,4028 | 0,1883 |
| Asistencia general | 18 | 16 | 390 | 0,6872 | 0,2607 |
| Otros | 1 | 0 | 0 | — | — |
| Información insuficiente | 1 | 1 | 99 | 0,0060 | 0,0060 |
| Total | 129 | 107 | 3.625 | 3,6965 | 0,0917 |

[Registro de clasificación](output/workflow_classification.csv) · [Catálogo](output/workflow_category_catalog.csv) · [Matriz de transición](output/workflow_category_transitions.csv) · [Resultados por tarea y conjunto](output/rq3_summary.csv)

## Tablas y figuras

| Pregunta | Tabla LaTeX | Figura |
| --- | --- | --- |
| RQ1 | [tabla_rq1.tex](tablas/tabla_rq1.tex) | [PNG](figuras/rq1/ccdf.png) |
| RQ2 | [tabla_rq2.tex](tablas/tabla_rq2.tex) | [PNG](figuras/rq2/rq2_composicion_pct.png) |
| RQ3 | [tabla_rq3.tex](tablas/tabla_rq3.tex) | [PNG](figuras/rq3/boxplot_categoria.png) |

El índice de evidencia conserva `tab:rq1`, `fig:ccdf`, `fig:comp`, `tab:tarea` y `fig:tarea`. Las tres tablas se publican también en Markdown y CSV. [Índice de evidencia](evidencia_resultados.md)

## Archivos retirados

**Figuras previas de RQ1, incluidos los boxplots globales y Pareto**

- `figuras/boxplot_costo_global.png`
- `figuras/boxplot_costo_global_sensibilidad.png`
- `figuras/distribucion_costo_rq1.png`
- `figuras/rq1/rq1_anomalias.png`
- `figuras/rq1/rq1_boxplot_muestras.png`
- `figuras/rq1/rq1_distribucion_workflows.png`
- `figuras/rq1/rq1_histograma.png`
- `figuras/rq1/rq1_lorenz.png`
- `figuras/rq1/rq1_media_mediana.png`
- `figuras/rq1/rq1_pareto_repos.png`

**Comparaciones de RQ2 sustituidas por el gráfico de porcentajes acumulados**

- `figuras/rq2/rq2_composicion_categoria.png`
- `figuras/rq2/rq2_composicion_repo.png`
- `figuras/rq2/rq2_composicion_usd.png`
- `figuras/rq2/rq2_participacion_individual.png`

**Figuras de categorías de RQ3 sustituidas por el boxplot revisado**

- `figuras/boxplot_costo_por_categoria.png`
- `figuras/boxplot_costo_por_categoria_sensibilidad.png`
- `figuras/rq3/rq3_acumulado.png`
- `figuras/rq3/rq3_composicion.png`
- `figuras/rq3/rq3_frecuencia.png`
- `figuras/rq3/rq3_media_mediana.png`
- `figuras/rq3/rq3_media_sensibilidad.png`

**Tablas de presentación sustituidas por el inventario CSV de cobertura y los CSV complementarios**

- `tablas/tabla_cobertura.md`
- `tablas/tabla_cobertura.tex`
- `tablas/tabla_sensibilidad.md`
- `tablas/tabla_sensibilidad.tex`

**Redirecciones consolidadas en la guía de reproducción y el índice de evidencia**

- `analisisRQ.md`
- `resumen_general.md`

Se actualizaron en sus rutas las tres tablas de RQ1–RQ3 y la figura de composición de RQ2. La cobertura, las auditorías, el CSV de Lorenz y los demás CSV detallados siguen disponibles.

## Verificación

- `python3 -m unittest discover -s analisis/tests -v` ejecutó 14 pruebas con éxito.
- La ejecución completa desde JSON registró 91 aprobadas, 0 fallidas, 1 fuera de alcance. La comprobación omitida corresponde al contraste opcional de RQ1.
- Antes de retirar las exportaciones vectoriales, la ejecución completa con `--sensitivity` aprobó las 93 validaciones, incluida la regresión opcional de RQ1.
- Antes de retirar las exportaciones vectoriales, la ejecución completa desde CSV registró 92 aprobadas, 0 fallidas y 1 fuera de alcance. Los 91 hashes pasaron `--verify` en ambos modos. Los artefactos coincidieron entre modos, salvo el campo de procedencia del índice CSV.
- Las ejecuciones individuales de RQ1 con sensibilidad, RQ2 y RQ3 se verificaron antes de retirar las exportaciones vectoriales. Aprobaron 52, 43 y 49 validaciones, respectivamente, con cero fallos. Las ejecuciones individuales omiten regresiones de las preguntas que no se seleccionaron.
- Los dos consolidados y el inventario de jobs coinciden con los SHA-256 históricos. Se comprobaron las referencias históricas de RQ1 y RQ2 y las identidades de cobertura.
- En RQ4 se renovaron exclusivamente los resultados agrupados por tarea en `rq4_groups.csv` y `rq4_groups_samples.csv`. Los demás CSV, las tablas y las figuras de RQ4 y todos los artefactos de RQ5 conservaron sus hashes anteriores.
- Se verificaron visualmente las tres figuras y se validaron márgenes, superposición de rótulos y resolución. Las tablas se regeneraron desde los CSV y se cotejaron byte a byte. El entorno carecía de un compilador LaTeX para verificar la maquetación en el artículo.

## Comandos de reproducción

Desde la raíz de `gaw_billing`.

```bash
python3 analisis/scripts/run_analysis.py
python3 analisis/scripts/run_analysis.py --verify
python3 analisis/scripts/run_analysis.py --rq 1
python3 analisis/scripts/run_analysis.py --rq 1 --sensitivity
python3 analisis/scripts/run_analysis.py --rq 2
python3 analisis/scripts/run_analysis.py --rq 3
python3 analisis/scripts/run_analysis.py --from-csv analisis/output --dest /tmp/gaw-replica
python3 analisis/scripts/run_analysis.py --dest /tmp/gaw-replica --verify
python3 -m unittest discover -s analisis/tests -v
```

## Límites de la evidencia

- El registro contiene 6 asignaciones dudosas y 1 workflow con información insuficiente. En algunos casos, parte de la evidencia remite a instrucciones externas o dinámicas. La ficha de `githubnext/autoloop` describe un orquestador cuyo programa funcional efectivo no queda identificado en la definición revisada. [Registro de casos dudosos o insuficientes](output/workflow_categories_doubtful.csv)
- La extracción congelada carece de evidencia primaria de inferencia por ejecución y no permite separar la espera de aprobación de la ejecución efectiva en los intervalos excepcionales. Las estimaciones históricas se preservaron. [Auditoría de duración](output/audit_duration_anomalies.md) · [Auditoría de AIC](output/audit_aic.md)
- La revisión editorial se basó en la especificación recibida y sus valores de referencia. En esta copia local no se encontró el manuscrito de la Etapa 3 para comprobar la integración final.
