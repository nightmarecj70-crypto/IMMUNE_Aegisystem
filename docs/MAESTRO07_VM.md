# IMMUNE · Plan maestro · Paso 7

## Objetivo → qué se construye

Procesar una selección explícita de archivos Python locales por ventanas, de forma secuencial y en segundo plano. La lectura usa el módulo del Paso 6; cada ventana pasa por el analizador AST ya existente. No se ejecuta ni importa el código de las muestras.

El supervisor inicia un auxiliar con tiempo y memoria virtual limitados. El auxiliar consume un fragmento, analiza, escribe un registro y pasa al siguiente. No acumula el proyecto completo en RAM. Se solicita una prioridad menor y se añade una pausa de 10 ms entre ventanas; esto no certifica consumo térmico ni fluidez en todos los equipos.

## Archivos → propósito e integración

| Archivo nuevo | Función |
| --- | --- |
| `immune_local/batch_analysis.py` | Conectar fragmentación y AST; registrar señales, límites y ubicaciones originales. |
| `batch_immune.py` | Iniciar un trabajo, consultar estado, solicitar cancelación y generar informes. |
| `tests/test_master_batch.py` | Casos benignos de análisis, límites, errores y procesos reales auxiliares. |
| `scripts/validar_paso07.sh` | Ejecutar solo las pruebas nuevas. |

Los archivos anteriores del núcleo y el fragmentador se conservan. No hay dependencias nuevas. No se conectan ClamAV, SLM, cuarentena o reglas de confianza en este paso.

## Cómo ejecutar/probar en la VM

1. Descarga y extrae el ZIP. Mueve la carpeta `immune_maestro_paso07` a `Carpeta personal/proyectos`. Conserva las carpetas anteriores.
2. Abre Terminal con Ctrl+Alt+T. Ejecuta una línea a la vez, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso07
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso07.sh
python batch_immune.py demo
```

La preparación debe decir prepared. Las pruebas nuevas: **25 tests y OK**. No hace falta repetir la verificación completa del Paso 5 ni iniciar otra terminal para la demostración.

La demostración crea tres archivos ficticios propios, nunca los ejecuta y espera a que termine su trabajo. Aquí produjo:

| Resultado | Valor |
| --- | --- |
| status | completed |
| Archivos procesados | 3, todos completed |
| chunks | 5 |
| windows_with_signal | 1 |
| partial_windows | 3 |
| parse_error_windows | 2 |
| samples_executed / slm_run / active_rules_changed | false / false / false |
| coverage_complete | false |

El control aritmético no genera señal. El ejemplo de eval genera revisión. El tercer archivo contiene una cadena larga que se corta entre ventanas: esos cortes impiden analizar dos ventanas como Python válido y se registran como errores de parseo. El trabajo puede terminar completed y conservar límites de análisis: completed solo significa que la ejecución terminó.

3. Para abrir el informe, copia la ruta de Informe visual. En Firefox de la VM escribe `file://` seguido de esa ruta absoluta. No hay localhost en esta entrega.

## Comprobar que la terminal queda disponible

Después de la demostración, ejecuta:

```bash
python batch_immune.py start --file examples/code_sample.txt
```

`start` imprime **Trabajo:** con una carpeta absoluta y devuelve la terminal inmediatamente. Seleccionar ese ejemplo para análisis no lo ejecuta.

Copia la ruta de Trabajo. Sustituye la ruta entre comillas en estos comandos por la que realmente apareció; las comillas ayudan si hay espacios:

```bash
python batch_immune.py status --job "/ruta/absoluta/que/aparecio"
```

Puede decir queued, running o completed. Repite status si todavía está en curso. Un ejemplo corto puede terminar antes de que alcances a consultar: es normal. Para varios archivos, repite `--file ruta` en el mismo comando start.

Para solicitar cancelación de un trabajo en curso:

