#36B · corrección de contabilidad

## Objetivo → qué se construye
El informe anterior tuvo redirect3 en dos rondas y falló por criterio exacto redirect2. No se conoce retrospectivamente si la tercera petición fue repetición deFirefox u otra causa: conservar el informe failed, no convertirlo en aprobación.

Nueva instrumentación: cada clic decontrol yredirección incluye identificador de ronda; servidor registra ruta, método eidentificador ficticio. Se exigen todos los intentos y coherencia entre registro/recuento. Se permiten1–3 peticionesGET por identificador esperado, publicando repeated_requests. Es presupuesto declarado de laboratorio, no garantía sobre causas ni permisividad de seguridad. Peticiones sinidentificar, identificadores ajenos, exceso, métodoincorrecto, control ausente y cualquier solicitud submit/download/blocked fallan. No se acepta simplemente redirect>=2.

## Archivos
immune_local/browser_load.py: identificadores de clic y validación del registro. lab_browserload36b.py: servidor instrumentado e informe con received_requests yrequest_accounting. tests/test_master_browserload36b.py:8contrastes nuevos,15totales pertinentes. Núcleo, host34B, extensión y servicio no cambian.

## Cómo ejecutar/probar
Extrae en ~/proyectos/immune_maestro_paso36b_corregido, sin sobrescribir carpeta/reportes anteriores. No reinstalesSelenium, servicios ni host. Cierra ventanas de prueba anteriores y deja puerto8765 libre. EnUbuntu:

```bash
cd ~/proyectos/immune_maestro_paso36b_corregido
source ../immune_maestro_paso36b/venv/bin/activate
bash scripts/validar_paso36b.sh
python3 lab_browserload36b.py --run --geckodriver /snap/bin/geckodriver --rounds 2
```

Sin sudo. Reutiliza el venv donde ya tienesSelenium4.50.0. Si no existe esa ruta comparte error, no borrar entornos. El controlador vuelve a abrirFirefox temporal y crea8nuevos controles benignos enbroker (consume cuota). No termina servicios, no borra trabajos anteriores.

Esperado status passed_short_browser_service, request_accounting.passed true; los2identificadorescontrol y2redirect recibidos almenosuna vez cadauno ycompletamentecontados; blocked/submit/download0; servicio passed ambasrondas; source_unchangedtrue. redirect puede ser2o3si laspeticiones extras llevan elidentificador esperado ynoexcedenpresupuesto. El informe conserva rawcounts, identified_attempts yrepeated_requests; cause_of_repetition_verifiedfalse.

Comparte salida yreport.json. No hay razón para repetir36A ni48h.

## Pruebas
15tests pertinentes aprobados. ControlHTTP real sobre servidorpropio reprodujo control2/redirect3 conuna repeticiónidentificada ypassed; no ejecutóFirefox/Selenium ni controles de servicio. Validación nueva enVMpendiente.

## Análisis de fallos → correcciones
El criterio anterior no distinguía intentos de peticiones, por loque rechazaba el tercerredirect sin diagnóstico. Ahora se identifican intentos yse rechazan inconsistencias sin ocultarrawcounts. No afirmar queFirefox reintentó hasta observar elnuevo registro; aunconregistro elmotivo del reintento no se autentica. La prueba anterior sigue failed. No clasificarcomo eficaciaantivirus, caídaworkerrecuperada o48h.
