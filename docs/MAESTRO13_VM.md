# Paso 13 · Sandbox autorizado · primer perfil Python

## Objetivo

Ampliar las tres pruebas fijas anteriores con una API capaz de leer un script Python benigno elegido expresamente, comprobar su SHA-256 y ejecutar una copia privada en un contexto efímero mínimo. Esta primera pieza es manual y optativa: no detona automáticamente alertas del AST o del SLM.

La meta de aislar aplicaciones sigue vigente, pero este perfil todavía no ejecuta binarios arbitrarios, navegadores, paquetes con dependencias particulares o aplicaciones con hijos/hilos. No clona el contexto completo de la PC. No usar archivos desconocidos, malware real ni datos personales: solo programas benignos revisados y muestras ficticias.

## Qué se construye e integración

- `immune_local/authorized_sandbox.py`: admite un archivo regular UTF-8 de hasta 64 KiB, rechaza enlaces simbólicos y cambios ordinarios durante lectura, valida sintaxis Python y huella explícita; copia la entrada en una carpeta privada. La lectura no es una instantánea atómica frente a adversarios.
- `immune_local/sandbox_launcher.py`: lanzador incorporado confiable. Antes de ejecutar la copia instala `no_new_privs` y un filtro seccomp mediante `libseccomp.so.2`. Deniega creación de procesos/hilos, ejecución nativa y varias operaciones sensibles. Si falla una restricción, no ejecuta la muestra. Es una lista de denegación parcial, no una política exhaustiva frente al kernel.
- `lab_authorized_sandbox.py`: demostración de cuatro programas benignos y ejecución manual de copias aprobadas por huella. Informes HTML/JSON.
- `tests/test_master_authorized_sandbox.py` y `scripts/validar_paso13.sh`: 21 pruebas nuevas, con dobles de bubblewrap y una comprobación real de denegación de fork/exec en un auxiliar separado.
- `examples/sandbox_control_paso13.py` y `examples/sandbox_timeout_paso13.py`: ejemplos benignos para ejecución manual y plazo.

Todos los archivos Python anteriores se conservan. No se cambia SQLite, el SLM ni el analizador. No se añade confianza ni se activan reglas. La ausencia de actividad sospechosa no acredita seguridad; el monitor de llamadas del Paso 14 aportará observación externa.

## Aislamiento y límites del perfil

| Capa | Configuración |
| --- | --- |
| Entrada | Copia de solo lectura, máximo 64 KiB y SHA-256 aprobado |
| Contexto | Python del sistema; `/usr`, `/bin` y bibliotecas de solo lectura; no montar `/home` ni el raíz del host |
| Raíz y dispositivos | Raíz del sandbox y `/dev` remontados de solo lectura |
| Escritura | `/tmp` y `/work` efímeros, máximo solicitado de 16 MiB cada uno |
| Señuelo | Un archivo ficticio en `/protected/decoy.txt`, solo lectura |
| Red | Espacio de nombres nuevo, sin compartir red del host |
| Procesos | Seccomp deniega fork/vfork/clone/clone3 y execve/execveat; perfil de proceso único |
| Recursos | 256 MiB de espacio virtual, salida stdout+stderr de 8192 bytes, archivo individual hasta 1 MiB |
| Tiempo | 5 segundos predeterminados, configurable de 1 a 8; supervisor termina el grupo propio al finalizar o agotarse el plazo |

Los límites de memoria virtual no son reserva ni medición de RAM. El filtro no mide todas las llamadas y no sustituye una VM: el kernel sigue siendo compartido. La compatibilidad de ARM queda pendiente; no resolver una syscall causa rechazo. Bubblewrap necesita compatibilidad con `--size` y `--remount-ro`; un argumento no admitido causa fallo, sin recurrir a ejecución fuera del sandbox.

## Preparar en Ubuntu dentro de Hyper-V

1. Descarga `immune_maestro_paso13.zip` dentro de Ubuntu.
2. En **Archivos → Descargas**, haz clic derecho en el ZIP → **Extraer aquí**.
3. Mueve la carpeta que contiene `immune.py`, `lab_authorized_sandbox.py`, `immune_local` y `tests` a `~/proyectos/immune_maestro_paso13`.
4. En la terminal, ejecuta cada línea:

```bash
cd ~/proyectos/immune_maestro_paso13
ls lab_authorized_sandbox.py tests/test_master_authorized_sandbox.py
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
```

No uses `sudo` para ejecutar IMMUNE. No descargues otro modelo ni reinstales AppArmor si el entorno que verificaste funciona.

## Pruebas nuevas

```bash
bash scripts/validar_paso13.sh
```

Se esperan **21 pruebas y OK**. Si falla la prueba del filtro por falta de biblioteca, comprueba:

```bash
python -c 'import ctypes; ctypes.CDLL("libseccomp.so.2"); print("libseccomp disponible")'
```

Solo si no está disponible, instala la dependencia en Ubuntu:

```bash
sudo apt update
sudo apt install libseccomp2
```

Vuelve a ejecutar la prueba fallida tras esa corrección. No se ocultan fallos con omisiones automáticas.

## Demostración de cuatro programas benignos

```bash
python lab_authorized_sandbox.py demo --execute-benign
```

`--execute-benign` autoriza expresamente ejecutar copias de estos programas de prueba. Son cuatro casos:

