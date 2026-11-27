# Paso 32: servicio dedicado y sandbox conectado

## Objetivo
Separar el proceso de servicio del usuario que opera la interfaz y conectar ActiveFlow al sandbox existente. Entrega de laboratorio, no protección global ni servicio comercial concluido.

## Qué se construye y cómo se integra
- service_broker.py: socket UNIX, identidad del kernel SO_PEERCRED, JSON con campos exactos, longitud máxima512bytes y plazo de recepción2s. Solo el UID configurado puede usar comandos. La autenticación identifica un usuario, no cada proceso suyo.
- Broker: reutiliza ActiveFlow del31 sin modificarlo. Retiene cada control, exige aprobación por hash y consume permiso una sola vez. El scanner del flujo es review para un control fijo, no ClamAV.
- FixedSandbox: solo acepta cuatro fuentes incorporadas. Las entrega a execute_traced del14, que reutiliza el perfil13 y valida autorización/huella. Ausencia de aislamiento, política, integridad o evidencia externa provoca fallo; no se ejecuta una alternativa fuera del sandbox.
- service_entry.py: entrada instalada con ruta fija root-owned y Python -I. Cliente de usuario y broker dedicado se comunican localmente; no aceptan rutas, comandos shell ni código del usuario.
- Unidad systemd: cuenta immune32, estado privado, código propiedad de root, restricciones de privilegios, namespaces, memoria y procesos. AF_NETLINK se admite porque bubblewrap configura su namespace de red; AF_INET/INET6 permiten ensayar conexiones dentro del namespace aislado. PrivateNetwork no equivale a filtro universal de todos los canales.
- Instalador: plan por defecto y aplicación explícita. Crea destinos nuevos, no reemplaza instalaciones/cuentas/estados existentes; verifica fuentes contra huellas locales sin autenticar autoría. No instala dependencias ni modifica AppArmor.
- verify_service32.py: consulta propiedades del servicio, guardas reportadas, UID y permisos observados. Los controles fijos aportan la comprobación adicional del sandbox.

El broker y el lanzador son procesos distintos pero comparten UID de servicio. El intérprete de la muestra queda dentro del sandbox con filtro; no se monta el estado del broker. No hay un segundo daemon executor con UID diferente en esta entrega. Root y un broker comprometido no quedan contenidos por esa separación. Expiración de permisos, bitácora atómica por transición y resistencia a abuso del mismo UID operador siguen pendientes.

## Archivos
Nuevos: service_broker.py, service_entry.py, service_immune.py, verify_service32.py, deploy/immune-lab32.service, scripts/install_service32.py y pruebas específicas. Python anterior sin cambios. Esta rama32 no es la candidata30 congelada; sus registros anteriores son históricos.

## Cómo ejecutar en Ubuntu de Hyper-V
### 1. Preparar y probar sin instalar
Extrae el ZIP en ~/proyectos y abre Ubuntu:

```bash
cd ~/proyectos/immune_maestro_paso32
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso32.sh
```

Si falta venv: sudo apt install python3-venv. Espera33pruebas de broker,6del instalador y23de regresión de flujo. No crean cuentas ni servicios.

### 2. Consultar el plan
```bash
python3 scripts/install_service32.py --operator "$USER"
```

Esto no instala. Confirma que operator sea tu usuario Ubuntu, por ejemplo charls. El siguiente comando sí cambia esta VM: crea immune32, /opt/immune-lab32, /etc/immune-lab32 y la unidad; inicia y habilita el servicio. No lo ejecutes en Windows ni en tu equipo principal Linux.

### 3. Instalar la capa de laboratorio
```bash
sudo /usr/bin/python3 -I scripts/install_service32.py --operator "$USER" --apply
```

Pon tu contraseña Ubuntu de sudo. Son requisitos previos: systemd activo, bubblewrap, strace y perfil AppArmor compatible ya validado en pasos anteriores. Dependencias ausentes bloquean; no se cambian restricciones globales automáticamente.

