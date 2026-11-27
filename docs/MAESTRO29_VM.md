# IMMUNE · Plan maestro · Paso 29

## Objetivo
Medir una carga integrada benigna y comprobar que la supervisión conserva ausencias y fallos. El título del plan «estrés integral» es un objetivo; el alcance construido aquí sigue siendo laboratorio, no todo el producto ni navegación protegida.

## Qué se construye e integración
immune_local/integrated_lab.py reutiliza AST, ventanas, filtros HTML, SQLite/LRU, ClamAV, sandbox con trazas y SLM. lab_integrated.py crea un trabajo privado por ejecución y lanza auxiliares fijos sin shell. La carga estática corre junto a motores locales secuenciales para limitar la concurrencia: un motor pesado a la vez. Tests y script validar_paso29 verifican la supervisión. Ningún Python anterior se modifica.
La carga fija genera 256 KiB de texto sintético que nunca se importa ni ejecuta; lo recorre por ventanas de 8192 bytes con 512 de solapamiento. Intercala dos HTML ficticios offline y revisión repetida de un fragmento aritmético para ejercitar caché y auditoría. No garantiza contexto semántico completo. Sandbox ejecuta solo copias benignas incorporadas: escritura ficticia permitida, escritura protegida denegada, red ficticia denegada y creación de proceso denegada. Se evalúan eventos externos seleccionados, no la intención ni una familia de malware. ClamAV analiza EICAR/control sin ejecutarlos. SLM produce una hipótesis sobre un fragmento conocido; no valida calidad.

## Archivos e instalación · terminal Ubuntu de la VM
Extrae ZIP en ~/proyectos; conserva evidencia anterior. Usa la VM con 4 GB fijos preparada anteriormente. Este paso no configura Hyper-V.
```bash
cd ~/proyectos/immune_maestro_paso29
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso29.sh
```
Si falta venv, instalar python3-venv. No ejecutar en PowerShell ni con sudo. No repetir las 48 horas. No usa ni modifica estados anteriores ni instala servicios/perfiles/modelos.

## 1. Control ligero real · aproximadamente un minuto
```bash
python lab_integrated.py --light --duration 60
```
Esperar el informe. Resultado esperado: static passed y los otros tres not_requested; status partial y salida de terminal código 2. No es un fallo del control: documenta alcance incompleto. Guarda carpeta que imprime Trabajo; abre report.html desde Archivos/Firefox. Informe JSON conserva fuente sin cambios, ciclos, ventanas, revisiones HTML y caché. No abrir source.txt como programa.

## 2. Configurar el SLM existente sin descargarlo de nuevo
Usa el motor y modelo ya comprobados del Paso 8. Por defecto busca:
- ~/proyectos/immune-tools/llama.cpp/build/bin/llama-completion
- ~/proyectos/immune-models/qwen-coder-1.5b-q4.gguf
```bash
python slm_profile.py configure --profile cpu_small --output examples/slm_config.paso29.json
```
Debe mostrar configuración generada; esto no ejecuta inferencia. Si las rutas son distintas, usa --engine y --model con sus rutas reales. No adivinar ni sustituir huellas para forzar aprobación. Configuración existente correcta puede utilizarse directamente con --config. Este supervisor requiere hasta 2 hilos y 4096 MiB de espacio virtual configurado; se recomienda cpu_small de 1 hilo/2048 MiB en la VM. El límite virtual no garantiza RAM disponible. Si falta modelo/motor, conserva el fallo: no crear archivos falsos.

## 3. Carga con motores reales y copias benignas autorizadas
```bash
python lab_integrated.py --run --duration 60 --config examples/slm_config.paso29.json
```
--run autoriza solo ensayos fijos benignos. No recibe un archivo arbitrario para detonarlo. Mantén abierta la terminal hasta el resultado. La carga estática dura aproximadamente 60 segundos; motores pueden prolongar el ensayo varios minutos. Espera, no iniciar duplicados. Si necesitas cancelar, Ctrl+C guarda cancelled cuando el supervisor puede completar su cierre; apagado abrupto no garantiza informe final.
Sin --config, SLM se registra unavailable, nunca pasado. ClamAV y bwrap/strace deben estar disponibles y autorizados en el invitado. El programa no desactiva AppArmor ni instala nada. Ante unavailable consulta diagnóstico del componente; no habilitar privilegios amplios para ocultarlo.

