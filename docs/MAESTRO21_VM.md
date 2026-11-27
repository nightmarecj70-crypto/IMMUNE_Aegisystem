# Paso 21 · Portabilidad Linux x86-64 / ARM64

## Objetivo
Preparar los perfiles Linux de 64 bits y verificar la arquitectura sin ejecutar motores incompatibles. Una VM x86-64 no valida hardware ARM64.

## Qué se construye e integra
- `immune_local/platform_audit.py`: reconoce arquitectura, tamaño del intérprete y endianidad. Lee solo 64 bytes de una cabecera ELF para comparar la arquitectura del motor. No ejecuta ese archivo; rechaza enlaces, archivos no ejecutables y formatos incompatibles.
- `immune_local/sandbox_launcher.py`: única modificación del núcleo anterior. Libseccomp puede devolver pseudo números negativos válidos; ahora se pasan a la biblioteca en lugar de rechazarlos. Los valores reservados negativos se rechazan. No se elimina ninguna regla; un fallo al añadirlas o cargarlas impide ejecutar la copia.
- `lab_platform.py`: guarda un informe JSON/HTML y permite probar el filtro en un auxiliar propio, nunca en el proceso principal.
- `tests/test_master_platform.py`: contrastes x86/ARM, binarios incompatibles, formatos inválidos y fallos del filtro mediante dobles.
- `scripts/validar_paso21.sh`: pruebas pertinentes y control nativo.

Los módulos de ClamAV, SQLite, SLM y autoprotección se conservan. Los ejecutables y bibliotecas deben instalarse/compilarse para la arquitectura del equipo: no copies un llama-completion x86 a ARM. Este paso no descarga ni compila motores, no instala servicios y no desactiva AppArmor. El formato GGUF por sí solo no demuestra compatibilidad del motor, calidad ni consumo adecuado.

## Cómo ejecutar en tu VM Ubuntu
1. Descarga `immune_maestro_paso21.zip` desde el navegador de la VM. Extrae la carpeta completa con el gestor de archivos dentro de `Carpeta personal/proyectos`. Debe existir `~/proyectos/immune_maestro_paso21/immune.py`.
2. Abre una terminal en Ubuntu y ejecuta, una línea a la vez:

```bash
cd ~/proyectos/immune_maestro_paso21
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso21.sh
```

No uses sudo para estas pruebas. `prepare` reutiliza el instalador existente; no certifica el entorno. La prueba de trazas requiere strace y permisos ptrace; las dependencias/AppArmor ya configuradas en tu VM se conservan.

3. Resultado esperado: 23 pruebas nuevas, 21 del sandbox y 26 de trazas sin fallos. El informe final debe mostrar `native_filter_verified`, arquitectura `x86_64` y ambos valores `fork_denied`/`exec_denied` verdaderos. ARM seguirá indicado como no validado. Se imprimirá la ruta de `report.html`: ábrela con el gestor de archivos.
4. Para inspeccionar tu motor SLM existente sin cargar el modelo:

```bash
python lab_platform.py --probe-filter --engine "$HOME/proyectos/immune-tools/llama.cpp/build/bin/llama-completion"
```

`header_compatible: true` verifica únicamente el formato/arquitectura de la cabecera. No confirma instrucciones CPU, bibliotecas, inferencia ni procedencia. Si ese archivo no existe, no descargues otro por ensayo: omite `--engine` y comparte el error y la ruta donde guardaste el motor.

## Fallos y correcciones
- `No module named immune_local` o `tests no importable`: debes estar dentro de la carpeta del proyecto, no en `proyectos` o `llama.cpp`.
- `Operation not permitted` de strace: la observación syscall no está disponible bajo esos permisos. No desactives protecciones globales ni marques la prueba aprobada. Comparte el diagnóstico.
- `blocked` en el filtro: no se ejecuta la muestra; conserva este fallo para investigarlo.
- Motor de otra arquitectura: compílalo en el equipo de destino usando el proyecto llama.cpp; este auditor no ofrece emulación.

## Validación ARM posterior
En un Linux ARM64 real o una VM con CPU ARM64, copia este mismo proyecto, crea su venv e instala dependencias nativas. Ejecuta el mismo script. Instala un motor llama.cpp nativo allí antes de inspeccionarlo. No reutilices el venv ni los binarios x86. El éxito de estos controles verifica solamente el auxiliar/filtro y ABI: se requieren además sandbox, ClamAV, SQLite y SLM reales en ARM antes de declarar soporte integral. No se ha probado ARM en esta entrega. Android/iOS, sistemas de 32 bits y otras arquitecturas permanecen pendientes.

## Pruebas realizadas al entregar
- 23/23 nuevas: aprobadas.
- 21/21 regresión sandbox autorizado: aprobadas.
- 26 regresión trazas: 25 aprobadas, 1 fallida por `PTRACE_TRACEME: Operation not permitted` del entorno de desarrollo.
- Filtro real x86-64: creación/ejecución de proceso denegadas en el auxiliar propio.
- No se ejecutaron muestras, modelos ni malware. No se validó hardware ARM ni navegación.

Fuente técnica: https://github.com/seccomp/libseccomp/blob/main/include/seccomp.h.in (resolución de pseudo syscalls y retorno reservado __NR_SCMP_ERROR).
