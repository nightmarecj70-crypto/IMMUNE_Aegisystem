# Paso34B · memoria contextual y texto aislado

## Objetivo → qué se construye
Integrar aprobación explícita por origen/recurso/huella/política con caducidad. Se limita a un snapshot ficticio fijo en http://127.0.0.1:8765/context. No añade listas blancas de Pinterest ni reputación general. El host verifica la memoria en cada intento de /context. Las rutas /submit, /download y /blocked continúan bloqueadas.

La vista AISLAR ejecuta el visor conocido en bubblewrap con trazas externas, no el HTML. Solo muestra texto sin enlaces activos, formularios ni navegación. No se libera una alerta por ausencia de eventos. El sandbox de los servicios32 no se modifica: esta herramienta usa el sandbox por usuario ya existente.

## Archivos
immune_local/browser_context.py: tabla SQLite nueva y privada, un recurso fijo; no guarda HTML. browser_host34.py: consulta la nueva tabla. lab_context34b.py: status/approve/revoke/preview. lab_browser34.py: sirve el snapshot fijo. update_browser34b.py: actualiza solo el registro de IMMUNE conservando copia previa. extension34 y núcleo anterior conservados. Base ~/.local/state/immune-lab34b/immunesec.db independiente del estado anterior. Reloj local; no garantía frente a manipulación ni procesos del mismo UID.

## Cómo ejecutar/probar en Ubuntu VM
Extrae el ZIP en ~/proyectos/immune_maestro_paso34b. Detén el servidor anterior con Ctrl+C; no detengas los servicios32.

```bash
cd ~/proyectos/immune_maestro_paso34b
bash scripts/validar_paso34b.sh
python3 update_browser34b.py
```

Sin sudo. El actualizador requiere el registro anterior y conserva immune_lab34.before34b.json; si ya existe copia, se detiene sin reemplazarla: comparte error. No vuelve a ejecutar install_browser34.py.

Cierra Firefox y abrelo otra vez. Carga complemento temporal en about:debugging#/runtime/this-firefox seleccionando ~/proyectos/immune_maestro_paso34b/extension34/manifest.json. Recuerda recargarlo tras reiniciar Firefox. El ID/host permanece igual: el permiso Snap ya aprobado se conserva. Si se solicita autorizar immune_lab34, puedes permitir ese host conocido. No reinicies permisos generales.

En una terminal:

```bash
python3 lab_browser34.py
```

Déjala abierta. En Firefox abre http://127.0.0.1:8765/context : inicialmente debe bloquearse. En OTRA terminal:

```bash
cd ~/proyectos/immune_maestro_paso34b
python3 lab_context34b.py status
python3 lab_context34b.py approve --ttl 60
```

Debe mostrar review_required inicialmente. Escribe APROBAR exacto; después approval_match. Recarga /context en Firefox: debe aparecer «Guía ficticia IMMUNE». No aprueba todo el origen. Espera60 segundos completos y recarga: debe volver a bloquearse. status deberá ser review_required. No adelantes reloj.

También puedes revocar antes del plazo:

```bash
python3 lab_context34b.py revoke
```

Enseguida recarga /context: debe bloquearse. Repite formulario/descarga/ruta bloqueada de34A para comprobar que aprobar /context no los libera. Comparte contadores del servidor y extensión (los errores de host deben ser cero en ejecución limpia). Firefox no se ha ejecutado en el entorno del desarrollador; validación en VM pendiente.

Para texto aislado:

```bash
python3 lab_context34b.py preview
```

Escribe AISLAR exacto. Esperado isolated_preview_completed, preview con texto y html_rendered_as_active_page false. Este comando no abre un navegador ni requiere aprobar el contenido. Si muestra isolated_preview_unavailable no hay vista ni alternativa sin sandbox; comparte JSON. No añadas sudo para forzarlo.

## Pruebas
12 pruebas de memoria y7 del host aprobadas;7 contrastes JS con doble aprobados. Se probó el visor real aquí: isolated_preview_unavailable, «Se agotó el tiempo de análisis»; no se ejecutó el snapshot. No se oculta ni considera éxito. La VM debe validar su sandbox. No se repitieron48h ni suites sin relación.

## Análisis de fallos → correcciones
Aprobación ausente/caducada/revocada o cambio de recurso/contenido/política requiere revisión. Lecturas no escriben recencia. Estado privado y SQL parametrizado. El host cancela si ocurre error; la política del laboratorio no libera rutas sensibles. Cambios ordinarios y reloj anterior invalidan; manipulación deliberada del reloj/estado por mismo UID no está resuelta.

Esta memoria compara el fixture instalado conocido, NO descarga ni autentica contenido remoto actual. Otro proceso que sustituya el servidor local no está autenticado. No presentar esto como navegación protegida de Internet. Para cerrar la brecha comercial siguen pendientes snapshot real autenticado, sincronización antes de exposición, otros orígenes/redirecciones, UI integrada de revisión y navegación aislada activa. El texto offline es una continuación limitada.
