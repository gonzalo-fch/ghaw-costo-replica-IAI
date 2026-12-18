# ghaw-costo-replica-IAI

Paquete de réplica del estudio **"¿Cuánto cuesta la automatización? Anatomía del costo de GitHub Agentic Workflows en repositorios públicos"** (versión del ramo, preguntas RQ1–RQ3).

Este repositorio reproduce las tablas, figuras y evidencia de las tres preguntas de investigación a partir de la extracción congelada (`08e1a1b1`) y de la clasificación de tareas versionada.

## Resumen de resultados

| Pregunta | Resultado principal |
| --- | --- |
| **RQ1 — Magnitud del costo** | 3.625 ejecuciones de 107 repositorios. Costo acumulado de 13.399,65 USD; media de 3,6965 USD y mediana de 0,0917 USD por ejecución. 245 costos cero (6,76%). El 1,30% de las ejecuciones (costo > 100 USD) concentró el 89,96% del total. |
| **RQ2 — Composición del costo** | En la muestra completa, GitHub Actions representó el 91,51% y la inferencia el 8,49%. Al excluir 49 ejecuciones de duración excepcional, la inferencia pasó al 91,83%. La participación individual mediana de la inferencia fue 69,78%. |
| **RQ3 — Costo por tipo de tarea** | Se identificaron 9 categorías de tareas (más "Información insuficiente"). Gestión de issues y PR presentó la mayor media (12,48 USD) y Asistencia general la mayor mediana (0,26 USD). |

Los importes son **costos estimados de referencia**, no cargos facturados.

## Estructura del repositorio

```text
.
├── README.md                       # Este archivo
├── analisis/
│   ├── README.md                   # Guía de reproducción detallada
│   ├── data/                       # JSON congelados por repositorio/workflow
│   ├── clasificacion/              # Taxonomía y decisiones de clasificación
│   ├── output/                     # CSVs consolidados y por pregunta
│   ├── figuras/                    # Figuras definitivas (rq1, rq2, rq3)
│   ├── scripts/                    # Scripts de análisis y gráficos
│   ├── tests/                      # Pruebas de réplica
│   ├── dataset_snapshot.json       # Inventario congelado
│   ├── evidencia_resultados.md     # Índice de evidencia
│   └── informe_actualizacion.md    # Informe técnico de la actualización
└── billing/
    ├── README.md                   # Contexto de la extracción
    ├── dataset/
    │   └── workflows_index.csv     # Índice histórico de selección
    └── dataset_cache/              # Snapshot de Markdown y repositorios
```

## Cómo reproducir

Requisitos: Python 3.10+. Los cálculos y tablas usan la biblioteca estándar; las figuras requieren CairoSVG/Pillow (detalle en `analisis/README.md`).

```bash
python3 analisis/scripts/run_analysis.py
python3 analisis/scripts/run_analysis.py --verify
python3 -m unittest discover -s analisis/tests -v
```

La guía completa (entradas, muestras, procedimientos, validación y comandos por pregunta) está en [`analisis/README.md`](analisis/README.md).

## Fuentes

- Dataset: **GHAW-H v0.1.2** — doi: [10.5281/zenodo.22084012](https://doi.org/10.5281/zenodo.22084012).
- Extracción congelada: commit `08e1a1b1`.
