# Reproducción del análisis de costos

El módulo reconstruye tablas, figuras y evidencia de RQ1–RQ5 con GHAW-H v0.1.2 y la extracción congelada `08e1a1b1`. El campo `dataset_version` combina el identificador de la extracción y el hash del inventario. El manifiesto registra también los hashes de las decisiones de clasificación, del código y de los artefactos. [Inventario congelado](dataset_snapshot.json) · [Manifiesto](output/analysis_manifest.json)

## Entradas

| Archivo | Función |
| --- | --- |
| [Índice histórico de selección](../billing/dataset/workflows_index.csv) | Historiales de GHAW-H, orden, selección, disponibilidad, cantidad de ejecuciones y referencias Markdown. |
| [JSON congelados](data/) | Metadatos de cada workflow, intentos, facturación del agente y de Actions y detalle por job. |
| [Clasificación histórica](output/workflow_categories.csv) | Antecedente congelado con etiquetas, puntuaciones y motivos originales. |
| [Decisiones revisadas](clasificacion/decisiones.csv) y [taxonomía](clasificacion/taxonomia.csv) | Entradas versionadas para reproducir la clasificación activa. |
| [CSV principal](output/analisis_consolidado.csv) | Entrada alternativa para el modo CSV. |
| [CSV completo](output/analisis_consolidado_all.csv) y [jobs auditados](output/audit_duration_jobs.csv) | Entradas complementarias para cobertura y auditoría en el modo CSV. |

La selección histórica considera un workflow disponible por repositorio, siguiendo el orden alfabético de ruta registrado en el índice. La extracción conservó hasta 100 ejecuciones por workflow en una ventana de 90 días con fecha de referencia `2026-11-06T14:04:30.403815+00:00`. La unidad de extracción es `run_id`, con el mayor intento extraído si se repite. Un conflicto de datos para el mismo ID e intento detiene la consolidación. La unidad para clasificar es el par `(repo_full_name, workflow_path)`. [Extracción histórica](../billing/README.md)

## Muestras y procedimientos

- **Muestra principal.** Ejecuciones con AIC y AIC en USD finitos. Se preservan los costos cero y todos los extremos. Una celda vacía representa un dato ausente o una estadística indefinida.
- **Sensibilidad.** Excluye temporalmente las ejecuciones con más de 21.600 segundos acumulados entre sus jobs. La marca identifica duraciones excepcionales. La auditoría distingue las duraciones acumuladas de los intervalos individuales de jobs. RQ2 muestra ambos conjuntos. RQ3 conserva el contraste en sus CSV complementarios. RQ1 requiere `--sensitivity` para añadir el contraste estadístico a sus CSV detallados.
- **Costos.** Se preserva el total histórico estimado. Actions nocional agrega `ceil(segundos / 60) × tarifa USD/min` por job valorizado. Inferencia usa el factor histórico de 0,01 USD por AIC. La validación del total aplica una tolerancia absoluta de `1e-8 USD` por ejecución. El costo parcial registrado y la cobertura por job se conservan en los CSV de auditoría.
- **Descriptivos.** La desviación estándar es muestral, con estadística indefinida para una sola observación. El percentil `q` interpola linealmente en la posición `(n−1)q` del vector ordenado, con índice base cero. El rango intercuartílico es `Q3 − Q1`. Los CSV conservan la precisión de cálculo.
- **RQ1.** El costo acumulado por repositorio suma únicamente las ejecuciones analizadas del workflow seleccionado. La CCDF calcula `100 × #{costo ≥ x} / n` únicamente en la muestra principal. `pct_gt` representa el límite por la derecha de cada valor observado y determina el escalón hasta el valor siguiente. La escala horizontal es `log10(1 + x / 0.001 USD)` con etiquetas en USD. Los CSV detallados conservan intervalos, concentración y comparaciones con operadores explícitos.
- **RQ2.** La participación acumulada es `100 × suma del componente / suma del total` en ejecuciones con ambos componentes y total registrados. La participación individual se calcula para ejecuciones de costo total positivo. El CSV individual contiene ambos componentes y la tabla de respaldo usa dos decimales para las participaciones.
- **RQ3.** Las estadísticas y la fila total de la tabla se calculan sobre todas las ejecuciones correspondientes, incluyendo ceros. El boxplot usa únicamente costos positivos en escala logarítmica base 10. Dibuja cuartiles, mediana, bigotes de Tukey, todos los puntos externos y el máximo. Las etiquetas muestran el número total y la cantidad y proporción de ceros. El contraste `sin_dudosos` se calcula sobre asignaciones confirmadas.
- **RQ4.** Spearman es la correlación de Pearson entre rangos promedio para empates, sobre pares finitos por predictor y costo. Requiere al menos tres pares y variación en ambas series. Los agrupamientos por tarea emplean las decisiones activas.
- **RQ5.** Se distinguen éxito, no éxito y conclusión desconocida. Las participaciones de costo usan el costo disponible de cada subconjunto como denominador. Los análisis complementarios de Actions documentan disponibilidad histórica y cobertura del detalle de jobs.

