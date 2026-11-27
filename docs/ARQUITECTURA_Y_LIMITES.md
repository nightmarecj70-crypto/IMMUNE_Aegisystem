# Objetivos conservados y alcance de esta entrega

Esta edición separada conserva los tres pilares solicitados como objetivos de investigación y producto: búsqueda de vulnerabilidades desconocidas con SLM y evolución; prevención de ingeniería social, memoria de confianza y eliminación de malware; ejecución local, autoprotección y eficiencia. **No es posible convertir esos objetivos en una garantía del 100% por diseño o por cantidad de pruebas.** Ningún resultado de este paquete acredita ese porcentaje. No reemplaza ni integra automáticamente la extensión y panel del Paso 20 anterior.

## Paso 1: filtros y memoria

`storage.py` crea `immunesec.db` con permisos privados. `trust` guarda un origen exacto (protocolo, host y puerto), plazo y huella opcional del documento. No hay dominios aprobados de fábrica: ni Pinterest ni otro servicio es una garantía de seguridad. `filters.py` vuelve a analizar el contenido en cada consulta. Una nueva señal, cambio de huella o fallo del antivirus impide ocultar la advertencia. Esto es reanálisis bajo demanda de la copia entregada, **no monitorización pasiva continua del sitio ni detección de su cadena de suministro**.

El hash SHA-256 se calcula sobre los bytes completos (máximo 1 MiB). Una firma importada por el operador acredita una coincidencia con esa lista, no la calidad de su fuente. Las reglas de lenguaje y DOM son limitadas: español/inglés, frases explícitas y atributos HTML estáticos. La revisión de código reconoce algunos usos de Python (`eval`, `exec`, `shell=True`), sin análisis de flujo ni prueba de explotabilidad. No ejecuta código recibido.

## Paso 2: revisión, aislamiento y respuesta

`review-html` analiza una copia local y pide cancelar o continuar con una **inspección de texto aislada**. Bubblewrap crea espacios de nombres, sin red ni directorio HOME del usuario y con archivos del sistema de solo lectura. No expone claves, cookies ni credenciales. Si el kernel no admite el aislamiento, la acción falla; no existe alternativa silenciosa sin protección. Todavía faltan un interceptor conectado al navegador, análisis del DOM tras ejecutar JavaScript y navegación web interactiva aislada. Un contenedor comparte kernel: no es sustituto de una VM para validar sus límites.

`clamav.py` integra `clamscan` con bases locales oficiales, límite de tamaño/tiempo y rechazo de diagnóstico inconsistente. Bases ausentes, antiguas, datos cifrados y límites no equivalen a limpio. Con `quarantine NOMBRE`, el operador autoriza mover temporalmente un archivo del inbox privado; después se analiza la copia retenida. Una coincidencia queda en cuarentena; una ausencia de coincidencia intenta devolverla sin sobrescribir; un error la conserva como `held_review`. `restore ID` conserva bytes. `purge ID --confirm-id ID` elimina únicamente una coincidencia retenida e intacta por decisión explícita. No identifica familias universales, no elimina persistencia, procesos o componentes del sistema y no se presenta como desinfección integral.

Los fallos entre SQLite y el movimiento del archivo pueden dejar registros `prepared`. Consulta `inventory`: si existe `quarantine/ID`, puede restaurarse; si el archivo original sigue en inbox y no hay objeto retenido, no hubo movimiento. Nunca borres un archivo para intentar corregir la base. La recuperación automática transaccional después de pérdida de energía queda pendiente. La carpeta privada supone que ningún proceso hostil comparte el UID del operador; el servicio dedicado reduce esa exposición.

## Paso 3: SLM bajo demanda

`engine.py` envía una entrada incierta a la cola solo con `--deep`. Una coincidencia de hash o ClamAV no despierta la IA. Un origen aprobado sin señales puede evitar repeticiones; la revisión estática sigue ejecutándose. `worker` procesa un trabajo a la vez. `slm.py` comprueba un GGUF local y su huella, invoca llama.cpp en sandbox sin red y limita threads, contexto, tokens, memoria virtual, salida y tiempo. El perfil actual es CPU; GPU/VRAM queda pendiente de perfilar y aislar.

La inferencia **requiere un modelo y un ejecutable aportados por el operador**. No se incluye un modelo enorme ni se lo descarga automáticamente. El proceso principal no carga pesos. El límite de memoria es virtual (incluye mapas de archivos), por lo que un modelo puede fallar incluso si parece caber en RAM. Los fallos se guardan como tales. El fragmento máximo es de 12000 bytes; no equivale a analizar todo un programa.

Los textos de la cola son datos locales potencialmente sensibles, retenidos hasta procesar o cancelar. Una vez terminado el trabajo se borra su campo de texto, pero SQLite no garantiza borrado forense de páginas/WAL. El modelo puede repetir texto en el resultado; este se guarda localmente. Los pesos y binario deben tener procedencia confiable. El prompt reduce instrucciones ajenas, pero **no demuestra resistencia total a prompt injection**. La salida no tiene herramientas ni puede ejecutar comandos, borrar archivos o modificar reglas. Se conserva como `pending_review`. Marcar `reviewed` no activa ninguna regla. Esto es memoria de hipótesis; entrenamiento automático y promoción validada de heurísticas siguen pendientes.

## Paso 4: autoprotección y despliegue

`runtime.py` aplica `PR_SET_NO_NEW_PRIVS`, desactiva volcados de memoria y limita auxiliares. El servicio systemd usa cuenta separada, código propiedad de root, directorio privado, recursos restringidos y reinicio ante fallos. El administrador conserva `systemctl stop` y puede desinstalarlo. Un usuario sin privilegios y con otro UID queda sujeto a los permisos normales de Linux.

Esto no impide SIGKILL del mismo UID, de root, ni control desde un kernel comprometido. `dumpable=0` no protege todos los errores de memoria del propio programa. El reinicio tiene límites y una caída temporal implica pérdida de servicio. No se instala ningún módulo kernel ni mecanismo oculto de persistencia. La resistencia a ataques sobre el servicio, arranque, cadena de actualización y código privilegiado requiere auditoría y pruebas específicas.

## Qué falta para afirmar las metas completas

- Validación independiente de detección, omisiones y falsos positivos sobre datos externos representativos.
- Descubrimiento de vulnerabilidades reproducibles, análisis profundo de código más amplio y proceso de divulgación responsable. Un hallazgo de SLM no es un zero-day.
- Intercepción real del navegador y sandbox interactivo de navegación/descargas.
- Sensores continuos de procesos, red y archivos; respuesta y recuperación fuera del inbox.
- Motor SLM instalado, probado y comparado con filtros sin IA; control de privacidad y entrenamiento.
- Autoprotección evaluada por modelo de amenaza, distribución y actualizaciones autenticadas.

El núcleo funciona offline. La instalación inicial de paquetes, adquisición de modelos y actualización de firmas requieren un medio de aprovisionamiento: internet o transferencia local verificada. ClamAV con firmas viejas pierde cobertura y esta configuración puede rechazar el análisis.
