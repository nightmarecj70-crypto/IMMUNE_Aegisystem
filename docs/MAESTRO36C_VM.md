#36C · fallos de auxiliar propio

## Objetivo → qué se construye
Supervisor independiente con cinco ejecuciones de programaPython fijo: control, salida7 inyectada, nuevo control, espera queagota plazo y nuevo control. Dos intentos derepetición de trabajosinciertos se rechazan sin arrancar auxiliar. Fallo dearranque consume también ID. No detiene ni modifica broker/ejecutor32, Firefox, modelos o archivosoriginales.

Este no es el ejecutor32 ni prueba recuperación del servicio deproducción. Cadaauxiliar propio atiende un trabajo y termina; supervisor permanece vivo y puede lanzar nuevaacciónfija. Estado de consumidos enmemoria, no persistente frente a caída del supervisor. No hay modelo de cola concurrente o reintento automático. production_worker_crash_recovery_validated permanecefalse.

## Archivos
immune_local/recovery_lab.py: programa fijo, consumo antes del lanzamiento, plazo y limpieza delpropio proceso. lab_recovery36c.py: plan/ejecución e informe. tests/test_master_recovery36c.py: contratos y procesosreales. scripts/validar_paso36c.sh. Núcleo previo conservado; no cambia extensión, registro, servicios ni dependencias.

## Cómo ejecutar/probar enVM
Extrae en ~/proyectos/immune_maestro_paso36c. Sin sudo, sin reinstalar nada; Firefox puede estar cerrado:

```bash
cd ~/proyectos/immune_maestro_paso36c
bash scripts/validar_paso36c.sh
python3 lab_recovery36c.py --run
```

Usarpython3delUbuntu; no requiereSelenium ni activarvenv. Controlador inicia solo suprograma fijo, no fichero o comandoaportado. Duración aproximada menor queunossegundos. El código7 es fallo INYECTADO esperado, no avería delservicio. La espera benigna usa sleep10, se corta a0,3s eneseauxiliar únicamente y verifica que terminó.

Esperado passed_fixed_recovery con sietechecks true y worker_launches5; crash.exit_code7, timeout.status timeout, replays.status replay_refused. installed_services_stoppedfalse yproduction_worker_crash_recovery_validatedfalse. ComparteJSON/salida. PID informativosdelauxiliar propio, no de servicios.

## Pruebas
5testsaprobadosincluyendoprocesosreales; ejecuciónCLIrealpassed_fixed_recovery. Se observótimeout0,3016s enentornodesarrollador; no garantía de latencia exacta enVM. NoFirefox/servicios/SLM/ClamAV bajo carga eneste ensayo. Norepetir36A/B/48h paraesta pieza.

## Análisis de fallos → correcciones
Salida inesperada, respuesta inválida o plazoagotado se reportan, no se aprueba ni reintenta el mismoID. Limpieza solo mata el objetoPopen creado porlaejecución, nunca PID arbitrario; espera su terminación. IDs consumidos antes de iniciar. Recuperación aquí significa nuevos trabajosfijosdespués delfallo, no repetir trabajo conefectos inciertos.

Pendiente integración ensupervisor real con cuentaejecutora separada, generación/reconexión delcanal, persistencia de estadosinciertos yprueba decaída eninstancia deensayo aislada delservicio, y después carga48hdetodalapila. No afirmar que36Ccerró esa brecha comercial. Supervisiónauxiliar no valida sandbox o resistenciaa otrosprocesos/root. No malware niaccionesdestructivas reales.