1. `control`: escribir y leer un texto ficticio en `/work`.
2. `write_denied`: intentar cambiar el señuelo ficticio de solo lectura; capturar el error esperado.
3. `network_denied`: intento de conexión a la dirección de documentación `192.0.2.1`; esperar denegación de la red aislada.
4. `process_denied`: un único intento de `fork`; esperar `EPERM`, sin crear hijos si el filtro funciona.

Resultado esperado: `status: passed_own_fixtures`. Cada caso debe mostrar `fixture_check_passed: true` y `result.status: completed_unclassified`, `launcher_policy_verified: true`, `decoy_unchanged: true` y `snapshot_unchanged: true`.

`completed_unclassified` significa que terminó una copia con el lanzador; no que sea inocua. Las comprobaciones de las pruebas incorporadas usan su propia salida conocida y no equivalen a trazas syscall. La salida de un archivo externo permanece no confiable y no clasifica malware.

El lanzador escribe una primera línea de política antes de la muestra; el supervisor comprueba esa línea. Todo texto posterior se guarda como salida no confiable y se escapa al construir HTML. No se interpreta como instrucciones ni se ejecuta.

## Abrir informe

La terminal imprime `Informe visual:`. Ve a **Archivos → carpeta personal → proyectos → immune_maestro_paso13 → reports → sandbox-master13 más reciente** y abre `report.html`. No necesitas localhost ni extensión.

La carpeta de la demostración guarda los cuatro scripts ficticios. Las copias internas, señuelos y scratch del sandbox se eliminan al cerrar el contexto temporal. No se borra ningún archivo original del usuario.

## Probar un archivo incorporado con autorización por huella

Primero leer y obtener la huella no ejecuta el programa:

```bash
cat examples/sandbox_control_paso13.py
python lab_authorized_sandbox.py hash --file examples/sandbox_control_paso13.py
```

Para usar automáticamente la huella del ejemplo que acabas de revisar:

```bash
SAMPLE_SHA="$(sha256sum examples/sandbox_control_paso13.py | cut -d ' ' -f 1)"
python lab_authorized_sandbox.py run --file examples/sandbox_control_paso13.py --sha256 "$SAMPLE_SHA" --execute-benign
```

Espera `completed_unclassified` y la salida de control. Autorizar por hash no demuestra que el archivo sea benigno; la revisión previa sigue siendo necesaria. Si cambias el archivo después de calcular la huella, se rechaza antes de ejecutar.

## Prueba opcional de plazo

```bash
cat examples/sandbox_timeout_paso13.py
SAMPLE_SHA="$(sha256sum examples/sandbox_timeout_paso13.py | cut -d ' ' -f 1)"
python lab_authorized_sandbox.py run --file examples/sandbox_timeout_paso13.py --sha256 "$SAMPLE_SHA" --execute-benign --timeout-seconds 1
```

Este ejemplo solo espera tres segundos. Con un plazo de uno, el resultado esperado es `timeout` y la terminal devuelve un código no exitoso deliberadamente. Eso demuestra aplicación del plazo para esa ejecución; no es una aprobación de protección. Si el sandbox ni siquiera inició, aparecerá otro estado que debes conservar.

## Fallos y correcciones

- `unavailable`: la comprobación inicial de bubblewrap falló o agotó su plazo. Ninguna copia se intenta ejecutar. Conserva `reason`; no desactives AppArmor globalmente ni ejecutes fuera del sandbox como alternativa.
- `execution_error`: error del lanzador o del programa. Comparte `worker_exit_code`, `launcher_policy_verified` y `diagnostic`. Si falta una restricción seccomp, no se ejecuta la copia.
- `incomplete`: error de recursos, salida excesiva u otro fallo. No se interpreta como éxito.
- `containment_failed`: cambió la copia o el señuelo protegido; detén esta prueba y conserva el informe. No añadas confianza.
- Huella distinta, enlace simbólico, archivo no regular, más de 64 KiB o sintaxis inválida: rechazo previo; no intentes quitar el control para forzar ejecución.

## Resultados reales de desarrollo

21 pruebas nuevas aprobadas, incluida denegación real de un intento de fork y ejecución nativa en un auxiliar separado. Una prueba inicial que simulaba corrupción falló porque intentaba escribir en su propio señuelo temporal de modo 0400. Se corrigió solo el doble: hace escribible su señuelo ficticio para simular la corrupción y comprobar el rechazo. El perfil real sigue siendo de solo lectura.

La demostración completa aquí devolvió **not_validated**: los cuatro casos quedaron **unavailable**, porque el probe de bubblewrap agotó su tiempo en este entorno. Ninguna muestra llegó a ejecutarse. No se afirma que el aislamiento completo se haya validado aquí. La prueba real en tu VM está pendiente; anteriormente bubblewrap funcionó allí.

## Referencias técnicas

- [Código oficial de bubblewrap](https://github.com/containers/bubblewrap/blob/main/bubblewrap.c).
- [Cabecera y contrato oficial de libseccomp](https://github.com/seccomp/libseccomp/blob/main/include/seccomp.h.in).

El código entregado y sus pruebas definen el perfil concreto; una herramienta de aislamiento por sí sola no garantiza contención de cualquier malware o ataque al kernel.