## Clasificación de tareas

Se revisaron los workflows con ejecuciones extraídas mediante el nombre, la descripción, la definición Markdown de GHAW-H v0.1.2, las instrucciones conservadas y las salidas declaradas. Cada decisión responde al propósito principal de la automatización. Las salidas, como crear issues, sirven como evidencia del mecanismo de publicación. Las decisiones se fijaron con evidencia funcional antes de cruzarlas con la muestra de costos.

El CSV de decisiones registra el ID y el SHA-256 del Markdown revisado, propósito, justificación, estado y limitaciones. La reproducción lee esas decisiones. La caché local `billing/dataset_cache/source_markdown_file_snapshot.json` permite volver a inspeccionar los Markdown cuando está disponible. `Otros` agrupa propósitos aislados identificados. `Información insuficiente` registra casos sin evidencia para determinar el propósito. El generador publica los siguientes archivos:

- [Registro de clasificación activa](output/workflow_classification.csv)
- [Catálogo con ejemplos y cobertura](output/workflow_category_catalog.csv)
- [Transiciones desde la clasificación histórica](output/workflow_category_transitions.csv)
- [Asignaciones dudosas o insuficientes](output/workflow_categories_doubtful.csv)

## Ejecución y validación

Ejecute desde la raíz de `gaw_billing`. El módulo usa Python 3.10+ y la biblioteca estándar para cálculos y tablas. Las figuras se verificaron con CPython 3.10.12, CairoSVG 2.9.0, Pillow 12.2.0, Cairo 1.16.0 y DejaVu Sans. Las figuras de RQ1–RQ3 se exportan en PNG de 300 DPI. Las tablas LaTeX requieren `booktabs`.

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

El modo JSON verifica los hashes congelados y valida los artefactos en un directorio temporal antes de publicarlos. El modo CSV verifica los archivos proporcionados y escribe en un destino separado. Los CSV completo y de jobs permiten reproducir los resultados que requieren el universo de ejecuciones y los intervalos por job. `--rq N` escribe por defecto en `analisis/reproduccion/rqN/`.

| Evidencia | Ubicación |
| --- | --- |
| Selección y calidad del dato | [coverage.csv](output/coverage.csv), [auditorías de AIC y duración](output/) |
| RQ1 | [Tabla de referencia](tablas/tabla_rq1.tex), [CCDF](figuras/rq1/ccdf.png), [CSV detallados](output/) |
| RQ2 | [Tabla de respaldo](tablas/tabla_rq2.tex), [composición acumulada](figuras/rq2/rq2_composicion_pct.png), [CSV detallados](output/) |
| RQ3 | [Tabla de referencia](tablas/tabla_rq3.tex), [boxplot](figuras/rq3/boxplot_categoria.png), [CSV detallados](output/) |
| RQ4 y RQ5 | [Índice de evidencia](evidencia_resultados.md) |
| Integridad, procedencia y validaciones | [Índice CSV](output/evidence_index.csv), [manifiesto](output/analysis_manifest.json), [registro de validación](output/validation_log.json), [regresiones históricas](tests/historical_regression.json) |

`--verify` verifica los SHA-256 publicados en el manifiesto y comprueba el estado de validación. En el índice de evidencia, los identificadores del artículo enlazan con las salidas y con los CSV, filtros y generadores que las respaldan.
