# Paso 24 · Presupuestos 2/4 GB y VM de recursos reducidos

## Objetivo
Medir una carga benigna integrada de AST por ventanas, SQLite y lector del panel bajo dos límites de espacio virtual. Comprobar por separado la carga cuando la VM realmente tenga 2 o 4 GB asignados. Los presupuestos se expresan como 2048 y 4096 MiB, equivalentes a 2 y 4 GiB.

## Qué se construye e integración
- `immune_local/low_memory.py`: consulta /proc/meminfo, inicia auxiliares consecutivos con RLIMIT_AS, mide pico RSS de cada auxiliar y verifica resultados completos. Reutiliza motores AST, laboratorio SQLite y lector del panel existentes.
- `lab_low_memory.py`: genera report.json/report.html y permite verificar el tamaño de memoria visible al Linux invitado mediante --expected-vm-mib.
- `tests/test_master_low_memory.py`: 22 pruebas con datos ficticios, fallos de resultado, límites incoherentes y cambios del tamaño VM.
- `scripts/validar_paso24.sh`: pruebas nuevas y medición inicial.

No se modifica código Python previo. Cada auxiliar procesa 4 archivos ficticios (512 KiB totales), repite el AST tres veces, ejecuta la medición SQLite y consulta un informe. Las muestras se leen como texto, nunca se ejecutan. Los límites reales de espacio virtual se verifican desde el propio auxiliar. La carga no intenta llenar RAM ni provoca deliberadamente un OOM.

RSS máximo de vida del proceso y espacio virtual son magnitudes distintas. El límite de 4096 MiB de un proceso puede establecerse en una VM de 2048 MiB: no reserva 4 GB físicos. Los dos auxiliares son consecutivos, no simultáneos. Las lecturas del sistema antes/después no son monitorización continua ni medición del host Windows. MemTotal con un margen de 75–105% permite memoria reservada por el kernel; no acredita configuración de Hyper-V.

## 1. Preparar y probar sin cambiar aún la VM
Descarga el ZIP en Ubuntu. Extrae la carpeta completa en Carpeta personal → proyectos. En la terminal:

```bash
cd ~/proyectos/immune_maestro_paso24
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso24.sh
```

Esperado: 22 pruebas OK y status process_profiles_completed. Ambos perfiles deben mostrar completed, measurements_valid: true y source_unchanged: true. Esto valida límites de proceso, no una máquina de 2 GB. No necesitas repetir las suites de SQLite o sandbox sin modificaciones.

## 2. Configurar la VM Hyper-V a 4 GB reales
Estos pasos se hacen en Windows, no dentro de la terminal Ubuntu.

1. Guarda tu trabajo en Ubuntu. Detén paneles/servidores propios con Ctrl+C.
2. Usa el menú superior derecho de Ubuntu → Apagar/cerrar sesión → Apagar. Espera a que termine. No uses la opción de corte forzado de Hyper-V.
3. En Windows abre Inicio y busca “Administrador de Hyper-V”. Ábrelo.
4. Selecciona tu PC en la columna izquierda. En el centro selecciona tu VM Ubuntu. Su estado debe ser Desactivado/Off, no Guardado/Saved.
5. Clic derecho sobre la VM → Configuración/Settings.
6. En la lista Hardware de la izquierda selecciona Memoria/Memory, no Firmware.
7. Anota o toma una captura de su configuración anterior para poder restaurarla.
8. Desmarca “Habilitar memoria dinámica/Enable Dynamic Memory”. En RAM de inicio/Startup RAM escribe 4096 MB. Pulsa Aplicar y Aceptar.
9. Clic derecho VM → Iniciar, luego Conectar. Entra en Ubuntu.

Si la VM no está apagada y el ajuste está deshabilitado, vuelve al paso 2. No elimines la VM ni reinstales Ubuntu.

## 3. Ejecutar con 4 GB en la VM
Cierra otras aplicaciones de Ubuntu mientras mides. No cierres la terminal. Puedes abrir el navegador después para leer el informe.

```bash
cd ~/proyectos/immune_maestro_paso24
source venv/bin/activate
free -h
python lab_low_memory.py --expected-vm-mib 4096
```

