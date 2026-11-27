# Diseño y decisiones del Paso maestro 3

## Objetivo → implementación

Reducir falsas alarmas del AST sin crear permisos de ejecución ni eliminar la incertidumbre de cobertura. Se corrigen patrones generales del analizador, sin listas de excepciones para identificadores de casos.

1. **Aritmética literal acotada.** `constant_arithmetic` reconoce sintaxis de suma, resta, multiplicación, división, división entera, módulo y signos unarios con constantes numéricas. Conserva límites de 200 caracteres y 50 nodos. No llama a `eval`: usa `ast.parse`. Nombres, llamadas, atributos, potencias y constantes no numéricas continúan en revisión. Reconocer la sintaxis no verifica el resultado matemático: `12 / 0` puede fallar al ejecutarse y no recibe una certificación de seguridad.
2. **Booleanos literales.** Para `if True` y `if False`, se visita únicamente la rama posible. Se analiza la condición y se mantienen los límites conservadores de flujo. Ninguna condición variable, llamada, tupla, cero o cadena se interpreta como booleano conocido. Las reglas de ámbito local de Python se conservan aunque una asignación aparezca en una rama imposible.
3. **Shell sin excepción general.** K03 sigue siendo una falsa alarma según la etiqueta del laboratorio. `shell=True` mantiene revisión incluso con comando fijo: la sintaxis por sí sola no acredita intención, ejecutable ni contexto. No se declara corregido un caso que continúa alertando.

## Integración y referencias

`code_structure_current.py` es utilizado por la CLI `review-code` y por la caché de metadatos AST. `code_structure_step02.py` conserva exactamente la versión anterior; `transfer_audit.py` importa esa referencia para reproducir el Paso 2. `code_structure.py` conserva la referencia histórica previa, sin modificaciones.

La clave de política de la caché incluye el contenido del analizador activo. Una entrada creada con la implementación anterior deja de coincidir: no se reutiliza como resultado del Paso 3. No se añade confianza automática de dominios ni muestras.

El laboratorio verifica la huella del lote congelado de 24 casos y la de la referencia del Paso 2 antes de comparar. Publica además las huellas del analizador activo y los 20 contrastes. Las huellas verifican integridad local, no autoría ni independencia.

## Qué significan los recuentos

Los 24 casos contienen 10 de revisión, 10 controles y 4 ambiguos. Contando todos los controles, las alertas pasan de K03/K09/K10 a K03. Los 10 casos de revisión conservan señal. Siguen existiendo 11 casos con cobertura parcial.

Los conteos restringidos a casos sin límites declarados muestran TP=6, FP=1, TN=4, FN=0 después del cambio. Excluyen casos parciales y ambiguos; no deben confundirse con el conjunto completo ni con tasas reales. El informe muestra las dos contabilidades.

Los 20 contrastes adicionales fueron diseñados por el mismo proyecto para comprobar fronteras de estas correcciones. No constituyen casos ciegos, malware ni zero-days reales. Se mantienen separados del lote conocido.

## Límites

Este paso modifica el analizador determinista, no entrena el SLM. `active_rules_changed: false` se refiere a reglas promovidas automáticamente; `analyzer_changed: true` deja explícito que sí cambió el código analítico.

No confirma explotabilidad, procedencia de datos, seguridad de ejecutables, intención, despacho entre clases, efectos de llamadas desconocidas ni cobertura exhaustiva. No ejecuta las muestras, no detona malware, no elimina archivos y no amplía la protección del proceso. El siguiente Paso 4 medirá CPU, RAM y temperatura bajo carga cuando los sensores sean accesibles.
