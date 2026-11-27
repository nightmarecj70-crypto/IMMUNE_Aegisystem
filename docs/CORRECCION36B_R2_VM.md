#36B R2 · identificar desde el servidor

## Objetivo → qué se construye
El nuevo informe failed muestra /control sinattempt. No es una petición bloqueada que escapó: control esruta permitida. Aun así, rompería la contabilidad yno debe ignorarse. La causa exacta no está autenticada. La primera corrección añadíaidentificadores justo antes delclic; lasrutas originales quedaban presentes mientras se cargabaHTML.

Ahora HTML incluye identificadores desde el servidor, también enaction del formulario. No se mutanURLs justo antes delclic. Firefoxdeprueba desactiva prefetch/DNSpreload en su perfiltemporal; no cambia configuraciónglobal/personal. Esto no pruebaque elprefetch causara lapetición previa. Contabilidad sigue rechazando peticiones sinidentificar ypublica todos losintentos aunque detecte unaerrónea: antes cortaba alprimererror ymostraba cero en filas posteriores.

## Archivos
Solo cambian browser_load.py, lab_browserload36b.py ytests relacionados respecto a correcciónR1. Núcleo/host/servicios no cambian. Nueva opción --browser-only evita repetir8trabajos de servicio ya aprobados. El modo combinado original sigue disponible, pero no es necesario para este fallo.

## Cómo ejecutar/probar en VM
ExtraeZIP en ~/proyectos/immune_maestro_paso36b_r2. No sobrescribas reportesprevios. Deja8765libre ycierra ventanaspersonalesFirefox, servicios32 siguen activos. Sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso36b_r2
source ../immune_maestro_paso36b/venv/bin/activate
bash scripts/validar_paso36b.sh
python3 lab_browserload36b.py --run --browser-only --geckodriver /snap/bin/geckodriver --rounds 2
```

No reinstales dependencias ni registro34B. Controlador abre yretira extensión temporal automáticamente. Reutiliza autorizaciónSnapimmune_lab34. Ahora raíz delservidor de ensayo requiere queryround yelcontrolador la añade; no hagas clicmanual ni abras rutas propias duranteautomatización, generarías solicitudes extra registradas.

Esperado passed_short_browser_only, service_retestedfalse, ambasrondas service.statusnot_repeated; request_accounting.passedtrue, todos losidentificadorescontrol/redirect recibidos, blocked/submit/download0. Repeticiones identificadas1–3cadauna permanecen publicadas; identificadoresausentes/extraños fallan. No convertir informespreviosfailed aaprobados.

Comparte report.json. Los resultados delservicio enejecucionesprevias permanecen evidenciahistórica de controlescortos, no pruebas48h ni recuperación decaídaworker. Este modo no afirmaprueba nueva delservicio.

## Pruebas
18pruebasaprobadas. ControlHTTP real verificaHTML conidentificadores, repetición identificada aceptada ypetición sinidentificarrechazada conservandotodaslasfilas. Firefoxrealnoejecutado aquí: pendienteVM. No se repite36A ni48h.

## Análisis de fallos → correcciones
Si vuelve arecibirattemptnull, elinforme siguefailed ypublica lafilapara diagnóstico. No relajarregla para aprobar. Nuevainstrumentaciónnoacredita causa de reiteraciones, autenticación deotroprocesodelmismoUID ni intención. Prefetch desactivado limitaestadoprueba yno certificacomportamientoen todoslosperfiles. blocked/submit/downloadcualquierrecuento>0 siguesiendofallo. Presupuesto1–3porintento noesmedida deprotección.

ReferenciasMozilla sobreconexiones/prelectura: https://support.mozilla.org/en-US/kb/how-stop-firefox-making-automatic-connections .
