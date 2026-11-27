# Servicio opcional y protocolo benigno de VM

## Instalación

Primero prueba el núcleo sin sudo. El servicio requiere Linux con systemd y soporte de namespaces para el sandbox; no es un agente nativo de Windows.

```bash
sudo bash deploy/install-service.sh
sudo systemctl --no-pager --full status immune-local.service
sudo journalctl -u immune-local.service -n 50 --no-pager
```

El código va a `/opt/immune-local`, propiedad del administrador, y la base privada a `/var/lib/immune-local`, propiedad de `immune-local`. El servicio **solo procesa la cola de su base**: no escanea todo el equipo en segundo plano.

Para enviar un archivo que guardaste en `/tmp/immune-benign.txt` (texto ficticio) a esa cola:

```bash
sudo -u immune-local /usr/bin/python3 /opt/immune-local/immune.py --state /var/lib/immune-local scan /tmp/immune-benign.txt --deep
sudo -u immune-local /usr/bin/python3 /opt/immune-local/immune.py --state /var/lib/immune-local jobs
```

Sin modelo el resultado será `unavailable`. Para configurarlo, coloca modelo, binario y configuración en rutas legibles por el servicio fuera de HOME, por ejemplo `/opt/immune-model/`. Crea `/etc/immune-local.conf` con una línea `IMMUNE_SLM_CONFIG=/opt/immune-model/config.json` y reinicia el servicio. El archivo debe pertenecer a root y ser de solo lectura para el servicio. Instala solo modelos/binarios elegidos y verificados por ti.

El administrador puede detenerlo normalmente:

```bash
sudo systemctl disable --now immune-local.service
```

Para desinstalar el servicio, desactívalo, retira su unidad y ejecuta `sudo systemctl daemon-reload`. Conserva la base y cuarentena hasta restaurar lo necesario; no se incluyen órdenes de borrado masivo. No se oculta el proceso ni se resiste al administrador.

## Qué validar en la VM

Haz una instantánea inicial. Usa archivos ficticios; para ClamAV, EICAR oficial sin ejecutarlo. No conectes cuentas personales o carpetas de documentos a esta prueba.

| Caso | Procedimiento | Evidencia esperada |
|---|---|---|
| Control legítimo | Analizar `legitimate.html` con su URL HTTPS | `unknown`, sin afirmar sitio seguro |
| Ingeniería social | Analizar `suspicious.html` | Códigos de contraseña y formulario |
| Confianza | Aprobar origen y repetir sospechoso | Sigue en `review`; no omite las señales |
| Caducidad/cambio | Cambiar huella y repetir | Se retira la supresión de aviso |
| Motor real | `IMMUNE_TEST_CLAMAV=1 python -m unittest discover -s tests -v` | EICAR coincide; control no coincide |
| Recuperación | Cuarentena/restauración de fixture | Mismos bytes, sin sobrescribir |
| Sandbox real | Prueba incluida en la suite | HOME ausente y conexión de prueba imposible; si falta soporte, omisión |
| SLM real | Worker con GGUF de huella fijada | Resultado identificable; tiempo y memoria medidos; candidato sin activar |
| Servicio | Consultar estado y detener con systemctl | Arranque registrado y parada administrativa funciona |
| Privilegios | Usuario normal intenta leer estado del servicio | Permiso denegado, con UID diferente |

No pruebes terminar servicios de terceros. La política no protege de root ni de kernel comprometido. El servicio debe conservar la posibilidad administrativa de detenerse.

Registra cuatro ejes: **protección** (acción observada), **precisión** (omisiones/falsas alarmas), **facilidad** (instalación/errores) y **ventaja** (mismo escenario con/sin la política, mismos datos y recursos). Guarda versión del SO/kernel, commit del motor, huella del GGUF, versión de firmas, casos omitidos y tiempos. No se obtiene una tasa de protección real a partir de estos pocos ejemplos.
