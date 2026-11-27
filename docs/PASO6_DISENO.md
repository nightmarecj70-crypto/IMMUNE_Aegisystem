# Diseño del Paso 6

## Recorrido del flujo

inspect_flow añade control_flow_not_resolved para todo if o bucle. En if, inspecciona la condición y visita cuerpo y else con copias separadas del entorno. elif aparece como otro if dentro de else y se recorre igual. flow_body conserva una pila de etiquetas (if_body, if_else, loop_body, loop_else), almacenada como flow_context en cada operación.

En bucles se invalidan antes de recorrer los nombres que puedan escribirse en ellos: no se asume que un valor inicial continuará en otra iteración. Se inspeccionan condición o iterable y una vez cada bloque. No se simulan iteraciones. El target de for oculta su identidad anterior. La invalidación sobre el iterable también es conservadora y puede perder señales o precisión; no es un análisis formal.

Al salir, invalidate_writes invalida nombres asignados, borrados, importados o definidos en cualquier ruta. No se propaga un alias desde una rama hacia otra ni se afirma que una constante sobrevivió al flujo. Se descartan constantes previas. Este comportamiento puede generar falsas alarmas o dejar llamadas sin resolver: limitations lo comunica, sin reclamar cobertura completa.

## Qué significa una señal

Una operación dentro de if False o for sobre una lista vacía puede ser reportada porque no se hace análisis de alcanzabilidad. Cada operación incluye execution_confirmed false. Encontrar sintaxis de eval no prueba que se ejecute, que la entrada sea atacable ni que exista un zero-day.

El contexto de flujo está en analysis.operations de after.json. Clases, try, with, match, comprensiones, lambdas y análisis entre funciones siguen fuera del alcance completo. No se amplía automáticamente la política de contención.

## Métricas

Un review puede ser parcial: el evaluador excluye todo resultado con limitations de counts_conclusive_only. Por eso P05 y P06, aunque ahora tengan señal, no incrementan tp en esa tabla. El progreso se ve en review_cases_with_any_signal (7/8) y signals_with_partial_coverage (2).

La tabla de once casos sin límites declarados no cambia. Siete casos siguen parciales. P07 no queda resuelto. Los textos originales del lote siguen iguales byte por byte para conservar comparabilidad; el HTML los marca como motivos históricos, no descripción actual de las carencias.

## Verificación y fallos

22 pruebas nuevas para rama true/else/elif, llamadas en condiciones e iterables, while, else de bucle, async for, anidamiento, ramas inalcanzables, bucles vacíos, no contaminación entre ramas, invalidación de constantes y sombreado del target. También verifica que una señal parcial no se cuente como análisis completo y que solo P05/P06 cambien en el lote fijo.

Primera ejecución: 156 tests, un fallo y dos omitidos. La prueba histórica de rama esperaba incomplete. La versión final exige review más control_flow_not_resolved; no relaja la prohibición de declararlo seguro. Resultado final: 154 aprobados, dos omitidos. No se usó el SLM ni malware.

El HTML se comprobó estructuralmente y mantiene escape de textos; no se revisó visualmente en un navegador aquí. La copia baseline_step5 y el conjunto se verificaron idénticos a los originales. El lote es conocido del mismo proyecto: no es holdout independiente ni certificación.
