# Paso 5 · guía en tu VM Ubuntu

## Objetivo → preparación y comprobación

Preparar el núcleo como tu usuario normal y verificar ClamAV, las tres pruebas benignas de sandbox y la inicialización con las barreras existentes. Ya tienes dependencias que funcionaron en el Paso 4: primero se comprueban; no necesitas reinstalarlas de entrada.

## 1. Descargar y ubicar

1. Descarga `immune_maestro_paso05.zip` desde esta conversación en el navegador de la VM.
2. En **Archivos → Descargas**, clic derecho sobre el ZIP → **Extraer aquí**.
3. Localiza la carpeta que contiene `setup_immune.py`, `immune.py`, `scripts`, `tests` e `immune_local`. Mueve esa carpeta `immune_maestro_paso05` a tu carpeta personal → `proyectos`.
4. Conserva las carpetas anteriores. No copies el ZIP dentro de una versión vieja.

Abre la terminal con **Ctrl+Alt+T**:

```bash
cd ~/proyectos/immune_maestro_paso05_corregido
pwd
ls setup_immune.py immune.py scripts tests
```

La ruta esperada termina en `/proyectos/immune_maestro_paso05`. Si `cd` falla, revisa dónde extrajiste la carpeta antes de seguir.

## 2. Preparación automatizada, SIN sudo

```bash
bash scripts/instalar_paso05.sh prepare
```

Crea `venv` y `estado_instalacion`, con su SQLite y auditoría. No instala paquetes ni servicios del sistema. El entorno virtual no incluye pip porque el núcleo no requiere paquetes Python adicionales.

Espera `status: prepared`. Esto acredita únicamente que se preparó el núcleo; `runtime_verified` permanece `false`. Si existe un entorno válido, se reutiliza. Si hay una carpeta llamada `venv` que no es un entorno válido, el instalador se detiene sin limpiarla.

Actívalo:

```bash
source venv/bin/activate
```

Debes ver `(venv)`. No necesitas crear otro entorno manualmente ni ejecutar `pip install`.

## 3. Pruebas nuevas

```bash
bash scripts/validar_paso05.sh
```

Espera **37 tests y OK**. Las pruebas administrativas usan dobles: no ejecutan apt ni modifican AppArmor.

## 4. Verificación REAL, SIN sudo

```bash
bash scripts/instalar_paso05.sh verify
```

Comprueba en esta ejecución:

- Inicialización del núcleo con `no_new_privs: true` y `dumpable: false`.
- Arranque del sandbox sin red solicitado por bubblewrap.
- Escritura benigna permitida en su carpeta de trabajo.
- Escritura denegada en el señuelo protegido, conservando sus bytes.
- Conexión denegada dentro del sandbox de laboratorio.
- EICAR reconocido por ClamAV y control benigno sin coincidencia, usando el adaptador existente.

Espera. ClamAV carga sus bases y puede tardar decenas de segundos; no pulses Ctrl+C para pasar a otra prueba. Se ejecutan solo las pruebas fijas, sin cargar un SLM, ejecutar archivos del usuario ni eliminar muestras.

**Resultado requerido: `status: verified` y `runtime_verified: true`.** El código de salida es 0. Esto valida el contrato del entorno, no protección antivirus general.

Si aparece `blocked`, revisa `errors` y las filas con `passed: false`. Un motor ausente no se omite ni se sustituye por una simulación. La existencia de un binario, por sí sola, tampoco demuestra su funcionamiento.

## 5. Abrir el informe

Copia la ruta exacta `Informe visual:` que termine en `report.html`. Abre Firefox o Chrome de Ubuntu y pega `file://` seguido de esa ruta. También puedes abrir **Archivos → proyectos → immune_maestro_paso05 → reports → setup-master05-... → report.html**.

Abre el informe más reciente de **verify**, no el de prepare. No hace falta localhost, extensión ni token. El JSON incluye los resultados de cada comprobación. Los informes detallados de ClamAV y su auditoría se conservan bajo `estado_instalacion/clamav_reports`.

## 6. Solo si falta una dependencia

Diagnóstico sin instalar nada:

```bash
bash scripts/instalar_paso05.sh check
python3 deploy/system_setup.py plan
```

Si el diagnóstico dice que faltan paquetes, ejecuta la operación administrativa explícita:

```bash
sudo /usr/bin/python3 deploy/system_setup.py install-deps
```

Usa apt de Ubuntu/Debian para instalar python3, python3-venv, bubblewrap, strace, clamav, clamav-freshclam, apparmor y apparmor-profiles. Esta operación sí modifica los paquetes del sistema y requiere internet. No elimina paquetes ni configura un servicio IMMUNE.

Tu contraseña es la de Ubuntu; al escribirla no se muestran caracteres. Si los paquetes ya están presentes, no repitas esta operación solo por rutina.

ClamAV necesita bases oficiales recientes. Si su actualización está en curso, espera a que termine y vuelve a ejecutar `verify`. Para ver su estado:

```bash
systemctl status clamav-freshclam --no-pager --full
```

Si ese servicio está detenido y necesitas actualizar firmas:

```bash
sudo systemctl enable --now clamav-freshclam
```

No lances un segundo `sudo freshclam` mientras su servicio está activo: puede competir por el log. El instalador no modifica fuentes de firmas ni acepta una detección simulada como aprobación del motor.

## 7. Solo si bubblewrap falla por AppArmor

Si `verify` queda bloqueado y el detalle menciona restricciones de user namespaces o `loopback: Failed RTM_NEWADDR: Operation not permitted`, puedes ejecutar:

```bash
sudo /usr/bin/python3 deploy/system_setup.py activate-apparmor
```

Este helper utiliza el perfil `bwrap-userns-restrict` de la distribución:

- Si ya existe `/etc/apparmor.d/bwrap-userns-restrict`, lo conserva y comprueba antes de cargarlo.
- Si no existe, toma `/usr/share/apparmor/extra-profiles/bwrap-userns-restrict`, comprueba contenido/sintaxis y crea una copia nueva sin sobrescribir destinos.
- Se detiene ante perfiles no reconocidos, enlaces inseguros o una desactivación previa del administrador.
- No desactiva AppArmor ni cambia sysctl globales para permitir namespaces.

`profile_loaded` solo acredita que el parser aceptó cargar ese perfil. **Después vuelve a ejecutar verify sin sudo:**

```bash
bash scripts/instalar_paso05.sh verify
```

Si el helper o la verificación falla, comparte el mensaje. No borres perfiles ni cambies capacidades para forzar una aprobación. Si la carga del kernel falla después de crear una copia, esa copia puede permanecer; el error se muestra y no se declara éxito.

Si tu sandbox ya funcionó y verify termina en verified, no necesitas este paso administrativo.

## 8. Qué compartir

Envía el resultado de los 37 tests, `status`, `runtime_verified`, cualquier `errors` y las filas que no pasaron.

La suite completa es opcional para comprobar esta nueva carpeta:

```bash
IMMUNE_TEST_CLAMAV=1 IMMUNE_TEST_OBSERVATION=1 python -m unittest discover -s tests -v
```

Debe descubrir 404 tests. Las 367 pruebas anteriores ya las validaste; no necesitas repetirlas rutinariamente si las pruebas nuevas y la verificación del entorno pasan. Revisa todo skipped o FAILED cuando decidas correr la suite completa.
