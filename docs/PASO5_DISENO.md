# Explicación del Paso 5

## Valores por defecto

Al entrar en una definición de función, el inspector recorre args.defaults y args.kw_defaults antes de establecer los parámetros locales. Esto refleja el ámbito de definición usado para sus valores por defecto. Detecta llamadas sensibles aunque estén allí y no en el cuerpo. Para funciones dentro de construcciones todavía no recorridas, como clases, sigue existiendo cobertura parcial.

No se asume que un parámetro mantiene su valor por defecto cuando se llame a la función: puede ser sustituido por el llamante. Tampoco se ejecuta ninguna expresión de la muestra.

## Constantes

El entorno simbólico anterior guardaba nombres de operaciones (por ejemplo eval). Ahora permite también tuplas internas ('literal', texto) para cadenas de hasta 200 caracteres. literal obtiene un literal directo o uno guardado previamente en un nombre. constant_arithmetic solo reconoce la sintaxis aritmética limitada anterior, sin evaluarla.

Una asignación directa o copia simple de una constante se puede seguir. No se calculan concatenaciones ni expresiones arbitrarias. No se aplica la excepción a todas las cadenas: una cadena que contiene una llamada o cualquier sintaxis fuera de la aritmética permitida continúa señalándose.

Reasignaciones desconocidas, asignaciones aumentadas y borrados invalidan ese nombre. Las ramas no resueltas y las llamadas invalidan conservadoramente todos los literales del entorno. Una expresión de asignación := también invalida constantes y declara su límite. Se prefiere perder una optimización antes que mantener un valor de procedencia incierta.

## Ámbitos

El cuerpo de una función no hereda constantes externas, porque pueden cambiar antes de su ejecución. Los parámetros no se fijan por sus valores por defecto. Solo nuevas asignaciones directas dentro de ese cuerpo pueden establecer una constante local conocida.

El análisis no es formal ni interprocedimental. No modela todos los efectos de Python, closures, mutaciones, importaciones dinámicas ni alias complejos. No garantiza ausencia de falsos negativos. Conserva las limitaciones documentadas del Paso 3.

## Comparación

baseline_step4.py conserva exactamente el código anterior. lab_code_progress evalúa ambos analizadores sobre el mismo objeto de datos, sin cambiar etiquetas. Solo presenta una transición si cambia signal o partial. Guarda before.json, after.json, comparison.json y report.html en una carpeta única persistente.

La tabla binaria usa los once casos sin límites declarados y con etiqueta definida. La ausencia de límites declarados no demuestra completitud. El denominador de review_cases_with_any_signal es siempre ocho. La mejora de este lote es atribuible a estas dos correcciones deterministas, no al SLM ni a aprendizaje autónomo.

## Pruebas y fallos encontrados

Primera ejecución: 134 pruebas, 2 fallos, 2 omitidas. Los fallos eran test_silent_miss_counted_as_fn y test_conservative_false_alarm_visible, que usaban P08 y B05 para comprobar el recuento de defectos. Esos defectos ya no aparecían en el nuevo analizador. En vez de borrar los tests, se fijó su dependencia al analizador del Paso 4. Los tests de transición nuevos exigen P08 y B05 como únicos cambios del lote.

Resultado final: 132 pruebas aprobadas, 2 omitidas. Hay casos para valores por defecto de funciones síncronas y asíncronas, parámetros por palabra clave, parámetros que ocultan nombres, constantes locales, copias, reasignación, incremento, borrado, llamadas desconocidas, ramas y constantes externas. No ejecutan código de muestras.

El HTML se comprobó estructuralmente y escapa las transiciones mediante html.escape; no se revisó visualmente en un navegador aquí. No se ejecutó un modelo real. El tiempo de la comparación es orientativo, no un benchmark independiente.

## Qué sigue pendiente

B06 (shell=True con comando fijo), ramas/bucles/clases y llamadas interprocedimentales no resueltas. La puntuación cero en omisiones sobre once casos no equivale a detección universal. Conservar el informe del Paso 4 y el nuevo permite auditar estos cambios.
