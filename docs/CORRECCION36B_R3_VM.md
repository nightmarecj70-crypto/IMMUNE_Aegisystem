#36B R3 · espera observable y diagnóstico completo

## Objetivo → qué se construye
El informeR2 completó primera ronda y falló ensegunda con Control positivo no recibido. No registróURL/texto ni ledgeralfallar. No afirmar quefuerabloqueo ni confirmar race sin evidencianueva. Existía lectura inmediata deltexto después delclic; ahora esperar hasta10s exige URLexacta delintento ytexto positivo. Timeout/error siguefallando. No se añaden reintentos que oculten fallo.

## Archivos
Solo browser_load.py, lab_browserload36b.py ytests respectoR2. Diagnóstico failure_page con URL/textovisible deventanaficticia, siempre server_counts/received_requests/request_accounting alfallar. Revalidar contabilidad alfinal después decerrarservidor para noocultar solicitudes tardías. Modo --browser-only conserva servicios yaaprobados sinretocarregistro34B.

## Cómo ejecutar/probar enVM
ExtraeZIP en ~/proyectos/immune_maestro_paso36b_r3. No sobrescribirinformesprevios. Cierra ventanasautomáticasanteriores ydeja8765libre. Sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso36b_r3
source ../immune_maestro_paso36b/venv/bin/activate
bash scripts/validar_paso36b.sh
python3 lab_browserload36b.py --run --browser-only --geckodriver /snap/bin/geckodriver --rounds 2
```

No reinstalar dependencias, extensión ni servicios. Nointeractuarconventanaautomatizada salvo autorizarelhostconocido siportal lopide. Esperado passed_short_browser_only yrequest_accounting.passedtrue; rutasbloqueadasrecibidas0, todaslasrondasidentificadas. ContratosdepresupuestoR2 intactos. Si vuelvefallarcomparte report.jsoncompleto con failure_page y received_requests, no seavanza36comoaprobado.

## Pruebas
26 pruebas pertinentes aprobadas; incluyen transición textoanterior→positivo, timeout, URLdeotrointento, errorwebdriver ysolicitudes tardías queinvalidan unpass. CompilaciónPythoncorrecta. Firefox/Seleniumnoejecutadosaquí: pendienteVM. Se repitiósuitepertinentetras cambios necesarios, no pruebas36A/48h ni controlesservicio.

## Análisis de fallos → correcciones
Losfallosanteriorespermanecenregistrados. Esperartexto yURLcorrectos reduce comprobacionesprematuras, pero noacredita causa delúltimofallo. Diagnóstico completo permitirá distinguir navegación pendiente, portal/host, errorFirefox ypeticionesfaltantes. El resultado no seconvierteenpassedporceros si falta controlpositivo. Unfailed no sepromueve traslimpieza.

Alcance siguenavegadorlocal deensayo: no48h, workercrashrecoveryfalse, comercialfalse. Servicioaprobado antes no se repitepara falloexclusivo deFirefox.
