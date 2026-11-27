# Paso 2 · diseño, auditoría y límites

## Objetivo y archivos

Las cuatro omisiones V05–V08 se reproducen contra `code_structure.py` congelado.
Los 24 casos conservan bytes, IDs y etiquetas; su hash se verifica antes de
comparar. La referencia antigua queda intacta para no reescribir resultados.
`code_structure_current.py` es la nueva implementación explícita. El núcleo
se integra por sus dos puntos de uso: `cli.review-code` y `result_cache`.
Los laboratorios históricos conservan el import del analizador original.

## Cambios de código

### Excepciones

`inspect_try` recorre cuerpo, tipos/manejadores, else y finally. Registra
`exception_flow_not_resolved`: no decide qué excepción ocurre ni qué rama se
alcanza. Las asignaciones de rutas alternativas invalidan alias inciertos.
`LocalBindings.visit_ExceptHandler` incluye el nombre de excepción: si una
función usa `except ... as eval`, ese nombre local no es el builtin eval.
Se incluye TryStar si la versión de Python lo soporta.

### Comprensiones

`inspect_comprehension` recorre iterable, destino, condiciones y expresión.
Los destinos ocultan nombres en el ámbito local de la comprensión. No se
propagan esos destinos al ámbito exterior. El primer iterable se analiza antes
de ligar su destino. Diccionarios incluyen clave/valor; generadores se tratan
como posibles operaciones, no como ejecuciones confirmadas. NamedExpr/walrus
invalida alias afectados, también fuera del ámbito, con limitación explícita.
Las llamadas desconocidas impiden conservar constantes con confianza injustificada.
Se mantiene `comprehension_flow_not_resolved`: cantidad, rutas, efectos externos
y evaluación diferida del generador no quedan demostrados por el recorrido.

### Operaciones reconocidas

- `os.system` → `os_system_review`, también alias importado/local.
- `builtins.eval/exec` → misma política de ejecución dinámica existente.
- Parámetros y reasignaciones que ocultan esos nombres no se atribuyen a funciones
  estándar. La resolución de importaciones sigue siendo sintáctica; no verifica
  el módulo real en disco ni manipulación dinámica de atributos.

### Caché e integración

La huella de política incluye la nueva implementación, además de filtros y
código de caché. Instalar la nueva versión invalida las claves anteriores, sin
reinterpretar una entrada vieja como análisis nuevo. Se conserva el límite FIFO
existente; no se introduce LRU todavía. El CLI `scan` sigue siendo filtros/ClamAV;
`review-code` y `review-cached` son las rutas estructurales actualizadas.
La promoción automática de hipótesis sigue desactivada. Cambiar el analizador
manualmente sí cambia la lógica de detección; no se oculta con `active_rules_changed`.

## Informes y todos los denominadores

`transfer_audit.build_report` evalúa el mismo dataset con ambos analizadores,
conserva huellas, posiciones, operaciones, limitaciones y notas por caso.
`accounting` incluye todos los review, controles y ambiguos, aunque sean parciales.
El resumen histórico de 11 casos no incluye los parciales: TP 4→6, FP 2→2,
TN 3→3, FN 2→0. Estos once NO representan el total del conjunto.
En los diez controles completos del lote hay tres señales: K03, K09 y K10;
K10 no aparece en esos dos FP porque está marcado como parcial. Esto se explica
sin ocultarlo ni cambiar su etiqueta.

HTML escapa contenido y usa estilos locales. JSON y HTML se crean en una carpeta
nueva privada; no se sobrescriben informes de corridas anteriores. Los hashes
locales no prueban autoría ni impiden que el dueño reescriba la evidencia.

## Límites que permanecen

- Los mismos casos conocidos guiaron las correcciones: no son un conjunto ciego.
- 10/10 señales review no significa 100% de malware detectado. Las etiquetas
  dicen "revisar", no "malware". Cuatro review siguen teniendo cobertura parcial.
- Hay once casos parciales y cuatro ambiguos en total. No se resuelve flujo
  interprocedimental, alcance efectivo de llamadas, importaciones reales ni
  procedencia confiable de todos los datos.
- With, Match y lambdas siguen limitados. Las ramas inalcanzables no se podan.
- K03 (shell fijo), K09 (división literal) y K10 (if False) siguen siendo falsas
  alarmas del lote. Su reducción corresponde al Paso 3, con nuevos contrastes.
- Límite 12000 bytes; todavía no hay fragmentación masiva (Paso 6).
- El SLM no se carga ni mejora con estas pruebas. No hay nuevos modelos,
  reglas ejecutables aprendidas, detonación arbitraria ni protección zero-day certificada.
