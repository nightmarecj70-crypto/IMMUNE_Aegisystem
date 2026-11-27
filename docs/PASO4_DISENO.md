# Explicación de las piezas

## Entrada

validate_cases comprueba forma, tipos, etiquetas, IDs y límites de tamaño. No interpreta la etiqueta como autorización defensiva. El archivo se lee con límite de 1 MiB. El lote incluido se creó para exponer capacidades y limitaciones conocidas; no es ciego ni independiente, y no se eligió para inferir una tasa de protección.

## Análisis

evaluate llama al mismo analyze_structure del Paso 3 sin ejecutar muestras, importar sus módulos ni cargar pesos. Conserva señal y cobertura por separado: un resultado review puede tener limitaciones. Si status es incomplete o limitations no está vacío, se marca partial. La falta de una marca partial tampoco garantiza un análisis completo; la cobertura es autodeclarada por un analizador imperfecto.

## Recuento

summarize excluye del cuadro binario a los casos partial y a todas las etiquetas ambiguous. Registra cada exclusión por etiqueta, sin inventar TN. Los casos con señal y parcialidad siguen contándose aparte. review_cases_with_any_signal conserva un denominador fijo de todos los casos etiquetados review, mostrando señales aun si existen límites. No es una probabilidad de protección real.

silent_misses identifica muestras etiquetadas review sin señal ni advertencia de incompletitud. false_alarms lista controles con señal, aunque fueran parciales. counts_conclusive_only usa el nombre histórico del informe: significa sin limitaciones DECLARADAS, no una conclusión certificada. Cada detalle guarda etiqueta, razón, hash, resultado y duración, no el texto completo salvo extractos AST.

## Informe

render_html escapa todo texto variable con html.escape. No usa JavaScript, enlaces externos ni recursos remotos. El comando crea una carpeta única dentro de reports; cada corrida conserva JSON y HTML. El dataset_sha256 fija los bytes evaluados, pero no certifica autoría o verdad. No hay política activada ni escritura en Vault/SQLite.

## Defectos revelados y siguiente prioridad

P08: llamada eval en argumento por defecto no recorrida, aunque se evaluaría al definir la función. B05: constante a través de variable produce alerta por falta de propagación. B06: shell=True se señala aun con comando fijo benigno; reducir esta alerta de forma general requiere analizar semántica y entorno, no una lista blanca por ejemplo.

P05/P06/P07: ramas, bucles y métodos sin resolver. Antes de agregar capacidades habrá que definir cuáles se soportan y cuáles permanecerán parciales. Una mejora futura se medirá contra este lote fijo y otros nuevos, sin cambiar etiquetas para hacerla parecer mejor.

## Verificación de esta entrega

11 pruebas nuevas sobre recuentos, parcialidad con señal, ambigüedad, omisiones, escapes HTML, formatos, límites e inmutabilidad. 99 pruebas conservadas de ediciones anteriores. Aquí: 108 aprobadas, 2 omitidas. No se ejecutó ningún modelo GGUF ni malware. La generación y estructura de HTML se verificaron automáticamente; no se realizó una revisión visual en navegador en este entorno.
