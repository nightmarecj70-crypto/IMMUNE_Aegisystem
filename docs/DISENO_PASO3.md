# Diseño y límites del Paso 3

## 1. Análisis sin ejecución

`ast.parse` convierte texto Python en nodos. El inspector examina llamadas y sentencias en orden. No importa los módulos citados, no evalúa expresiones y no ejecuta comandos de la muestra. Alias directos como `action = eval` o `import pickle as pk` conservan una identidad simbólica; asignaciones desconocidas invalidan esa identidad. Los parámetros y asignaciones locales ocultan nombres externos.

Se reconocen tres familias: evaluación de código, deserialización con pickle y ejecución con subprocess. Esto no es un motor general de vulnerabilidades. Se asume la identidad nominal de módulos estándar, sin verificar qué biblioteca se resolvería durante una ejecución real.

Una cadena aritmética pequeña compuesta por números, suma, resta, multiplicación y signo se reconoce sintácticamente como control para eval. No se ejecuta ni se declaran seguras todas las constantes. No se propagan valores constantes guardados en variables; eso puede causar falsas alarmas.

Los condicionales, bucles, try, with, clases, comprensiones y lambdas no tienen análisis completo. Se informa cobertura parcial. No hay análisis interprocedimental, dependencias, objetos, importación dinámica, monkey patching, entorno real o explotación. Las reasignaciones globales y flujos complejos pueden producir omisiones o falsas alarmas. No es un comprobador formal.

## 2. Estados

- `review`: al menos una operación de las familias vigiladas requiere revisión.
- `no_supported_signal`: no hubo señal en el alcance soportado; jamás significa seguridad.
- `incomplete`: sintaxis, tamaño o construcciones que impiden completar el análisis sin señales ya encontradas.

`limitations` expone cobertura parcial incluso si aparece review. `safe` siempre es null.

## 3. Evidencia del SLM

Primero el conector anterior exige JSON válido y cita literal en su línea. Después `assess_evidence` contrasta la cita con el fragmento de una llamada señalada por AST en esa misma línea. No basta con que la cita aparezca en otra parte del archivo. Se mantiene cada hallazgo, respaldado o no, y su resultado individual.

`operation_matched` significa únicamente coincidencia de ubicación con una operación que el analizador señaló. Un modelo puede citar una operación correcta y explicar un riesgo equivocado. Por eso `reasoning_validated` siempre es false. No hay correspondencia semántica completa entre los textos libres risk/condition y la regla AST.

`unverified` conserva una hipótesis sin apoyo del analizador. No permite concluir que sea falsa ni que el archivo sea seguro. `not_assessed` se usa ante ausencia, error, salida inválida, inconclusión o falta de hallazgos del modelo. No se reparan citas ni se corrigen sus números de línea automáticamente.

## 4. Métricas honestas

El reporte mantiene cuatro columnas, cada una con `scored`, `total`, `counts` y `unscored`:

- baseline: filtro del Paso 2.
- structure: señales AST. Los incompletos sin operación se excluyen, no se llaman controles correctos.
- slm_raw: candidate cuenta como positivo; completed_no_finding como negativo; errores e inconclusos quedan sin puntuar.
- slm_operation_match: hipótesis con al menos una coincidencia de operación cuenta como positiva; completed_no_finding como negativa; hipótesis no respaldadas quedan sin puntuar, NO se convierten en TN.

No comparar solo los totales de TP/FP entre columnas con denominadores diferentes. No se presenta un híbrido como una mejora del SLM. Los aciertos AST son atribuibles al código determinista, no al aprendizaje del modelo. El tiempo AST se mide con reloj monotónico; el tiempo SLM incluye su llamada con verificación del modelo. Medir memoria pico y facilidad con usuarios sigue pendiente.

## 5. Evaluación

Ocho casos originales ya conocidos y ocho adicionales escritos por el proyecto. Estos últimos son variaciones de mecanismos conocidos, NO un holdout independiente. Se reportan aparte y se publican sus textos en lab_code_precision.py. No hay etiquetas de usuarios ni revisores externos verificados.

La implementación pasó 90 tests (2 omitidos). No se ejecutó el GGUF en el entorno del autor. Para repetir modelo real se usa tu WSL, dos hilos, límites y sandbox del paso anterior. Puede seguir respondiendo invalid_output si la cita no coincide; no se oculta ese fallo.
