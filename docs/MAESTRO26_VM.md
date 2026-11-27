# IMMUNE · Plan maestro · Paso 26

## Objetivo
Observar durante 48 horas una carga benigna repetida y registrar errores, memoria del auxiliar, interrupciones y cambios de código. No acredita estabilidad de todos los componentes ni protección comercial.

## Qué se construye e integración
`lab_soak.py` inicia un auxiliar en segundo plano, consulta su informe y solicita una parada ordenada. `immune_local/soak_lab.py` reutiliza los filtros/AST, SQLite, caché LRU y lector del panel existentes. Las cadenas de código se analizan, nunca se ejecutan. Se usan bases nuevas dentro de cada trabajo; no se modifica el estado del usuario.
`tests/test_master_soak.py` comprueba contabilidad, fallos, interrupciones, crecimiento de memoria y dos controles reales de inicio/parada. `scripts/validar_paso26.sh` ejecuta únicamente estas pruebas; no inicia 48 horas automáticamente.

## Archivos e instalación · terminal de Ubuntu dentro de la VM
Descarga y extrae el ZIP en `~/proyectos`. Comprueba que la carpeta contiene `lab_soak.py` y `tests`.

```bash
cd ~/proyectos/immune_maestro_paso26
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso26.sh
```
Si falta venv, instala `python3-venv` con el gestor de paquetes de Ubuntu y vuelve a crear el entorno. Ejecuta IMMUNE sin sudo. En cada terminal nueva activa otra vez el entorno. Estos comandos no se ejecutan en PowerShell.

## Primera ejecución · 60 segundos
```bash
python lab_soak.py start --smoke-seconds 60
```
La terminal imprime la carpeta del trabajo y los comandos completos para consultar y detener. Guarda esos comandos. Espera aproximadamente un minuto y ejecuta el comando `Consultar` que imprimió tu terminal. Cada inicio crea un trabajo nuevo: para consultar, no vuelvas a usar start.
Resultado esperado: `short_run_completed`, `errors: []`, `code_unchanged: true` y `forty_eight_hours_completed: false`. En una prueba corta, `insufficient_samples` en la tendencia es normal. El informe HTML está dentro de la carpeta del trabajo.

## Ejecución de 48 horas
Si la prueba corta termina correctamente:
```bash
python lab_soak.py start --hours 48
```
Conserva el comando de consulta de ESTE trabajo. Puedes consultarlo durante el ensayo y después de 48 horas. No se instala un servicio ni se genera una notificación automática.
Mantén encendidos Windows y la VM, con suficiente espacio libre. Evita suspensión, pausa, guardado, reinicio o apagado. Conserva sin cambios el código de esta carpeta. Se recomienda la VM con 4 GB fijos usada anteriormente; comprueba la memoria visible con `free -h` en Ubuntu. Esta prueba no configura Hyper-V.
Durante la ejecución: `running` y evidencia reciente. Se guarda una muestra aproximadamente cada minuto; no es vigilancia continua. Un informe antiguo con `stale_check_worker_log` requiere revisar `worker.log` en esa carpeta: no demuestra que el proceso siga activo.
Resultado esperado al terminar: `completed_48h_in_scope`, `forty_eight_hours_completed: true`, al menos 172800 segundos, cero errores y huecos detectados, código sin cambios y cierre de caché correcto. Incluso este resultado solo acredita el alcance del ensayo.
Para detener, ejecuta el comando `Detener` que imprimió el inicio y luego consulta. `cancelled` conserva evidencia pero no acredita 48 horas. No hay reanudación: tras una interrupción se inicia otro trabajo completo, conservando el informe anterior.

## Mediciones y límites
Se realiza un ciclo aproximadamente cada 5 segundos. La caché tiene capacidad de 32 entradas y la auditoría existente conserva hasta 2000 eventos. Evidencia: hasta 6000 muestras y 16 MiB de registro. No se garantiza un tamaño físico total de SQLite/WAL.
El auxiliar solicita prioridad nice +10, límite de espacio virtual de 512 MiB, 128 descriptores y tamaño por archivo de 16 MiB. Espacio virtual no equivale a RAM de toda la VM. CPU/RSS corresponden al auxiliar, no a todo IMMUNE ni al host Windows.
Tras 10 minutos de calentamiento en el ensayo largo, se comparan medianas de 60 muestras iniciales y 60 finales, con al menos 120 muestras. Una subida mayor de 16 MiB solicita revisión (`completed_with_growth_alert`); no demuestra una fuga. Ausencia de alerta tampoco descarta fugas.
Los saltos de reloj o pausas largas detectadas producen `completed_with_observation_gaps`. No se garantiza detectar toda interrupción. Las huellas se comprueban al inicio/final: no son una instantánea atómica ni autentican al productor.

## Pruebas realmente ejecutadas al entregar
17 pruebas pasaron en el entorno de desarrollo, incluidas ejecución corta y cancelación reales. También terminó una ejecución real de 3 segundos con 15 ciclos sin errores. Las 48 horas NO se ejecutaron. Un primer lanzamiento aislado en este entorno quedó sin informe final; no se contó como éxito. Los controles posteriores mantuvieron activo el proceso de pruebas hasta comprobar el resultado del auxiliar.
No se repitieron las suites anteriores porque su código no cambió.

## Análisis de fallos y correcciones
`failed`: revisa `errors` y `worker.log`; no ocultes el fallo. Error de cierre de caché o cambio de código impide aceptar el resultado. `starting`/`running` sin actualizaciones tras una terminación abrupta no se transforma en éxito. `cancelled` exige una ejecución nueva para acreditar duración.
Se comprueba la persistencia de recencia al cerrar y se distingue una ejecución corta de 48 horas reales. El informe preserva fallos y no afirma que no existan fugas.
Alcance: AST/filtros, SQLite/LRU y lector de informes. No ejecuta SLM, ClamAV, servidor web, navegación ni muestras; no mide temperatura, consumo eléctrico o estabilidad de un demonio de producción. No certifica malware, zero-days, resistencia a root ni protección general.
