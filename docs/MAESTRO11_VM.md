# Paso 11 · Prueba de carga por lotes en la VM Linux

## Objetivo

Medir la finalización, el tiempo y la contabilidad de una carga mediana reproducible, utilizando el analizador del Paso 7. El núcleo correcto y el SLM del Paso 10 se conservan sin cambios. Esta prueba no usa el SLM ni necesita descargar modelos.

## Qué se construye e integración

- `immune_local/batch_stress.py`: crea un repositorio ficticio, llama al analizador existente en un auxiliar limitado y verifica registros, archivos y huellas. No importa ni ejecuta los archivos de muestra.
- `lab_batch_stress.py`: interfaz de terminal e informes JSON/HTML. Cada ejecución crea una carpeta nueva; conserva resultados anteriores.
- `tests/test_master_stress.py`: pruebas de presupuestos, contabilidad, fallos, cambios de muestras y ejecución real de un auxiliar pequeño.
- `scripts/validar_paso11.sh`: ejecuta únicamente las pruebas nuevas.

El laboratorio es independiente y optativo. No inicia un servicio, no modifica AppArmor ni reglas activas y no conecta la caché del SLM al análisis por lotes. Se mide el pipeline estático; un proyecto de terceros se evaluará por separado, sin presentarlo como validado por este lote sintético.

## Preparación: Ubuntu dentro de Hyper-V

1. Descarga `immune_maestro_paso11.zip` desde esta conversación en la VM.
2. En **Archivos**, localiza el ZIP en **Descargas**, haz clic derecho y selecciona **Extraer aquí**.
3. Abre la carpeta extraída. Debes encontrar la carpeta `immune_maestro_paso11` que contiene `immune.py`, `lab_batch_stress.py`, `immune_local` y `tests`.
4. Mueve esa carpeta a `proyectos` dentro de tu carpeta personal. El destino final debe ser `~/proyectos/immune_maestro_paso11`. Evita una carpeta duplicada dentro de otra con el mismo nombre.
5. Abre una terminal de Ubuntu en la VM. Ejecuta cada línea por separado:

```bash
cd ~/proyectos/immune_maestro_paso11
pwd
ls lab_batch_stress.py tests/test_master_stress.py
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
```

`prepare` crea/reutiliza el entorno privado e inicializa el núcleo. No repite todas las pruebas de aislamiento y antivirus ya superadas. No uses `sudo` para estos comandos. Si `cd` falla, corrige la ubicación de la carpeta antes de continuar.

## Pruebas nuevas

```bash
bash scripts/validar_paso11.sh
```

Se esperan **20 pruebas y OK**. No hace falta repetir la suite completa para esta incorporación aislada si no hay fallos ni cambios en el núcleo.

## Carga predeterminada

```bash
python lab_batch_stress.py
```

Espera a que termine: esta terminal permanecerá ocupada durante la medición. Puedes usar otra terminal para otras tareas, pero cerrar aplicaciones pesadas ayuda a interpretar los tiempos.

Se crean 16 archivos ficticios de 128 KiB cada uno: **2 MiB** en total, con funciones pequeñas, aritmética y comentarios de relleno. Se analizan tres veces con ventanas de 8192 bytes y solapamiento de 512. Las llamadas `eval` son texto de revisión, nunca código ejecutado. No es representativo de todas las estructuras de un repositorio real.

El auxiliar solicita prioridad `nice +10`, límite de memoria virtual de 512 MiB y plazo total de 90 segundos para las tres repeticiones. Hay una pausa de 1 ms por ventana. Estos límites no constituyen medición de RAM ni una garantía térmica. No se impone un porcentaje fijo de CPU. El plazo del auxiliar no incluye la generación previa ni la comprobación posterior de huellas.

Busca:

- `status: completed`.
- Tres elementos en `runs`, todos con `accounting_valid: true`.
- `source_unchanged: true`.
- `samples_executed: false`, `slm_run: false`, `active_rules_changed: false`.
- `timing`: mínimo, mediana y máximo de tiempo de análisis por repetición.

`source_mib_per_second` divide el tamaño original por el tiempo del pipeline: incluye lectura, AST, solapamiento, pausas y escritura. No equivale a velocidad de disco. La primera repetición tampoco garantiza caché fría del sistema operativo.

Los resultados conservan ventanas parciales y errores de parseo; `coverage_complete` sigue siendo `false`. Que todas las lecturas terminen no demuestra que se entiendan importaciones o flujos entre ventanas. Los números de señales son ventanas con señal, no vulnerabilidades únicas ni tasa de detección.

## Abrir el informe

La terminal imprime la ruta exacta al final, por ejemplo:

```text
/home/charls/proyectos/immune_maestro_paso11/reports/stress-master11-XXXXXXXX/report.html
```

Abre **Archivos → carpeta personal → proyectos → immune_maestro_paso11 → reports → carpeta stress-master11 más reciente** y haz doble clic en `report.html`. También puedes pegar en el navegador `file://` seguido de tu ruta real. No es necesario abrir localhost ni vincular la extensión.

## Si el resultado no es completed

- `TimeoutError`: el auxiliar excedió el plazo; su grupo se termina y el informe queda `incomplete`. No se aprueba con resultados parciales. Puedes hacer primero una carga menor:

```bash
python lab_batch_stress.py --files 4 --file-bytes 65536 --runs 2 --timeout-seconds 90
```

Que la carga menor termine no valida la carga original. Para repetir los mismos 2 MiB con más plazo:

```bash
python lab_batch_stress.py --timeout-seconds 180
```

- `worker_or_accounting_incomplete`: salida no exitosa, faltan resultados o los registros no cuadran. Conserva el JSON y comparte `reason`, `worker_exit_code` si aparece y `runs`.
- `source_unchanged: false`: las muestras cambiaron; esta corrida no se acepta. No desactives la comprobación.
- `ERROR` antes del informe: revisa ruta, permisos y espacio libre. Las opciones inválidas se rechazan antes de crear la carga.
- `ModuleNotFoundError` o carpeta `tests` no encontrada: vuelve a la carpeta indicada con `cd` y activa el entorno.

## Resultados de desarrollo y límites

En desarrollo: 20 pruebas aprobadas y carga predeterminada completada, tres repeticiones, contabilidad válida y muestras intactas. La ejecución en tu VM sigue pendiente hasta revisar tus resultados. No se ejecutó malware, ClamAV ni SLM durante este paso. No mide estabilidad prolongada, fugas ni temperatura. La medición de RAM durante disección masiva corresponde al Paso 12.

No aparecieron fallos en las pruebas ejecutadas de esta entrega. El núcleo anterior se conservó; no se eliminaron sus límites de cobertura para obtener un resultado favorable.
