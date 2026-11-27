#36A · prueba corta antes de carga prolongada

## Objetivo → qué se construye
Orquestar el módulo integrado29 conservado, junto con consultas autenticadas del broker32 antes y después. Carga AST/HTML offline/caché en paralelo con ClamAV/EICAR-control, cuatro copias Python benignas en sandbox y una inferencia SLM. No se ejecuta malware real. El SLM genera hipótesis sin activar reglas. Controlador sin sudo. Primer incremento36, no36 completo.

## Archivos
lab_stack36.py: orquestación e informe. immune_local/stack_short.py: verificación de estado del broker y clasificación. scripts/configurar_slm36.py: genera configuración exclusiva para el modelo/motor previamente probado, sin descargas. scripts/validar_paso36.sh: seis pruebas y plan. Núcleo previo intacto; no actualiza los servicios32 ni cambia registro del navegador34B.

## Cómo ejecutar/probar
Mantener VM4GB y evitar otros procesos pesados. Detén solo el servidor manual34B conCtrl+C si sigue abierto; no detengas servicios32. No uses sudo. ExtraeZIP en ~/proyectos/immune_maestro_paso36:

```bash
cd ~/proyectos/immune_maestro_paso36
bash scripts/validar_paso36.sh
python3 scripts/configurar_slm36.py
python3 lab_stack36.py --run --config config36.local.json --duration 60
```

El configurador usa las rutas de llama-completion/GGUF de las pruebas anteriores y compara la huella del modelo previamente probado. Si faltan o difiere, se detiene; comparte mensaje. No autentica procedencia del modelo. Si config36.local.json ya existe no se sobrescribe: utiliza la configuración existente si corresponde a este equipo, o comparte error.

Espera el informe.60 segundos es duración solicitada de carga estática, NO plazo de todo el ensayo. ClamAV/SLM pueden prolongarlo varios minutos, con límites individuales. No pulsesCtrl+C para acelerar: si se interrumpe, la ejecución no debe considerarse completada.

Esperado: status short_scope_completed, componentes static/clamav/sandbox/slm passed; broker responsive/sandbox_available true antes y después. Comparte la salida final y archivo stack36.json de la carpeta indicada. stack36.html contiene informe completo. Si falta la cuenta immune32, el socket o el motor, se bloquea; no reinstalar automáticamente nada.

## Pruebas reales del desarrollador
Seis pruebas nuevas aprobadas y modo plan ejecutado. No se ejecutaron aquí ClamAV real, modelo, servicios de tuVM ni navegador. Carga real nueva pendiente enVM. No se repite prueba48h previa como evidencia de pila completa.

## Análisis de fallos → correcciones
Motor ausente/fallido, código cambiado o broker sin respuesta no cuentan como aprobado. El supervisor29 conserva monitor y limpieza de procesos propios. Informe36 añade latido de servicio antes/después; no acredita carga continua de broker ni recuperaciones frente a fallos durante toda la ejecución.

El informe mantiene actual_browser_exercised false, continuous_service_workload false, forty_eight_hours_completed false y comercial false. Consulta al broker no ejecuta controles del servicio ni modifica su estado de trabajos. Nuevo estado/reportes separados. Pendiente evaluación externa35.

## Para completar36 después de esta prueba
Diseñar carga automatizada de Firefox con fixtures locales y contadores antes de envío, IPC de servicio bajo carga y pruebas de fallo/recuperación de worker, monitor global acotado de FD/procesos/almacenamiento y temperatura si disponible. Después congelar esa pila y ejecutar48h con latidos y pausas registradas. Este36A no lanza todavía otra prueba48h incompleta. Componente SLMyAV antiguos conservados no implican estabilidad del navegador/broker nuevo.
