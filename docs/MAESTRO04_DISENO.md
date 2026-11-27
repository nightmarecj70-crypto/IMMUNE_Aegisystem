# Diseño del monitor de recursos

## Objetivo → construcción

Medir recursos de una carga reproducible del analizador actual sin alterar la lógica defensiva. El lote de 24 casos se valida mediante su SHA-256 antes de iniciar. Son fragmentos de texto; el AST se construye, pero nunca se importan ni ejecutan esos fragmentos.

## Piezas

### resource_monitor.py

`parse_stat` lee tiempos de CPU del proceso en unidades del contador del kernel y los convierte usando `SC_CLK_TCK`. Reconoce que el nombre del proceso puede incluir espacios y paréntesis. Usa CPU propia, sin sumar hijos o procesos ajenos.

`parse_status` convierte `VmRSS` y `VmHWM` desde KiB a MiB. Ausencia, unidad inesperada o número negativo produce un error: no se reemplaza por cero. RSS es una estimación del kernel; el máximo de las muestras no garantiza haber capturado un pico entre ellas. `VmHWM` se conserva por muestra como dato distinto.

`process_sample` comprueba el tiempo de inicio antes y después de leer RSS para detectar reutilización de PID. El monitor se lee con `/proc/self`. El auxiliar publica su PID visible desde su propia vista de `/proc` y su tiempo de inicio; se validan contra las lecturas del supervisor. Esto permite manejar espacios de nombres de PID distintos sin enumerar procesos ajenos. Las señales de limpieza usan el PID del hijo creado por `Popen`, no el PID visible en otra vista de `/proc`.

`cpu_interval` divide la variación de CPU propia por el tiempo monotónico transcurrido. El 100% representa un núcleo lógico, sin dividir por los núcleos de la máquina. Los intervalos que cruzan fases o una muestra faltante no se incluyen. El informe publica el tiempo CPU realmente cubierto por intervalos; no extrapola a todo el plazo.

`temperature_sample` lee como máximo 64 entradas de `thermal` y `hwmon`. Convierte miligrados a grados Celsius y conserva fuente, etiqueta y dispositivo. Lecturas inválidas se contabilizan; ninguna lectura válida significa `unavailable`. No se atribuye automáticamente cualquier sensor a la CPU. La lectura expuesta por un invitado no verifica la temperatura del host Windows.

`summarize` separa reposo y carga, informa mediana/p95/máximo y calcula CPU media ponderada por la duración de los intervalos. RSS del auxiliar y monitor se presenta por separado; su suma no representa memoria única. La variación entre primeras y últimas muestras no distingue asignaciones, caché y fugas.

### resource_lab.py

Crea un auxiliar Python propio en un grupo de procesos nuevo, con prioridad `nice` reducida y límite de memoria virtual de 384 MiB. Memoria virtual no equivale a RSS. El auxiliar realiza pases de 24 casos a un ritmo objetivo de 25 por segundo. Si un pase tarda demasiado, no compensa con ráfagas; cuenta el retraso. La memoria virtual y tiempo de CPU se limitan en el auxiliar, no en el proceso que guarda el informe.

Un reloj monotónico controla las fases y un plazo adicional acotado del supervisor. Este puede interrumpir el grupo de su auxiliar si se agota el tiempo o el usuario cancela. Un auxiliar ya terminado no recibe señales. El proceso fijo no inicia subprocesses propios, no accede a la red y no ejecuta muestras.

La medición corta usa 3 segundos de reposo, 30 de carga y muestreo de 0.5 segundos. Los parámetros se restringen: carga 1–300 s; reposo 0.3–10 s; intervalo 0.05–5 s; ritmo 1–100 pases/s. Una configuración con demasiado pocas muestras puede producir `incomplete`. No se acepta infinito, NaN ni booleanos como parámetros numéricos.

### CLI, prueba y evidencia

`lab_resource_usage.py` valida argumentos, inicia la medición y escribe HTML/JSON en una carpeta privada nueva. `completed` requiere finalización del auxiliar e intervalos CPU válidos en reposo y carga. `cancelled` guarda evidencia parcial y devuelve código 130; `incomplete` devuelve 1. No se certifica un presupuesto de recursos.

El informe registra configuración, entorno, versión y huella del AST, huella del lote, duración, trabajo realmente completado, errores y muestras. No contiene código de las muestras, claves, navegación ni documentos personales. Las rutas de sensores son metadatos del sistema medido.

## Límites importantes

- La carga tiene un ritmo limitado; no pretende saturar todos los núcleos ni demostrar rendimiento máximo.
- Es una medición del auxiliar AST y su monitor, no de un servicio IMMUNE completo bajo navegación o análisis de un SLM.
- No analiza consumo eléctrico, batería, GPU, VRAM ni frecuencia térmica.
- Sensores ausentes impiden evaluar temperatura. Sensores presentes necesitan interpretación de origen.
- Trabajo ajeno y límites del hipervisor pueden cambiar los resultados. No se infiere ahorro energético ni falta de sobrecalentamiento.
- No detecta fugas con certeza, no sustituye las pruebas de 48 horas y no establece aún un umbral comercial de aceptación.
- El núcleo AST queda idéntico al Paso 3. No se modifica confianza, cuarentena, autoprotección, promoción de reglas ni el SLM.

## Fuentes técnicas primarias

Se revisó la documentación del kernel Linux para los campos y unidades:

- `/proc`, tiempos CPU, `VmRSS` y `VmHWM`: https://www.kernel.org/doc/html/latest/filesystems/proc.html
- Interfaz de sensores `hwmon`: https://www.kernel.org/doc/html/latest/hwmon/sysfs-interface.html

Los enlaces son documentación; el laboratorio no realiza consultas de red.
