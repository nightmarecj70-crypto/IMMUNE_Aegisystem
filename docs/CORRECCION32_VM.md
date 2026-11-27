# Corrección32-r1: separar el ejecutor

## Objetivo
Resolver la incompatibilidad de montaje /proc manteniendo las protecciones del broker y conservando su estado. No cambiar metas ni certificar protección comercial.

## Diagnóstico
El servicio está activo con UID dedicado y estado privado. El sandbox falla con Can't mount proc...Operation not permitted. Los montajes aportados muestran submontajes bloqueados/ocultos de systemd bajo /proc. Son compatibles con el rechazo del kernel al montar un proc más visible desde un namespace de usuario. No se ha reproducido ni confirmado el arreglo en la VM; AppArmor y otras restricciones aún pueden producir fallos.

## Qué se cambia
1. Broker immune32 conserva ProtectKernelTunables=yes y ProtectKernelLogs=yes.
2. Nuevo executor immune32exec en otra unidad y otro namespace; solo recibe nombres/hash de cuatro controles fijos, jamás código o rutas del usuario.
3. El executor no utiliza esos dos enmascaramientos de /proc: ProtectKernelTunables=no, ProtectKernelLogs=no solo en esa unidad. Conserva usuario sin privilegios, capacidades vacías, NoNewPrivileges, ProtectSystem, ProtectHome, PrivateNetwork, límites y sandbox. Esta unidad tiene menos ocultación del kernel que el broker: no es equivalente a mantener esos dos controles.
4. El estado/config del broker quedan inaccesibles al executor por permisos y mounts. Código nuevo root-owned en /opt/immune-lab32-r1.
5. Comunicación por credenciales del kernel: operador → broker; solo UID broker → executor; broker comprueba UID executor. Distintos procesos de un mismo UID siguen indistinguibles.
6. El broker consulta disponibilidad remota y bloquea si el executor falta; ya no intenta montar el sandbox en su namespace protegido.

El arreglo no desactiva AppArmor, no monta el proc del host dentro del sandbox y no cambia sysctls globales. Las muestras conservan PID/red/montajes aislados, seccomp y trazas del módulo anterior. No hay resistencia a root ni protección frente a kernel comprometido.

## Archivos
Modificados service_broker.py, service_entry.py, service_immune.py, verify_service32.py y unidad broker. Nuevos service_executor.py, executor_entry.py, unidad immune-exec32.service, update_service32.py y pruebas. ActiveFlow y sandbox/trazas anteriores intactos. El instalador inicial queda histórico y rechaza --apply en esta entrega: esta corrección es para la instalación32 ya existente.

## Cómo actualizar en tu Ubuntu VM
Extraer carpeta immune_maestro_paso32_corregido en ~/proyectos. Conservar carpetas31,32 y reportes.

```bash
cd ~/proyectos/immune_maestro_paso32_corregido
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso32.sh
python3 scripts/update_service32.py
```

Esperar pruebas16,33,6,23 superadas y Solo plan. El siguiente comando crea la cuenta executor, código nuevo y unidad; guarda la unidad broker original y cambia su ruta de entrada. Detiene/reinicia solo estos servicios, preservando SQLite:

```bash
sudo /usr/bin/python3 -I scripts/update_service32.py --apply
```

El actualizador exige que tu instalación anterior coincida con la entrega32 original. Rechaza versiones o rutas inesperadas. No borra cuentas ni estados; no reinstalar el script inicial. Si informa cambios parciales, conservar mensaje; no repetir ni eliminar a ciegas.

Desde usuario normal:
```bash
python3 verify_service32.py
python3 service_immune.py demo --execute-benign
```

Esperado settings_observed con todos checks true, UID broker/ejecutor distintos y available=true. Luego passed_fixed_controls con4casos passed=true y executor_uid diferente del broker. No usar sudo en pruebas positivas. El informe de demo queda en reports/service-master32-… .

Prueba negativa del cliente:
```bash
sudo -u nobody /usr/bin/python3 /opt/immune-lab32-r1/service_immune.py status
```
Esperado ERROR PermissionError y salida1. UID no autorizado no debe leer datos del broker.

Si falla:
```bash
sudo journalctl -u immune-exec32.service -u immune-lab32.service -b -n 100 --no-pager
sudo journalctl -k -b --since "15 minutes ago" --no-pager | grep -Ei 'apparmor|DENIED|bwrap'
```
No probar ejecución externa ni desactivar AppArmor para pasar el informe. unavailable permanece bloqueo correcto, no protección completa.

## Detener o recuperar
Detener conservando datos:
```bash
sudo systemctl disable --now immune-lab32.service immune-exec32.service
```
Si se requiere volver a la unidad32 original tras una actualización que ya guardó el respaldo:
```bash
sudo systemctl stop immune-lab32.service immune-exec32.service
sudo install -o root -g root -m 0644 /etc/immune-lab32/immune-lab32.service.before-r1 /etc/systemd/system/immune-lab32.service
sudo systemctl daemon-reload
sudo systemctl start immune-lab32.service
```
Esto vuelve al estado anterior conocido: broker activo pero sandbox bloqueado. No convierte ese bloqueo en éxito. Cuenta/code executor se conservan; no borrar automáticamente.

## Pruebas y análisis de fallos
Hay pruebas nuevas para rechazo del operador directo al worker, hash/caso/campos arbitrarios, falta de executor, recuperación de disponibilidad y actualización solo de archivos anteriores exactos. Se repiten pruebas del broker por cambio de integración; no se repite la prueba48h.

El entorno del desarrollador impide sockets UNIX con ruta y no ejecuta este systemd de VM. Solo se verifican lógica con dobles, socketpair y sintaxis. Instalación/aislamiento real siguen pendientes hasta tus resultados. El protocolo no garantiza disponibilidad frente a inundación del socket; solo controles conocidos, sin vigilancia global. Cuota100solicitudes conservada. No se añaden confianza ni reglas.
