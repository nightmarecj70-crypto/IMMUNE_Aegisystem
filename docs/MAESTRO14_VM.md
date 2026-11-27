# Paso 14 · Observar las llamadas desde fuera de la muestra

## Objetivo

Añadir evidencia externa a las cuatro pruebas benignas del Paso 13. La decisión del laboratorio debe usar las llamadas registradas por `strace`, no el JSON que imprime la muestra. Conservar la autorización por huella, la copia de solo lectura y todas las restricciones del sandbox.

## Qué se construye y qué cambia

- `immune_local/sandbox_trace.py`: ejecuta `strace` fuera del sandbox, sigue los procesos de arranque y resume operaciones seleccionadas. Reconoce el intérprete que inicia el lanzador autorizado y solo atribuye operaciones posteriores a una instalación exitosa de su filtro. No confunde los forks de bubblewrap con intentos de la muestra.
- `lab_sandbox_trace.py`: repite las cuatro muestras ficticias conocidas y comprueba eventos externos. No utiliza su stdout para aprobar la prueba.
- `tests/test_master_sandbox_trace.py`: 26 pruebas nuevas, incluida una integración real de `strace` y filtro sobre un auxiliar benigno.
- `scripts/validar_paso14.sh`: ejecuta las 26 nuevas y las 21 del Paso 13. Estas últimas se repiten porque cambia su punto de integración.
- Cambio mínimo en `immune_local/authorized_sandbox.py`: parámetro interno opcional `runner`. Por defecto mantiene el ejecutor anterior; el Paso 14 inyecta el monitor. La autorización, el perfil y los límites no cambian.

Los demás archivos Python anteriores se conservan. No se instala un módulo de kernel ni un servicio. El monitor es de espacio de usuario, sobre las ejecuciones autorizadas; no vigila toda la PC.

## Qué observa

| Caso ficticio | Evento requerido | Resultado requerido |
| --- | --- | --- |
| `control` | Apertura de escritura en `/work` | Retorno no negativo |
| `write_denied` | Apertura de escritura del señuelo protegido | `-1` y `EROFS`, `EACCES` o `EPERM` |
| `network_denied` | Conexión IPv4 a `192.0.2.1` | `-1` y `ENETUNREACH`, `EACCES` o `EPERM` |
| `process_denied` | fork/vfork/clone/clone3 del intérprete tras el filtro | `-1` y `EPERM` |

También resume intentos de ejecución nativa cuando aparecen. `EINPROGRESS` no acredita bloqueo. Un mensaje `denied: true` sin evento externo no aprueba nada.

La traza selecciona operaciones de archivo, red, procesos, seccomp y prctl; no todas las llamadas. El intérprete soporta llamadas divididas en líneas de inicio y reanudación, rechazando reanudaciones incompatibles. Los nombres de archivo no pueden fingir flags de escritura ni valores de retorno. Los eventos conservan roles de destino, no rutas completas de la muestra.

## Límites y privacidad

- Mismos límites del Paso 13: 5 segundos, 256 MiB virtuales y 8192 bytes combinados de stdout/stderr, entradas de solo lectura, proceso único y red separada.
- Traza temporal fuera del sandbox y no montada para la muestra. Lectura e interpretación hasta 1 MiB, 16000 filas, 4096 caracteres por fila y 64 eventos.
- El límite heredado de archivo del supervisor es 8 MiB para la traza mientras se escribe; una traza mayor de 1 MiB se rechaza íntegramente al resumir, no se interpreta un prefijo como observación completa.
- Después se elimina la traza cruda; el informe conserva huella SHA-256, tamaño y resumen. Las huellas locales no autentican autoría.
- El monitoreo añade coste y puede alterar tiempos. No comparar sus tiempos con el Paso 13 como si fueran iguales.

La observación no determina intención ni clasifica cualquier malware. No promueve reglas, añade confianza, confirma zero-days ni garantiza aislamiento frente al kernel compartido. La ejecución completa y una traza legible son requisitos de esta prueba, no certificados de seguridad.

## Preparación en Ubuntu de Hyper-V

1. Descarga `immune_maestro_paso14.zip` dentro de Ubuntu.
2. En **Archivos → Descargas**, clic derecho → **Extraer aquí**.
3. Mueve la carpeta que contiene `immune.py`, `lab_sandbox_trace.py`, `immune_local` y `tests` a `~/proyectos/immune_maestro_paso14`.
4. Ejecuta una línea cada vez en la terminal:

```bash
cd ~/proyectos/immune_maestro_paso14
ls lab_sandbox_trace.py tests/test_master_sandbox_trace.py
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
```

