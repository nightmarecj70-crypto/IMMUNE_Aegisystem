# Paso 33: permisos de apertura de un archivo benigno

## Objetivo
Comprobar una denegación anterior a la lectura y un control positivo autorizado mediante FAN_OPEN_PERM. Es una pieza de contención: no cierra por sí sola la brecha comercial.

## Qué se construye
Un controlador temporal registra únicamente un archivo de texto generado por el laboratorio. Un consumidor Python fijo baja al UID del operador e intenta leerlo. Primero se deniega, después se permite en una ejecución separada. El controlador comprueba el PID y los bytes mediante el descriptor entregado por el kernel. No recibe muestras ni ejecutables arbitrarios. No instala servicios ni cambia los servicios del Paso 32.

El archivo temporal es propiedad de root y de solo lectura. Se elimina únicamente el directorio temporal creado por este ensayo. El informe queda privado para root en /var/tmp; su ruta se imprime.

## Archivos
- immune_local/fanotify_lab.py: adaptador Linux, protocolo y ensayo limitado.
- lab_fanotify.py: plan por defecto, ejecución explícita e informe JSON.
- tests/test_master_fanotify.py: contrastes y limpieza ante fallos.
- scripts/validar_paso33.sh: pruebas y plan sin cambios del sistema.

Los demás módulos se conservan. Documentos de pasos anteriores son históricos: no ejecutes sus instaladores para esta prueba.

## Cómo ejecutar en Ubuntu de la VM
1. Extrae el ZIP en tu carpeta proyectos. Debe quedar ~/proyectos/immune_maestro_paso33.
2. Abre una terminal de Ubuntu, no PowerShell, y ejecuta:

```bash
cd ~/proyectos/immune_maestro_paso33
bash scripts/validar_paso33.sh
```

3. Para el ensayo real, ejecuta desde tu usuario charls:

```bash
sudo /usr/bin/python3 -I lab_fanotify.py --operator "$USER" --execute-benign
```

Introduce tu contraseña de Ubuntu. El controlador de este ensayo requiere privilegios para el grupo de permisos fanotify; el consumidor usa tu UID normal. No concedas capacidades a Python ni ejecutes el demonio general como root.

4. Espera estos resultados: status passed_fixed_open_permissions; denied.passed y allowed.passed true; el consumidor denegado opened false y bytes 0, errno EPERM o EACCES; el autorizado opened true con huella exacta; generated_control_unchanged true. El código de salida será cero únicamente si todo pasa.

El JSON se imprime. Si necesitas abrir el informe guardado, usa sudo cat seguido de la ruta exacta indicada como Informe privado. No hace falta cambiar sus permisos.

## Pruebas realizadas por el desarrollador
14 pruebas pertinentes aprobadas. La ejecución real se intentó y devolvió unavailable, fanotify_init: Operation not permitted, en el entorno del desarrollador. No se ha demostrado aquí interceptación nativa. No se repitieron las pruebas antiguas ni las 48 horas.

## Análisis de fallos
unavailable significa que no pudo crearse el grupo o la marca; no equivale a protección. inconclusive indica evento, consumidor o formato inesperados; failed indica que el contraste no pasó. Conserva el JSON y comparte reason. No desactives AppArmor ni cambies restricciones globales para convertir el resultado en aprobado.

## Correcciones y límites
Se garantiza cerrar el vigilante incluso si falla la limpieza del consumidor. Se rechazan formatos truncados, desbordamientos, descriptores duplicados y permisos sin identidad/contenido exactos. Se exige lectura completa en el control positivo.

Cerrar el grupo fanotify puede autorizar solicitudes pendientes: no es una barrera resistente a la caída del vigilante. No controla descriptores ya abiertos, copias o todos los archivos; tampoco evalúa intención, antivirus, SLM ni navegación. El ensayo no integra todavía ActiveFlow con este mecanismo ni instala un mediador de producción. El siguiente trabajo requiere un auxiliar privilegiado mínimo, protocolo de descriptores, política de tiempo/cola y pruebas de fallos antes de ampliar el alcance.

Referencias: https://man7.org/linux/man-pages/man7/fanotify.7.html y https://man7.org/linux/man-pages/man2/fanotify_init.2.html . Huellas del paquete no autentican al autor ni constituyen firma de lanzamiento.
