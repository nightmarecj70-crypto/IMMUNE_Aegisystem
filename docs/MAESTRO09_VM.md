# IMMUNE · Plan maestro · Paso 9

## Objetivo → qué se construye

Relacionar señales AST observadas en ventanas distintas de un mismo archivo. Esta primera correlación usa proximidad de ubicaciones, no flujo de datos. Sirve para organizar evidencia de revisión, sin afirmar que dos operaciones interactúan o forman un ataque.

Una hipótesis requiere dos operaciones de códigos distintos, primeras observaciones en ventanas distintas y distancia entre sus inicios de hasta 4096 bytes. Solo se usan archivos cuyo procesamiento terminó completed dentro de un trabajo completed o completed_with_errors. Un archivo incomplete se excluye.

Los duplicados de solapamiento se identifican por archivo, código y rango de bytes idénticos. No se confunden con llamadas parecidas en otra ubicación. Cada relación conserva líneas, bytes, ventana de primera observación y límites de contexto. La deduplicación mantiene la primera ventana: puede omitir relaciones que solo aparecerían usando una observación duplicada posterior. Es una política explícita de esta versión.

## Archivos → propósito e integración

- `immune_local/event_correlation.py`: lee el manifiesto JSONL del Paso 7, valida estructura, secuencia, rangos y recuentos, excluye archivos incompletos, deduplica y relaciona metadatos.
- `lab_event_correlation.py`: demostración propia o lectura de un trabajo terminado indicado con --job. Genera un informe nuevo; conserva el informe original.
- `tests/test_master_correlation.py` y `scripts/validar_paso09.sh`: controles, relaciones, duplicados, entradas inválidas, exclusiones y presupuestos.

El núcleo previo, AST, fragmentador, procesos de lotes y conector SLM permanecen iguales. No hay dependencias nuevas ni se ejecuta el SLM. La carpeta nueva no incluye configuraciones privadas del Paso 8: no se necesitan para esta prueba y el modelo/motor existentes siguen en sus carpetas.

## Cómo ejecutar/probar en Ubuntu de tu VM

1. Extrae el ZIP. Mueve la carpeta immune_maestro_paso09 a Carpeta personal/proyectos. Conserva las anteriores.
2. Abre Terminal y ejecuta una línea a la vez, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso09
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso09.sh
python lab_event_correlation.py
```

Espera **23 tests y OK**. No necesitas iniciar el motor SLM, otra terminal o localhost.

La demostración crea dos archivos ficticios y solo los lee con el AST: uno contiene llamadas para revisión y el otro aritmética de control. Resultado esperado:

| Campo | Valor |
| --- | --- |
| status | completed |
| rows_checked | 3 |
| unique_operations | 2 |
| duplicate_operations_removed | 0 |
| hypotheses_count | 1 |
| samples_executed / slm_run / active_rules_changed | false / false / false |

La hipótesis contiene dynamic_execution_review en línea 1 y shell_or_unknown_options_review en línea 15, observadas en ventanas distintas. Distancia entre inicios: 155 bytes. Debe decir unverified_hypothesis, data_flow_validated false y partial_context true. No se demostró que usen la misma entrada.

3. Abre en Firefox `file://` seguido de la ruta absoluta Informe visual. El informe enumera las dos ubicaciones y conserva los límites. No hay código fuente en este informe.

## Usar tu trabajo anterior del Paso 7

Si conservas esa carpeta, ejecuta:

```bash
python lab_event_correlation.py --job "$HOME/proyectos/immune_maestro_paso07/reports/batch-master07-y7_dot2c"
```

Ese trabajo tenía una única operación en una única ventana: se espera **cero hipótesis**. Es correcto; no hay dos señales entre fragmentos que relacionar. Una ausencia de hipótesis tampoco declara seguridad. Si no existe la carpeta, usa únicamente la demostración anterior; no inventes una ruta.

Para otro trabajo, usa la ruta real de Trabajo que imprimió batch_immune.py. Espera a que termine antes de correlacionar. La herramienta procesa artefactos locales, no reabre el código original ni importa el modelo.

## Pruebas → análisis de fallos → correcciones

23 pruebas nuevas ejecutadas y aprobadas en desarrollo. La demostración corregida también se ejecutó. Las pruebas cubren rangos originales, control sin hipótesis, señales del mismo código/ventana/archivos distintos, umbral de distancia, duplicados reales de solapamiento, rechazo de trabajos cancelados/en curso, exclusión de archivos incompletos, recuentos y ubicaciones erróneas, claves JSON duplicadas, enlaces, presupuestos y ausencia de ejecución/reglas nuevas.

La primera demostración produjo una operación y cero hipótesis: el corte dejó la importación de subprocess fuera de la ventana de la llamada. El analizador no inventó esa identidad. Se ajustó solo la muestra benigna de la demostración para que ambos eventos tuvieran evidencia reconocida. No se cambió el AST para forzar una detección y no se corrigió la limitación de importaciones entre ventanas. El resultado posterior tiene dos operaciones y una hipótesis. No hubo fallos en las pruebas unitarias de esta entrega.

No se repitieron las suites anteriores sin cambios ni la inferencia del Paso 8. La validación en tu VM está pendiente.

## Límites reales

- Esto correlaciona observaciones estáticas por cercanía dentro del mismo archivo. No correlaciona eventos de ejecución, procesos, páginas web ni dependencias entre archivos. No hace análisis de flujo, alias entre ventanas o interpretación del razonamiento del SLM.
- Requiere manifiestos compatibles del Paso 7. Lectura JSONL acotada a 4 MiB y 65536 bytes por línea; resumen hasta 128 KiB; máximo 5000 operaciones únicas y 1000 hipótesis. Al superar un presupuesto se bloquea el resultado, no se presenta una lista parcial como completa. No se midió RSS ni temperatura.
- `completed` significa correlación procesada, no evidencia auténtica. Se comprueban schema, rangos y recuentos declarados, no el contenido original de las ventanas. SHA-256 documenta los artefactos leídos: un operador puede modificar ambos archivos coherentemente. No hay firmas ni autenticación del productor ni garantía de instantánea atómica frente a cambios hostiles.
- Los conteos excluyen archivos incompletos, pero sus registros igualmente deben ser estructuralmente válidos. Las señales con cobertura parcial conservan esa advertencia. La deduplicación no mejora la precisión de la detección subyacente.
- La cercanía puede producir hipótesis sobre operaciones legítimas sin relación. No autoriza bloqueo, cuarentena, eliminación, confianza o nuevas reglas. Zero_day_confirmed permanece false y safe permanece null.

Si aparece blocked, comparte error. Si aparecen cero hipótesis, revisa si había dos operaciones distintas en ventanas distintas; no fuerces el resultado cambiando etiquetas ni el manifiesto.
