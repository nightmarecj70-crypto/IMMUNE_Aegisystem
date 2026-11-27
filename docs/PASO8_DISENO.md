# Paso 8 — objetivo → construcción → archivos → pruebas → fallos

## Objetivo
Cerrar la preparación previa al laboratorio virtual con una referencia honesta del analizador determinista. No se exige una evaluación perfecta para probar mecanismos en una VM. La entrega no añade protección automática ni mejora el SLM.

## Qué se construyó
Una evaluación de transferencia sobre 24 fragmentos nuevos redactados por el mismo proyecto. Las etiquetas se escribieron antes de ejecutar el lote. Se preservaron después de observar los resultados; el analizador y el evaluador de cobertura conservan exactamente los bytes del Paso 7. Esto limita el ajuste a los resultados durante esta entrega, pero NO constituye una evaluación ciega, independiente ni representativa del mundo real. El autor ya conoce la arquitectura y sus límites.

## Archivos y piezas de código

- `examples/transfer_cases_v1.json`: 10 fragmentos que requieren revisión, 10 controles benignos y 4 ambiguos. Son texto, nunca scripts que haya que ejecutar. review significa operación que merece investigar, no infección confirmada. K04 describe un contrato benigno que el fragmento aislado no permite verificar.
- `examples/coverage_cases_v1.json`: los 20 casos originales, byte por byte sin cambios. Mantiene las etiquetas y motivos históricos.
- `examples/step8_manifest.json`: hashes de ambos lotes, code_structure.py y coverage_eval.py. Detecta cambios accidentales frente a esta copia. Quien puede modificar el manifiesto y el código puede reemplazarlos: no es firma digital ni autoprotección.
- `lab_vm_baseline.py`: herramienta nueva, sin dependencias externas. `verify_frozen` verifica el conjunto exacto de archivos y sus hashes antes del análisis. `build_report` evalúa los dos grupos por separado. `signal_accounting` incluye todos los casos por etiqueta, aun cuando sean parciales. `render_report` reutiliza el informe escapado y añade los recuentos completos. `write_report` crea carpetas únicas. `main` devuelve 0 si generó el informe, no si IMMUNE protege el equipo.
- `tests/test_vm_baseline.py`: 10 pruebas sobre alteración de archivos, contabilidad, escapes HTML, conservación de corridas y ausencia de ejecución de muestras. No son 10 pruebas de malware.
- `immune_local/code_structure.py` y `coverage_eval.py`: intactos. El CLI anuncia paquete 0.8.0; no significa que se haya modificado la lógica AST.
- `docs/STEP8_REFERENCE.json` y `.html`: corrida de referencia local. `STEP8_TESTS.txt` y `STEP8_RUN.txt`: salidas completas.
- `docs/PASO8_WSL.md`: instrucciones del usuario. `docs/VM_PLAN.md`: alcance y registro para la siguiente actividad.

## Cómo ejecutar
Desde la carpeta del proyecto: `python -m unittest discover -s tests -v`, después `python lab_vm_baseline.py`. No requiere ejecutar init ni configurar SLM. En WSL abrir con `explorer.exe reports`; en VM usar su explorador de archivos. Instrucciones completas en PASO8_WSL.md.

## Pruebas y resultado
195 pruebas: 193 aprobadas y 2 omitidas en Python 3.12.14. Una omisión corresponde al sandbox real, cuyo sondeo agotó su tiempo en este entorno; la otra al ClamAV real opcional. No se declara que el sandbox esté verificado aquí. En tu WSL pueden variar las omisiones. Las pruebas adicionales del Paso 8 pasaron. El informe HTML se verificó estructuralmente y contra sus datos; no se hizo una revisión visual de navegador en esta entrega.

El lote conocido mantiene 8/8 review con señal y B06 como falsa alarma. El lote nuevo presenta 6/10 review con señal, 4/10 sin señal, 3/10 controles con señal y 4 ambiguos excluidos de verdad binaria. Hay 11 casos parciales. En los 11 casos etiquetados sin límites declarados: tp4, fp2, tn3, fn2. No llamar “conclusivos” a estos casos como garantía de exhaustividad: ese nombre histórico del campo solo indica ausencia de límites declarados por el analizador.

## Análisis de fallos observados

| Casos | Qué ocurrió | Qué significa |
|---|---|---|
| V05, V06 | Sin señal, cobertura parcial | try y comprensiones quedan fuera del recorrido soportado. |
| V07, V08 | Sin señal ni límite declarado | os.system y builtins.eval no son reconocidos como operaciones sensibles por esta versión. Son dos omisiones silenciosas del lote. |
| K03 | Alerta sobre shell con comando fijo benigno | Política conservadora; falsa alarma en este control. |
| K09 | Alerta sobre división literal | El reconocedor de aritmética no incluye división. |
| K10 | Alerta en if False | Se inspecciona la sintaxis, no se demuestra alcanzabilidad. Es falsa alarma con cobertura parcial. |

No se modificó el analizador para ocultar esos errores. Se medirán de nuevo con la misma versión en la VM antes de elegir correcciones posteriores. SLM no ejecutado: no afirmar que el modelo aprendió o que detecta zero-days.

## Fallos de preparación y correcciones
La primera invocación de lab_vm_baseline.py se hizo desde la carpeta superior: Python no encontró el archivo. Se corrigió el directorio de trabajo; no hubo fallo del analizador por ello. Las instrucciones requieren un cd explícito. No hubo fallos de la suite tras añadir las nuevas pruebas. La omisión del sandbox y los errores de detección quedan registrados, no corregidos ni disimulados.

## Interpretación de los cuatro ejes
Protección: señales sintácticas, no bloqueo ni explotabilidad demostrada. Precisión: errores reportados por etiqueta y cobertura, sin tasa real. Facilidad: guía y un comando de evaluación; falta medir uso en VM. Ventaja: referencia comparativa del proyecto, sin demostrar superioridad a antivirus o analizadores externos.
