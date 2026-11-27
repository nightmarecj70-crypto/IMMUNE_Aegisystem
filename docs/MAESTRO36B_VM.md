#36B · Firefox automatizado y servicio

## Objetivo → qué se construye
Dos sesiones nuevas deFirefox de laboratorio con la extensión cargada automáticamente; control positivo, navegación/formulario/descarga ficticios bloqueados y redirección. Se registran solicitudes en servidorloopback propio. Tras rechazos, debe abrir otra vez la página inicial. Cada ronda ejecuta los cuatro controles incorporados del servicio32, comprueba que acción pendiente no se despacha, aprueba explícitamente controles conocidos, deniega repetición y comprueba bytes recuperados. Una solicitud IPC inválida debe rechazarse y después el servicio responder.

Es reinicio ordenado de sesión y continuación tras rechazo, NO recuperación ante caída real de worker. No termina servicios ni otros procesos. Se crean ocho trabajos benignos en estado del broker con dos rondas; permanecen como evidencia y consumen cuota existente. No borra estado anterior. Si cuota llena, se publica fallo, no se limpia indiscriminadamente.

## Archivos
lab_browserload36b.py: Firefox/Selenium, servidor propio, informes y cierre. immune_local/browser_load.py: contabilidad y protocoloIPC. tests/test_master_browserload36b.py: dobles/contrastes. scripts/validar_paso36b.sh: pruebas sin Selenium. Servicios y host34B no se actualizan. No debes volver a ejecutar update_browser34b.py.

## Cómo ejecutar enUbuntu VM
ExtraeZIP en ~/proyectos/immune_maestro_paso36b. Detén el servidor manual34B anterior conCtrl+C: el controlador necesita puerto8765 libre. Deja los servicios32 activos. Cierra Firefox personal para no confundir ventanas, sin cerrarUbuntu niVM. El controlador abre su propia ventana y carga extensión temporal automáticamente; NO la cargas manualmente esta vez.

```bash
cd ~/proyectos/immune_maestro_paso36b
bash scripts/validar_paso36b.sh
ls -l /snap/bin/geckodriver
```

Si falta geckodriver, comparte esa salida y NO inicies prueba; no descargamos drivers automáticamente. Mozilla recomienda /snap/bin/geckodriver para FirefoxSnap y perfiles en directorio accesible del usuario. No sustituyeFirefox ni desactivaSnap.

Instalar herramienta de automatización en entorno local (esta instalación necesitaInternet, ejecución defixtures local):

```bash
python3 -m venv venv
source venv/bin/activate
python3 -m pip install 'selenium>=4.30,<5'
python3 lab_browserload36b.py --run --geckodriver /snap/bin/geckodriver --rounds 2
```

Sin sudo. Si falta módulo venv comparte error; no ejecutar pip global. La versión Selenium instalada se registra en informe; todavía no es paquete comercial reproducible. Se proporciona ruta explícita del driver y FirefoxSnap: no invoca descargas de SeleniumManager para reemplazarlos.

Puede aparecer permiso del portal para IMMUNE en la ventana de prueba: permitir únicamente immune_lab34 conocido. Si tarda y se bloquea página inicial, la ronda falla y queda informe; no marcarlo como éxito, repetir tras comprobar permiso. La autorización previa de Snap normalmente se conserva.

Esperado status passed_short_browser_service; server_counts control2 redirect2 blocked0 submit0 download0; ambas rondas service.passed true; source_unchanged true. Comparte report.json y salida final. No basta tenerceros: controles positivos/reenvío tras rechazo también se exigen.

## Pruebas realizadas
Siete tests aprobados sobre contabilidad y campos IPC con dobles. Modo plan ejecutado. Intento real aquí se rechazó por ejecución root (según contrato), sin abrirFirefox ni solicitar controles de servicio. Navegador real/driver/servicios no validados aquí; pendienteVM. No se ejecutan ClamAV oSLM en36B;36A ya tuvo prueba corta separada. No afirmar simultaneidad ni48h.

## Análisis de fallos → correcciones
Solicitudes recibidas que debían bloquearse, control ausente, error genérico de navegador, servicio sin respuesta o repetición ejecutada no aprueban. Selectores se resuelven antes del clic y errores genéricos no cuentan como denegación. Puerto ocupado no mata al servidor existente. El controlador cierra únicamente su sesiónFirefox y servidor. Informes incluyen motivo y limpieza fallida.

Perfil automático bajo ~/immune-lab36b-profiles, no perfil personal. Logs de geckodriver/informes se guardan en carpeta privada nueva. No garantizar ausencia de conexiones internas deFirefox: pruebas solicitan solo loopback y desactivan opciones de telemetría indicadas, no se midió tráfico total.

Quedan pendientes monitor completo, inyección de caída de worker en servicio de ensayo independiente, cargas de todos los motores simultáneas y48h de pila congelada. Worker_crash_recovery_tested false y comercialfalse. Se mantiene pendiente curador externo35. No añade excepciones de dominio ni reglas.

Referencias oficiales: https://firefox-source-docs.mozilla.org/testing/geckodriver/Usage.html ; https://www.selenium.dev/documentation/webdriver/browsers/firefox/ .
