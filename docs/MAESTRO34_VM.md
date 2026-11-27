# Paso 34A · Firefox y solicitudes locales

## Objetivo
Probar interceptación anterior al envío de una solicitud con una extensión Firefox y un host Python local. Primera entrega del Paso 34: memoria contextual y continuación aislada aún pendientes. No es aprobación comercial.

## Qué se construye
La extensión usa webRequest con permiso blocking y consulta un host por Native Messaging (stdio). No usa nube. El host acepta únicamente ruta/método de este laboratorio, sin cuerpo, contraseñas, HTML ni comandos. Las rutas /blocked, /submit y /download se cancelan; /control y /redirect se permiten. La segunda solicitud de una redirección a /blocked debe cancelarse. Fallo del host o demora mayor de 1,5 segundos cancela solicitudes dentro del alcance.

Solo se interviene http://127.0.0.1:8765. No se examinan sitios externos ni TLS. Estas reglas no son un clasificador de phishing. Al deshabilitar/cerrar la extensión deja de existir la barrera. No hay protección de todo el sistema, caché de confianza ni vínculo con el servicio Paso32. Ninguna aprobación automática de dominios.

## Archivos
extension34/: extensión temporal, contador y UI. browser_host34.py: host stdio acotado. install_browser34.py: registro exclusivo por usuario. lab_browser34.py: servidor ficticio y contadores, sin guardar formularios. scripts/validar_paso34.sh: validación. Se conservan los módulos previos.

## Cómo ejecutar en la VM
No uses sudo. No reinstales los servicios32. Extrae el ZIP en ~/proyectos y abre una terminal Ubuntu:

```bash
cd ~/proyectos/immune_maestro_paso34
bash scripts/validar_paso34.sh
python3 install_browser34.py
python3 lab_browser34.py
```

El servidor mantiene ocupada esa terminal; déjala abierta. Ctrl+C lo detiene. Si el registro ya existe, el instalador se detiene para no reemplazarlo: comparte el error, no borres archivos indiscriminadamente.

En Firefox:
1. Escribe about:debugging en la barra de direcciones.
2. Pulsa «Este Firefox» (This Firefox).
3. Pulsa «Cargar complemento temporal» (Load Temporary Add-on).
4. Selecciona ~/proyectos/immune_maestro_paso34/extension34/manifest.json.
5. Abre http://127.0.0.1:8765.
6. Pulsa «Control permitido»: el servidor debe recibirlo. Vuelve a la página con Atrás.
7. Pulsa «Navegación bloqueada»: Firefox puede mostrar error de carga; vuelve atrás.
8. Pulsa «Enviar formulario VACÍO». No introduzcas datos. Debe bloquearse.
9. Pulsa «Descarga benigna bloqueada»: no debe descargarse archivo.
10. Pulsa «Redirección a ruta bloqueada»: se admite la primera solicitud y se bloquea su destino.
11. Regresa a la página y pulsa «Ver contadores del servidor».
12. Abre el icono de extensiones y el panel «IMMUNE laboratorio local 34». Copia sus contadores junto con el JSON del servidor.

Esperado tras realizar todas las acciones: control mayor que0; redirect mayor que0; blocked, submit y download iguales a0 en el servidor. En la extensión blocked al menos4 y hostErrors0. No basta observar ceros sin haber realizado los intentos. passed_expected_counts del servidor solo comprueba contadores: no autentica que se pulsaron todos los botones.

El complemento temporal se elimina al reiniciar Firefox. También puedes pulsar «Eliminar» en about:debugging para retirarlo. El registro nativo no ejecuta nada por sí solo.

## Pruebas realizadas
7 pruebas Python aprobadas, incluyendo transporte stdio con un proceso real; 7 contrastes JS aprobados con doble del navegador y sintaxis JS comprobada. No se ejecutó Firefox aquí: no está instalado. La prueba manual real sigue pendiente. Node es opcional en tu VM: si falta, el script lo declara sin presentarlo como aprobado.

## Fallos
Si ni siquiera carga la página y hostErrors aumenta, puede faltar el host, existir un error de permisos o tratarse de Firefox Snap/Flatpak con restricciones de Native Messaging. Esto no prueba bloqueo correcto de amenazas. Comparte el mensaje de «Inspeccionar» en about:debugging y salida de firefox --version y snap list firefox. No desactives AppArmor ni modifiques permisos generales. No prometemos compatibilidad con todos los empaquetados; el navegador confinado puede necesitar su portal oficial.

Si puerto8765 está ocupado, el servidor falla sin sustituir otro proceso. No cambies solo el puerto del servidor: el alcance está fijado también en la extensión. Si submit/download/blocked suben, la barrera falló o se hizo una solicitud fuera del navegador protegido. Publicar ese fallo; no considerarlo aprobado.

## Correcciones y continuación
Los errores del host cancelan únicamente dentro del laboratorio. Las rutas sensibles se deniegan aunque el host responda allow. La ausencia de extensión permite solicitudes: pendiente validación de instalación y estado operativo. Para completar34 se necesita memoria por origen/contenido/política con TTL, UI de revisión y continuación realmente aislada, pruebas de formularios dinámicos, otros orígenes, descargas y redirecciones. No se amplían permisos a Internet en esta entrega.

Referencias oficiales: https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API/webRequest/onBeforeRequest ; https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_messaging ; https://firefox-source-docs.mozilla.org/toolkit/components/extensions/webextensions/native-messaging-portal-design.html
