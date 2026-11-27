# Piezas nuevas y su integración

## Objetivo → implementación

Preparación repetible y verificable en Ubuntu, manteniendo intacto el núcleo del Paso 4. No se añade un demonio ni se cambian permisos globales para simular aislamiento.

## setup_immune.py y wrapper

La CLI acepta `check`, `prepare` y `verify`. El wrapper entra en la raíz del proyecto aunque se invoque desde otro directorio. Se puede configurar la ruta del entorno, estado e informes, sin modificar carpetas de entregas anteriores.

`check` solo comprueba existencia ejecutable de rutas fijas. `prepare` crea el entorno estándar sin pip y llama a `immune.py init`; verifica sus barreras existentes. `verify` requiere ese entorno y ejecuta controles reales. Preparar o verificar como root se rechaza: esto evita crear el estado cotidiano bajo sudo.

## local_setup.py

Valida destinos sin enlaces ni escritura de terceros, conserva directorios existentes y comprueba que el intérprete pertenezca al entorno virtual mediante su prefijo. Repetir prepare reutiliza el entorno y la inicialización SQLite existente; no borra tablas, confianza o experiencia.

Los comandos se ejecutan con listas de argumentos, límites de salida, tiempo y memoria y sin shell. La verificación reutiliza `sandbox_probe`, `immune_layers.py observe-lab` y el CLI existente de ClamAV. Cada resultado debe cumplir su contrato: un estado genérico como clean no puede reemplazar una observación de escritura/conexión denegada.

El estado de instalación es independiente por defecto del estado operativo de otras carpetas. Las pruebas de sandbox usan estados temporales privados; sus resultados estructurados quedan en el informe de instalación. ClamAV conserva su informe detallado y auditoría. No se inicia ningún worker continuo.

`verified` exige núcleo inicializado, probe, tres observaciones y EICAR/control, además de los ejecutables requeridos. Un fallo produce blocked. Freshclam debe existir para mantener las bases, pero no se invoca manualmente: la actualidad y consistencia de las firmas se comprueban mediante el adaptador real al analizar EICAR/control.

## system_setup.py

Helper administrativo separado que usa solo la biblioteca estándar. Sus acciones son explícitas: mostrar plan, instalar una lista fija de paquetes o activar el perfil de la distribución. No permite elegir comandos arbitrarios ni descargar scripts de internet.

Para AppArmor se requieren rutas de root sin escritura de terceros, archivo regular, tamaño acotado y los marcadores del perfil conocido con denegación de capacidades para su hijo. Estos marcadores no sustituyen el parser: primero se comprueba sintaxis sin cargar el kernel y después se solicita replace del perfil de destino. Un archivo existente no se sobrescribe. Un perfil deshabilitado o no reconocido queda para revisión manual.

Una creación nueva usa O_EXCL y O_NOFOLLOW para evitar reemplazar un destino aparecido concurrentemente. Las operaciones asumen un administrador de confianza; no ofrecen resistencia frente a root ni a otros administradores modificando archivos concurrentemente. Si la carga falla, se devuelve el error; una copia recién creada puede permanecer y no se elimina automáticamente.

No se cambia kernel.apparmor_restrict_unprivileged_userns, no se crea un perfil unconfined y no se instala la unidad histórica de IMMUNE. Las acciones administrativas deben validarse después como usuario normal con verify.

## Pruebas y límites

Los tests de paquetes y AppArmor usan dobles y carpetas temporales. No se ejecuta apt ni se carga un perfil del kernel durante las pruebas automatizadas. Los casos positivos de verificación utilizan resultados inyectados claramente etiquetados como pruebas; la CLI normal no ofrece modo simulado de verificación.

Se conserva una separación entre disponibilidad, preparación y funcionamiento observado. Verificar el laboratorio no confirma aislamiento frente al kernel, protección de root, eliminación general de malware ni descubrimiento de zero-days. Un modelo SLM sigue siendo opcional y no se instala ni ejecuta en este paso.

Fuentes primarias consultadas para el helper:

- Perfil upstream bwrap-userns-restrict de AppArmor: https://gitlab.com/apparmor/apparmor/-/blob/master/profiles/apparmor/profiles/extras/bwrap-userns-restrict
- Opciones del parser, incluida skip-kernel-load: https://apparmor.net/man/3.0/apparmor_parser/

El helper usa el perfil instalado por Ubuntu, no descarga el upstream al ejecutarse.
