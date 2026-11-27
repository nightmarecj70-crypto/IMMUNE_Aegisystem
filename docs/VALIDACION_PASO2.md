# Hallazgo, corrección y evidencia

## Problema observado por el usuario

La inferencia real anterior terminaba con candidate, pero el campo review mezclaba aviso GPU, banner, prompt, texto generado y estadísticas. El texto era repetitivo, estaba cortado y contenía afirmaciones incorrectas. Exit code cero no basta para aceptar un análisis.

## Corrección

Separar stdout/stderr, usar ejecución por lotes y un esquema con máximo dos hallazgos. Validar campos exactos, cierre JSON, decisión, líneas y citas. Las salidas mal formadas no generan hipótesis. Esto no demuestra razonamiento correcto: un modelo puede citar bien e interpretar mal.

## Pruebas y resultados

Se conservan las 34 pruebas anteriores y se añaden 19 casos. El test antiguo del SLM ahora entrega JSON simulado conforme al contrato. Se simula la inferencia, pero la separación de pipes y el límite de stderr se ejercitan con subprocesos reales benignos.

Resultado: 53 pruebas, 51 aprobadas, 2 omitidas (sandbox real no disponible aquí, ClamAV real opcional). Sin fallos en la ejecución de la suite. El registro exacto está en TEST_RESULTS.txt. No hubo descarga ni ejecución de modelo GGUF en este entorno. La compatibilidad del motor, la inferencia real y sus ocho resultados quedan pendientes de la ejecución en WSL descrita en la guía.

## Medidas y límites

Protección: no se amplía a procesos/sitios nuevos; se evita aceptar salidas inválidas como hipótesis. Precisión: a medir con la comparación, sin prometer mejora. Facilidad: comandos completos, configuración automática sin red y salida JSON legible. Ventaja: debe demostrarse frente al mismo filtro sobre los mismos casos, con cobertura y tiempo visibles.

El conjunto de ocho ejemplos no es independiente, no estima eficacia en el mundo real, no demuestra vulnerabilidades explotables ni novedad. No asigna un porcentaje comercial de protección. No se ocultan errores de inferencia ni se cuentan como controles correctos.