Esperado: vm_size_observed_and_workload_completed y visible_vm_size_matches_requested: true. No se vuelven a ejecutar las 22 pruebas: solo cambia el entorno y se repite la carga pertinente. El informe registra MemTotal, MemAvailable y swap visible; swap puede intervenir y no se desactiva automáticamente.

## 4. Repetir con 2 GB en la VM
Apaga Ubuntu normalmente y repite los pasos de Hyper-V, esta vez con memoria dinámica desmarcada y Startup RAM = 2048 MB. Arranca Ubuntu. Evita tener Firefox abierto durante la medición.

```bash
cd ~/proyectos/immune_maestro_paso24
source venv/bin/activate
free -h
python lab_low_memory.py --expected-vm-mib 2048
```

Esperado: vm_size_observed_and_workload_completed y ambos perfiles completed. Los informes de 2 y 4 GB quedan en carpetas diferentes; conserva ambos. No es necesario ejecutar el SLM con la VM reducida en esta prueba.

Si Ubuntu de escritorio no arranca o queda poco usable con 2 GB, no lo marques aprobado. Apágalo normalmente cuando sea posible y restaura 4096 MB desde Hyper-V. Ese resultado es una limitación del entorno de escritorio que se debe registrar. No fuerces asignaciones grandes ni cambies swap para fabricar un resultado.

## 5. Consultar resultados y restaurar
La terminal imprime la ruta report.html. Ábrela desde el gestor de archivos, o inicia el panel incluido:

```bash
python ui_immune.py serve --reports reports
```

En Firefox de Ubuntu abre http://127.0.0.1:8766, pega la clave de la terminal y pulsa Consultar. Para todas las cifras usa report.html. El panel activo y Firefox consumen memoria adicional que no está incluida en el pico del auxiliar.

Después de las pruebas, puedes apagar Ubuntu y restaurar la memoria anterior que anotaste. La configuración de prueba es reversible y no cambia discos ni datos del proyecto.

## Pruebas realizadas al entregar
22 nuevas aprobadas. Dos auxiliares reales completados bajo RLIMIT_AS de 2048/4096 MiB. Pico RSS observado: 19.168 y 19.043 MiB en esta corrida; estas cifras no son umbrales ni garantías. Tres análisis de 72 ventanas en cada perfil, contabilidad correcta, SQLite verificado y un informe consultado sin errores. No hubo cambios de muestras ni reglas.

La máquina de desarrollo tenía unos 9967 MiB visibles, no 2 ni 4 GB. Por tanto no se realizaron aquí las ejecuciones con RAM total VM reducida. Esas dos validaciones requieren los pasos 2–4 anteriores. No hay aprobación integral de gama baja en esta entrega.

## Fallos y correcciones
- vm_size_mismatch: la memoria visible no coincide con la solicitada. No inicia la carga. Comprueba que configuraste la VM correcta y desactivaste memoria dinámica. Comparte guest_before y free -h si persiste.
- incomplete: un auxiliar no completó, sus límites o contabilidad fallaron o cambió el tamaño visible. Comparte profiles y reason; no declarar éxito.
- El informe no contiene RSS o hay error de memoria: no interpretar valores ausentes como cero.
- Permission denied o ruta inexistente: comparte el diagnóstico; no uses sudo ni enlaces a estados anteriores para saltarlo.

No se encontraron fallos en la implementación probada; las limitaciones del alcance permanecen explícitas.

## Lo que sigue pendiente
SLM real, ClamAV real, servidor web activo, navegación y todo IMMUNE en conjunto con 2 GB; estabilidad de 48 horas, comportamiento térmico y fugas; hardware ARM real. No se ensaya saturación de memoria, malware, fugas del sandbox ni resistencia al kernel. La RAM visible al invitado no autentica configuración del hipervisor; no se verifican cgroups de un contenedor mediante MemTotal. Las metas del proyecto se mantienen, pero estos controles no las certifican completas.

Fuentes: https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/dynamic-memory y https://docs.kernel.org/filesystems/proc.html.