No uses `sudo` para ejecutar IMMUNE. No necesitas cambiar AppArmor ni descargar otro modelo.

## Comprobar strace

```bash
strace --version
strace -qq -e trace=execve /usr/bin/true
```

El segundo comando solo ejecuta el control benigno `true`. Debe mostrar `execve(...) = 0` sin errores de `ptrace`. No crea muestras ni modifica configuración.

Si falta el comando, instala únicamente esa dependencia:

```bash
sudo apt update
sudo apt install strace
```

Si aparece `Operation not permitted`, conserva el mensaje y no desactives controles globalmente. La VM ya permitió trazas en pruebas anteriores, pero esta configuración debe comprobarse otra vez porque ahora se integra al nuevo perfil.

## Ejecutar pruebas pertinentes

```bash
bash scripts/validar_paso14.sh
```

Se esperan dos bloques: **26 pruebas y OK**, después **21 pruebas y OK**. El primer bloque incluye una prueba real con `strace`; no se omite automáticamente si no puede ejecutarse. El segundo verifica la compatibilidad del cambio de integración del Paso 13.

## Ejecutar demostración con observación externa

```bash
python lab_sandbox_trace.py --execute-benign
```

La opción autoriza ejecutar copias de las cuatro muestras ficticias incorporadas. Se esperan:

- `status: passed_own_fixtures` en el informe principal.
- Cuatro casos con `external_event_check_passed: true`.
- `sample_stdout_used_for_decision: false`.
- Cada resultado con `observation_completed: true`.
- En `trace`: `status: observed`, `filtered_interpreter_count: 1` y eventos con retorno/errno coherentes con la tabla.
- Señuelo y copia intactos; ninguna regla o confianza activada.

`trace.status: observed` solo acredita atribución y lectura de operaciones seleccionadas; un conjunto vacío no aprueba los casos que requieren un evento. `observation_completed` también exige que la copia termine correctamente con su lanzador.

## Ver el informe

La terminal muestra `Informe visual:`. En **Archivos → carpeta personal → proyectos → immune_maestro_paso14 → reports**, abre la carpeta `trace-master14-...` más reciente y después `report.html`. No necesitas localhost ni la extensión.

El JSON completo permanece junto al HTML. Solo se guardan los cuatro scripts ficticios y el informe; las copias internas y la traza temporal se descartan al cerrar el contexto.

## Si falla

- `not_validated`: al menos un caso no cumple el evento esperado. Comparte `case`, `external_event_check_passed`, `result.status`, `diagnostic` y `trace`.
- `unavailable`: falló el probe de bubblewrap; no se intentó ejecutar la copia.
- `execution_error`: falló strace, el lanzador o el programa. La salida de error puede indicar falta de permiso `ptrace`.
- `trace.status: not_collected`: no se produjo traza; no se declara observación exitosa.
- `trace.status: inconclusive`: no se atribuyó el intérprete/filtro, quedaron llamadas pendientes, hubo formato no admitido o se excedió un presupuesto. No se fuerza el resultado a aprobado.
- `timeout` o `incomplete`: el supervisor mantiene el cierre y los límites; registros parciales no aprueban el caso.

No reemplaces la traza por stdout para hacer pasar las pruebas. Si cambió el formato de strace, comparte el resumen de error antes de modificar el intérprete. No ejecutes programas desconocidos ni malware real.

## Resultados reales de desarrollo

**25 pruebas unitarias nuevas aprobadas**, más **21 pruebas de regresión del Paso 13 aprobadas**. La prueba adicional real de strace fue ejecutada y **falló por restricción del entorno**: `PTRACE_TRACEME: Operation not permitted`. No se presenta como aprobada ni se elimina: sigue activa en el script para la VM.

La demostración completa aquí quedó `not_validated`: el probe de bubblewrap no pudo completar y las copias no se ejecutaron. El funcionamiento completo con trazas reales dentro del sandbox está pendiente de validar en tu VM. Las pruebas con trazas sintéticas y dobles comprueban interpretación y manejo de fallos, no sustituyen esa integración.

La corrección de integración conserva el ejecutor predeterminado. Los formatos incompletos se rechazan; no se relajaron las restricciones del sistema para ocultar el fallo de ptrace.

## Referencia técnica

[Manual oficial de strace](https://github.com/strace/strace/blob/master/doc/strace.1.in). La configuración concreta entregada usa `-f`, salida temporal `-o` y selección limitada de llamadas; no activa trazado global ni modifica llamadas.
