# Paso 12 · Memoria durante análisis por lotes en Linux

## Objetivo

Medir el pico de memoria residente del auxiliar AST mientras analiza el repositorio ficticio de 2 MiB del Paso 11. Repetir la carga en procesos nuevos con límites de espacio virtual de 128 y 256 MiB. Conservar el núcleo anterior y distinguir claramente memoria medida de presupuesto solicitado.

## Qué se construye y cómo se integra

- `immune_local/batch_memory.py`: utiliza la misma creación de muestras y contabilidad del Paso 11 y llama al analizador por lotes existente. El auxiliar lee su propio `getrusage(RUSAGE_SELF)` y `getrlimit(RLIMIT_AS)` al inicio y después de cada repetición. No depende de adivinar PIDs ni leer `/proc` desde otro espacio de nombres.
- `lab_batch_memory.py`: ejecuta los dos perfiles consecutivamente, guarda informes y devuelve un estado no exitoso si falta medición o contabilidad.
- `tests/test_master_memory.py`: verifica unidades, límites efectivos, mediciones incompletas y dos auxiliares reales pequeños.
- `scripts/validar_paso12.sh`: ejecuta únicamente las 18 pruebas nuevas.

La integración es optativa mediante el laboratorio. No cambia el motor del Paso 11, el conector SLM, SQLite ni las reglas. No inicia un demonio ni modifica Hyper-V, AppArmor o permisos del sistema.

## Preparación dentro de la VM Ubuntu

1. Descarga `immune_maestro_paso12.zip` desde esta conversación, dentro de Ubuntu.
2. En **Archivos → Descargas**, haz clic derecho sobre el ZIP y selecciona **Extraer aquí**.
3. Mueve la carpeta que contiene `immune.py`, `lab_batch_memory.py`, `immune_local` y `tests` a `proyectos` dentro de tu carpeta personal. El destino debe ser `~/proyectos/immune_maestro_paso12`, sin una carpeta duplicada dentro de ella.
4. Abre una terminal y ejecuta cada línea por separado:

```bash
cd ~/proyectos/immune_maestro_paso12
pwd
ls lab_batch_memory.py tests/test_master_memory.py
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
```

No uses `sudo`. No necesitas descargar modelos ni reducir la RAM asignada a la VM. Los límites se aplican a auxiliares nuevos, no a Ubuntu entero.

## Probar las piezas nuevas

```bash
bash scripts/validar_paso12.sh
```

Resultado esperado: **18 pruebas y OK**. No hace falta repetir las pruebas anteriores sin un cambio o fallo que lo justifique.

## Ejecutar la medición

```bash
python lab_batch_memory.py
```

La terminal queda ocupada hasta terminar. Cada perfil procesa 16 archivos de 128 KiB, tres veces. Son dos repositorios sintéticos idénticos en carpetas separadas, 4 MiB de fuente en disco en total. Las operaciones sensibles son texto: nunca se ejecutan ni importan las muestras. Los informes tampoco contienen código fuente completo.

Cada auxiliar tiene un plazo total de 90 segundos para sus tres repeticiones, prioridad `nice +10` y los presupuestos de fragmentos e informes del Paso 11. El plazo no incluye creación previa y verificación posterior de huellas. No existe una garantía de porcentaje de CPU ni de temperatura.

Comprueba:

- Estado principal `status: completed` y `ram_measured: true`.
- Dos elementos en `profiles`: `requested_virtual_memory_mb` de 128 y 256.
- En ambos: `status: completed`, `memory_limit_verified: true`, `source_unchanged: true`.
- Tres elementos en `runs` con `accounting_valid: true`.
- Cuatro lecturas en `measurements.snapshots`: inicio (`after_runs: 0`) y después de cada repetición.
- Un `worker_peak_rss_mib` positivo para cada perfil.

## Interpretar la memoria correctamente

| Campo | Qué significa |
| --- | --- |
| `worker_peak_rss_mib` | Máximo RSS del proceso auxiliar durante su vida, según Linux; incluye arranque, importaciones y análisis. |
| `process_lifetime_peak_rss_kib` | Valor original de `ru_maxrss`, en KiB en Linux. |
| `process_lifetime_peak_rss_mib` | Conversión a MiB: KiB divididos entre 1024. |
| `address_space_soft_bytes` / `address_space_hard_bytes` | Límites efectivos de espacio de direcciones virtuales leídos dentro del auxiliar. |
| `requested_virtual_memory_mb` | Presupuesto configurado; no es RAM consumida ni reservada. |
| `memory_limit_verified` | Las lecturas completas confirman los límites efectivos esperados. |
| `ram_measured` | Existe medición válida del pico residente del auxiliar; no de todo el sistema. |

`ru_maxrss` es un máximo histórico, por eso sus valores no bajan. Un pico que se mantiene entre repeticiones no demuestra ausencia de fugas. Incluye páginas compartidas y no representa memoria exclusiva del AST. No incluye el SLM, memoria residente del supervisor, caché de archivos del sistema ni el host Windows. La huella completa de IMMUNE requiere otras mediciones.

Todas las ventanas siguen siendo de cobertura parcial cuando hay fragmentación: completar la carga no resuelve el flujo entre ventanas ni certifica detección. Este laboratorio tampoco demuestra que la aplicación completa funcione en un celular o equipo con 2 GB.

## Abrir el informe

La terminal imprime `Informe visual:` y su ruta. En **Archivos → carpeta personal → proyectos → immune_maestro_paso12 → reports**, abre la carpeta `memory-master12-...` más reciente y haz doble clic en `report.html`.

También puedes pegar `file://` seguido de la ruta real en el navegador. No hace falta localhost, Chrome ni vincular la extensión. `report.json` contiene la evidencia y cada subcarpeta `profile_128` / `profile_256` conserva sus resúmenes y lecturas.

## Fallos y correcciones

- `TimeoutError`: el auxiliar agotó el plazo y su grupo se termina. El perfil queda `incomplete`; no se declara aprobado con lecturas parciales.
- `worker_measurements_or_accounting_incomplete`: el auxiliar terminó con error o faltan mediciones/registros. Comparte `worker_exit_code`, `reason`, `runs` y `measurements` si aparecen. Puede haber insuficiente memoria virtual; no se convierte en una medición de cero.
- Un perfil completo y otro incompleto mantiene el informe principal incompleto.
- Si la carga predeterminada no termina, puedes comprobar una carga menor:

```bash
python lab_batch_memory.py --files 4 --file-bytes 65536 --runs 2
```

Esto verifica esa carga menor, no sustituye el resultado original. Para repetir los mismos datos con más tiempo:

```bash
python lab_batch_memory.py --timeout-seconds 180
```

No relajes las comprobaciones ni conviertas un límite virtual en supuesto consumo físico. No modifiques el núcleo para ocultar un fallo del laboratorio. Si `cd` o `tests` falla, corrige la ubicación y activa el entorno antes de continuar.

## Pruebas ejecutadas en desarrollo

18 pruebas aprobadas. Carga predeterminada completada en ambos perfiles, tres repeticiones por perfil, límites efectivos verificados y muestras intactas. Pico RSS observado: **15.75 MiB** en cada auxiliar en esta ejecución. Es una cifra del entorno de desarrollo; no un requisito ni una predicción para tu VM.

No se encontraron fallos en las comprobaciones ejecutadas. Se conservaron todos los archivos Python anteriores sin modificaciones. La verificación en tu VM queda pendiente hasta recibir tus resultados. No se ejecutaron muestras, SLM ni malware real.