## Resultados y criterios
completed_requested_fixtures significa que static, clamav, sandbox y slm dieron los resultados esperados de SUS pruebas conocidas. No es full_stack_validated: ese campo sigue false porque no se probó navegación real ni el producto completo. partial significa componente ausente/no solicitado o pendiente; failed indica fallo/error/timeout/interrupción. cancelled no es éxito. Códigos CLI: 0 completado en fixtures, 2 parcial, 1 fallo/cancelación.
El informe incluye components con estados, resultados de sandbox/SLM y ruta del informe ClamAV; worker.log por componente para diagnóstico. Carga estática passed no equivale a archivos seguros. Una respuesta SLM de formato válido no confirma razonamiento. No se activa confianza, no se promueven reglas ni se borran muestras.
overlap_observed indica que había al menos dos auxiliares vivos en alguna muestra. No garantiza que SLM, ClamAV y sandbox hayan ejecutado simultáneamente ni que toda la ejecución coincida con carga estática. Cada componente tiene su alcance; no convertir finished en protección.

## Recursos y límites
Muestreo aproximadamente cada segundo de auxiliares y sus descendientes consultables en /proc. RSS agregado puede contar páginas compartidas varias veces y omitir procesos breves. CPU es suma de máximos observados por identidad, un límite inferior, no tiempo completo exacto; sin lecturas es null, no cero. resource_measurement_status indica sampled, partial o unavailable. Si no se pueden enumerar descendientes se conserva medición del auxiliar principal y se registra descendant_enumeration_errors. No se mide toda la VM/Windows ni RSS del supervisor.
Hasta 1000 muestras. Cada auxiliar solicita nice +10, CPU 360 segundos y tamaño por archivo 8 MiB. Espacio virtual máximo: 512 MiB estático, 6144 MiB envoltorios de motores; el SLM solicita además su perfil. No es consumo reservado ni prueba de gama baja universal. No se limita toda la memoria del kernel/VM ni la temperatura.
Timeout del supervisor: duración+30 segundos para estático, 180 segundos por ClamAV/sandbox y 390 para SLM. Adapters tienen sus propios límites. En cancelación/timeout se intenta cerrar únicamente auxiliares y descendientes propios verificables; no se garantiza capturar procesos que terminan o se separan entre muestras. Fallos de cierre se informan. No terminar procesos ajenos.
Una lectura final de sensores expuestos al Linux invitado se informa como tal: no mide temperatura sostenida ni autentica temperatura del host Windows. unavailable no es temperatura cero. No garantiza evitar sobrecalentamiento.

## Pruebas reales y análisis de fallos
23 pruebas nuevas pasaron en desarrollo. Incluyen control estático real, CLI ligero y dobles identificados para motores ausentes/fallos. Los dobles no certifican motores reales. En desarrollo una ejecución solicitando motores resultó partial: estático pasó; ClamAV/sandbox no estaban disponibles y faltó configuración SLM. No hubo inferencia ni validación real de esos motores aquí. En la ejecución integrada final (12.637 segundos), carga estática: 27 recorridos, 945 ventanas, 54 HTML y 80 hits de caché; mediciones RSS/CPU del árbol no disponibles en ese entorno y declaradas null. No son mediciones de tu VM.
El primer monitor omitía todo el árbol cuando no podía enumerar hijos. Se corrigió para conservar medición del padre y declarar alcance parcial; falta de lecturas CPU se representa como null. Se añade regresión para ese caso. El conteo global requiere los cuatro nombres exactos; componentes desconocidos no producen aprobación. Error/timeout nunca se convierten en ausencia limpia.
Conserva el resultado real de tu VM; no reemplazarlo por el de otra máquina. El banco externo del Paso 27 sigue pendiente. El siguiente Paso 30 requiere revisar estas brechas antes de decidir una candidata; no implica lanzamiento comercial automático.
