# Billing — Extracción de costos

Este directorio contiene la **extracción** de datos de GitHub Agentic Workflows (gh-aw) y el cálculo de costos. La **extracción ya se ejecutó y está congelada**; no se vuelve a ejecutar. El análisis vive en [`../analisis/`](../analisis/).

## Estructura

```text
billing/
├── README.md          # esta guía
├── scripts/           # scripts de extracción
├── legacy/            # análisis legado de los 5 casos
├── docs/              # documentación del esquema y de las columnas
├── dataset/           # extracción anidada (solo workflows_index.csv versionado)
├── dataset_cache/     # caché local de HuggingFace (ignorado por git)
└── output/            # salidas del formato legado y CSV consolidados
```

## `scripts/` — extracción

| Archivo | Qué hace |
| --- | --- |
| [`build_billing_dataset.py`](scripts/build_billing_dataset.py) | Orquestador del conjunto completo: todos los repos, 1 workflow por repo, hasta 100 runs en 90 días. |
| [`from_dataset_to_billing.py`](scripts/from_dataset_to_billing.py) | Orquestador por caso: dataset → workflow → run → billing. |
| [`extract_run_billing.py`](scripts/extract_run_billing.py) | Motor: dado un `run_id`, descarga y calcula Actions + AIC. |
| [`extract_run_billing.ipynb`](scripts/extract_run_billing.ipynb) | Versión didáctica del motor, paso a paso. |
| [`merge_billing.py`](scripts/merge_billing.py) | Consolida el formato anidado y el legado en CSV. |

## `legacy/` — análisis legado de los 5 casos

| Archivo | Qué es |
| --- | --- |
| [`summarize_results.py`](legacy/summarize_results.py) | Reproduce las tablas del informe preliminar (RQ1–RQ3). |
| [`task_categories.csv`](legacy/task_categories.csv) | Mapa `run → categoría` de los 5 casos. |
| [`extraction_times.csv`](legacy/extraction_times.csv) | Tiempos de extracción de los 5 casos. |

El análisis vigente (RQ1–RQ3) está en [`../analisis/`](../analisis/).

## `docs/`

- [`docs/DOCUMENTACION_BILLING.md`](docs/DOCUMENTACION_BILLING.md) — definición de costos, procedencia de columnas, precios, AIC y eventos.
- [`docs/ESQUEMA_DATOS.md`](docs/ESQUEMA_DATOS.md) — estructura anidada y esquema de `output/jobs.json`.

## `dataset/` y `dataset_cache/`

- `dataset/` conserva la extracción anidada:
  ```text
  dataset/<owner>/<repo>/<workflow>/runs/run-<id>/{data,output}
  ```
  Solo se versiona `dataset/workflows_index.csv`; el resto es local y está ignorado por git.
- `dataset_cache/` es la caché local del dataset HuggingFace `pavtch/GHAW-H` (≈75 MB). También está ignorada por git.

La extracción está congelada en `origin/Billing-estructura-anidada` (`08e1a1b1`).

## `output/`

- `output/<owner>__<repo>/` — formato legado de los 5 casos: evidencia cruda y `billing_runs.csv` / `billing_jobs.csv`.
- `output/billing_runs_all.csv` y `output/billing_jobs_all.csv` — consolidados del formato legado.
- `output/resumen_resultados.md` — resumen generado por `legacy/summarize_results.py`.

El CSV consolidado del análisis vigente está en `../analisis/output/analisis_consolidado.csv`.

## Uso

```bash
# Cobertura: workflows y runs disponibles en la ventana, sin extraer
python billing/scripts/build_billing_dataset.py --all --list

# Conjunto completo: 1 workflow por repo, 100 runs, ventana de 90 días
python billing/scripts/build_billing_dataset.py --all --runs-per-workflow 100 --days 90

# Prueba acotada (un repo, pocos runs) sin llamar a gh-aw
python billing/scripts/build_billing_dataset.py --repo vaadin/flow --runs-per-workflow 5 --skip-ghaw

# Flujo legado por caso (escribe CSV por repositorio)
python billing/scripts/from_dataset_to_billing.py --repo vaadin/flow --workflow doc-bot

# Extractor directo para uno o varios runs
python billing/scripts/extract_run_billing.py --repo vaadin/flow 36728232182

# Consolidar (formato anidado + legado)
python billing/scripts/merge_billing.py

# Resumen legado de 5 casos
python billing/legacy/summarize_results.py
```

## Navegación

- Análisis vigente: [`../analisis/README.md`](../analisis/README.md)
- Resultados: [índice de evidencia](../analisis/evidencia_resultados.md)
- Cobertura: [inventario de selección generado](../analisis/output/coverage.csv)