```bash
python batch_immune.py cancel --job "/ruta/absoluta/que/aparecio"
python batch_immune.py status --job "/ruta/absoluta/que/aparecio"
```

La cancelación es cooperativa entre ventanas. Solicitarla no significa que ya ocurrió. Si el trabajo terminó antes, conserva su resultado final; si se interrumpió, el estado será cancelled. El supervisor corta el auxiliar al vencer su tiempo. No se usa el PID para cancelar, evitando actuar sobre un PID reutilizado.

## Informes y significado

- `result.json` y `report.html`: resumen y estados. El resumen se sustituye de forma atómica.
- `windows.jsonl`: registro por ventana, con índices, huellas, códigos y ubicaciones. No contiene el código fuente ni expresiones originales. Líneas desde 1; bytes desde 0, final exclusivo.
- `config.json`: rutas locales seleccionadas y configuración, dentro de la carpeta privada del trabajo. Estos datos permanecen locales. `file_index` corresponde al orden de esas rutas.
- `completed_with_errors`: al menos un archivo no pudo leerse completo. Revisar `files[].status` antes de aceptar sus registros: los de un archivo incomplete son provisionales.
- `incomplete`: el auxiliar falló o agotó recursos/tiempo; no aceptar los registros parciales como una ejecución completada.
- `cancelled`: detenido por solicitud; los resultados no abarcan todos los archivos.

## Pruebas → análisis de fallos → correcciones

Se ejecutaron 25 pruebas nuevas en desarrollo, incluidas creación y finalización de un trabajo real en segundo plano, cancelación real, tiempo límite real y ejecución posterior de un nuevo trabajo. La demostración de tres archivos también se ejecutó. La ejecución en tu VM está pendiente. No se repitió toda la suite anterior sin cambios.

La primera corrida encontró un error en el auxiliar de pruebas: enviaba pause_seconds dos veces al comprobar un valor inválido. Se corrigió el auxiliar para establecer la pausa predeterminada solo si no se proporcionó. Después, las 25 pruebas pasaron. Los errores de parseo de la demostración son una limitación registrada de los cortes, no un resultado ocultado ni un caso marcado como seguro.

Si aparece ERROR de ruta, comprueba `pwd`. Si el informe dice incomplete, revisa reason; no cambies el estado a mano. Si dice completed_with_errors, revisa los estados por archivo. No se interpretan errores como ausencia de amenazas.

## Límites actuales

Solo se admiten archivos locales seleccionados: hasta 32 por trabajo, UTF-8 sin NUL, 64 MiB por archivo, sin enlaces simbólicos según el fragmentador. No se recorren repositorios ni se analiza DOM. Los ejemplos se leen como texto Python, no como programas a ejecutar.

Por defecto: ventanas 8192 bytes, solapamiento 512, máximo global 2000 ventanas, informe JSONL hasta 4 MiB y 45 segundos por auxiliar. `--timeout-seconds` permite de 1 a 300; el límite de memoria virtual solicitado al auxiliar es 512 MiB, no una medición de RSS del conjunto. Son límites del proceso auxiliar, no aislamiento bubblewrap; la muestra no se ejecuta. Las comprobaciones de tiempo y CPU usan los límites ya existentes del runtime.

Los cortes pueden impedir parsear funciones o perder importaciones, alias y dependencias. Una ventana válida tampoco demuestra contexto completo. El solapamiento puede repetir una señal: windows_with_signal cuenta ventanas, no vulnerabilidades únicas. No se correlacionan archivos, no se deduplican señales, no se concede confianza ni se confirma un zero-day. No se garantiza que la PC no se caliente.

La detección de cambios de archivo conserva los límites del Paso 6: no es una instantánea atómica frente a un atacante concurrente. Si se apaga la VM o muere el supervisor, un resumen puede quedar queued/running: no interpretarlo como aprobado; iniciar un trabajo nuevo. Este CLI no instala un servicio persistente ni ofrece recuperación tras reinicio.