### 4. Verificar el servicio activo
Desde tu usuario normal:
```bash
systemctl status immune-lab32.service --no-pager
python3 verify_service32.py
```

El primer estado debe ser active(running); verify debe indicar settings_observed y todos los checks true. No basta con que systemd diga active: sandbox_probe_available también debe ser true.

### 5. Controles bajo el servicio
```bash
python3 service_immune.py demo --execute-benign
```

Resultado esperado passed_fixed_controls con4casos passed=true: control, write_denied, network_denied y process_denied. Debe bloquear antes de aprobación y el segundo envío, recuperar hash y observar eventos del sandbox. Se imprime ubicación de report.json en reports/service-master32-… . Conserva el informe.

### 6. Comprobar rechazo de otro usuario
```bash
sudo -u nobody /usr/bin/python3 /opt/immune-lab32/service_immune.py status
```

Se espera ERROR PermissionError del servicio y salida1. No significa fallo de instalación: es denegación deliberada. Esta prueba no modifica ni ataca otros servicios. No utilizar sudo para el cliente positivo.

### 7. Detener cuando termines
```bash
sudo systemctl disable --now immune-lab32.service
```

Esto detiene y deshabilita esta unidad, conserva cuenta, código y estado. No borra originales ni datos. Para reanudar: sudo systemctl enable --now immune-lab32.service. No repitas el instalador sobre destinos existentes.

## Pruebas y alcance de resultados
El desarrollador no instaló esta unidad ni validó su ejecución real con cuenta dedicada. Pasaron pruebas unitarias/dobles, credenciales en socketpair y verificación sintáctica de la unidad. El informe de desarrollo no sustituye los pasos4–6de tu VM.

Cuota de100solicitudes; cada demo utiliza4. No limpiar automáticamente una cuota llena ni borrar estados reales. Permisos y resultados de controls son hechos distintos de detección de malware. No se realiza inferencia ni navegación.

## Análisis de fallos
- unavailable o blocked: no autorizar; comprobar sandbox_probe y registros.
- Destino/cuenta existente: no sobrescribir ni eliminar a ciegas. Consultar configuración anterior.
- ERROR de otro usuario: esperado solo en prueba negativa6.
- Connection refused o unidad failed: revisar journal; la cuenta nunca debe arrancar broker como root.
- Traza inconclusa: control no aprobado, aunque el programa termine. No aceptar stdout como prueba de aislamiento.

Diagnóstico:
```bash
sudo journalctl -u immune-lab32.service -b -n 80 --no-pager
sudo journalctl -k -b --since "10 minutes ago" --no-pager | grep -Ei 'apparmor|DENIED|bwrap'
```

Comparte la salida y el informe; no desactivar AppArmor ni sustituir ejecución por sudo. El probe se toma al iniciar: tras corregir entorno, reiniciar únicamente esta unidad y verificar de nuevo.

## Correcciones realizadas
Se agregó AF_NETLINK para configuración de namespaces y recuperación controlada de socket propio abandonado bajo lock. Se rechaza reemplazar archivos normales o sockets activos. Se exige evidencia externa junto con política e integridad, no solo finalización.

En el entorno del desarrollador hubo dos errores de pruebas al intentar crear sockets UNIX con ruta: operación no permitida. Se separó esa prueba de integración y se probaron las ramas de recuperación con dobles; no se declara socket servidor real validado aquí. La prueba de socketpair sí ejecutó credenciales del kernel. La ejecución instalada sigue pendiente en tu VM.

## Límites restantes
Socket0666 permite conectar a usuarios locales, pero el broker rechaza UID no autorizado antes de leer solicitudes. Recepción y cola son acotadas; no se garantiza disponibilidad frente a inundación sostenida. Todos los procesos del UID operador comparten su autorización. No hay firma del paquete, vigilancia global, aislamiento frente al kernel ni resistencia a root. No eleva commercial_release_ready a true.

Referencias: https://www.man7.org/linux/man-pages/man7/unix.7.html y https://github.com/systemd/systemd/blob/main/man/systemd.exec.xml . Contrastar con versiones instaladas en Ubuntu.
