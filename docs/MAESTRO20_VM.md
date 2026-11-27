# IMMUNE · Plan maestro · Paso 20 · Autoprotección parcial y auditoría

## Objetivo
Comprobar protecciones reales del auxiliar y exponer los límites antes de considerar un demonio de producción. Estar en el paso 20 de 30 describe el avance del plan; no demuestra dos tercios de protección ni preparación comercial.

## Qué se construye
- Reutiliza `runtime.harden()`, que ya solicita `no_new_privs`, `dumpable=0` y `RLIMIT_CORE=0`.
- Comprueba `PR_GET_NO_NEW_PRIVS`, `PR_GET_DUMPABLE` y límites reales después de aplicar la protección. Si no coinciden, el auxiliar no queda listo.
- Aplica umask 0077 y hasta 128 descriptores de archivo, respetando un límite inferior ya existente.
- Estado 0700 y lock 0600, propietario correcto, sin enlaces ni archivos especiales. La segunda instancia no obtiene el mismo lock.
- Espera IPC con select y vida solicitada de ocho segundos, sin bucle activo. `STOP` produce una salida ordenada.
- Prueba lectura de acceso a `/proc/PID/mem` únicamente del auxiliar propio: abre en modo lectura sin leer, escribir o inyectar bytes. Compara control y auxiliar endurecido para no atribuir al programa una denegación general del entorno.
- Demuestra con SIGTERM, solo sobre un auxiliar ficticio propio, que el mismo usuario todavía puede terminarlo. No toca IMMUNE instalado, aplicaciones, documentos ni procesos ajenos.
- Audita la plantilla de servicio existente como archivo: usuario dedicado, restricciones declaradas y reinicios acotados. No instala, habilita ni modifica servicios.

`no_new_privs` limita nuevos privilegios al ejecutar programas; no impide todas las acciones de un proceso privilegiado. `dumpable=0` reduce interfaces de depuración/memoria; la política de ptrace del kernel también influye. Estos mecanismos no son un blindaje contra el mismo usuario o root.

## Archivos nuevos
- `immune_local/self_defense_audit.py`: aplicación/verificación de opciones, lock, IPC, probes propios y auditoría de plantilla.
- `self_defense_worker.py`: auxiliar ficticio del laboratorio, importación aislada de rutas ambientales. No realiza análisis de documentos, navegación ni red.
- `lab_self_defense.py`: informe estático o laboratorio real optativo.
- `tests/test_master_self_defense.py` y `scripts/validar_paso20.sh`: pruebas nuevas, incluyendo auxiliares benignos reales.

El código y plantilla anteriores permanecen intactos. La API de endurecimiento nueva se usa en este auxiliar; no sustituye el worker existente ni instala un demonio de producción. No se importa código desde documentos o modelos. El proyecto en la carpeta del usuario sigue siendo modificable por ese usuario: no hay firma, autenticación de código o instalación protegida nueva.

## Preparar en Ubuntu VM
1. Descarga el ZIP en la VM.
2. Archivos → Descargas → clic derecho al ZIP → Extraer aquí.
3. Mueve `immune_maestro_paso20` a `/home/charls/proyectos`.
4. Verifica que dentro estén `lab_self_defense.py`, `self_defense_worker.py`, `immune_local` y `tests`.
5. En Terminal, sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso20
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso20.sh
```

Esperado: `Ran 25 tests` y `OK`. Estas pruebas incluyen auxiliares reales ficticios; uno se termina con SIGTERM para demostrar la brecha. Nunca se envían señales a PID introducidos por el usuario ni a procesos ajenos.

## Prueba 1 · Solo auditoría de plantilla

```bash
python lab_self_defense.py
```

Esperado: `template_only` y `template_checks_passed: true`. `runtime_enforcement_verified` queda false: verificar texto no demuestra que systemd esté aplicándolo.

**No ejecutes `deploy/install-service.sh` como parte de este paso.** Es un instalador antiguo que sí cambia el sistema e inicia un servicio; este laboratorio no lo invoca. La plantilla contiene un límite MemoryMax de 6G que aún requiere calibración para una VM/equipo de pocos recursos.

## Prueba 2 · Auxiliares benignos propios

```bash
python lab_self_defense.py --execute-benign
```

La opción autoriza iniciar y cerrar auxiliares ficticios, incluida la terminación de uno de ellos con SIGTERM. Ningún malware o tarea real se ejecuta.

Esperado en tu VM, usando el usuario normal:

| Campo | Resultado esperado |
| --- | --- |
| status | runtime_settings_verified_with_security_gaps |
| guard.no_new_privs | true |
| guard.dumpable | 0 |
| guard.core_limits | [0, 0] |
| guard.uid | distinto de 0 |
| duplicate_instance_refused | true |
| orderly_stop_verified | true |
| same_uid_sigterm_stopped_lab_helper | true |
| root_resistant | false |
| same_uid_signal_resistant | false |
| service_installed / kernel_modified / other_processes_targeted | false |

El estado incluye **security_gaps** porque se verifican opciones y ciclo de vida, no blindaje completo. SIGTERM exitoso es la brecha que se quiere medir, no una señal de que el producto deba declararse protegido.

### Interpretar la comparación de memoria
- `guard_denial_observed_with_positive_control`: se pudo abrir el control y el auxiliar endurecido lo denegó. Evidencia diferencial sobre esos auxiliares, sin leer memoria.
- `environment_denied_both_not_attributable_to_guard`: el entorno denegó ambos. No se atribuye esa protección a IMMUNE.
- `hardened_access_not_denied_in_this_environment`: el acceso al auxiliar endurecido no fue denegado; conservar como brecha. No se leyó ni escribió memoria.
- `inconclusive`: no se obtuvo evidencia interpretable. No equivale a protección.

No se desactiva AppArmor, Yama, seccomp o protecciones del host para forzar una comparación. Ninguna de esas comparaciones mide resistencia a todas las interfaces de memoria, amenazas del kernel o procesos privilegiados.

## Informe
Al terminar aparecen las rutas exactas del HTML y JSON dentro de `reports/self-defense-master20-...`. Abre el HTML desde Archivos. No requiere localhost. Los locks ficticios permanecen en el estado de esa corrida y quedan liberados cuando termina el auxiliar; no se usa el PID guardado como autorización para enviar señales.

## Pruebas reales realizadas al entregar
- 25 pruebas aprobadas, incluidas opciones reales del kernel, rechazo de segunda instancia y salida ordenada.
- El mismo UID terminó el auxiliar ficticio con SIGTERM: brecha comprobada.
- La comparación de memoria quedó inconclusa en este entorno.
- Aquí UID=0: el laboratorio devolvió `not_validated`, conservando esa diferencia. No se presentó como validación de usuario normal.
- El paquete aún requiere tu ejecución en la VM como usuario normal.

## Fallos y correcciones
- `not_validated`: revisar opciones del kernel, UID, respuestas IPC, lock y ciclo de vida. No usar sudo para forzar éxito.
- `lock_refused`: la segunda instancia del mismo estado debe ser rechazada. El lock es cooperativo, no una barrera frente a quien puede borrar/modificar archivos del mismo usuario.
- Archivo/estado compartido, enlace o FIFO: rechazo antes de declarar listo al auxiliar.
- `NoNewPrivileges`, dumpable o core no verificables: fallo explícito; no devolver un estado de protección ficticio.
- Vida/IPC excedido: el supervisor cierra únicamente los Popen que creó. La limpieza no apunta a PID arbitrarios.

**Pendiente para autoprotección de producción:** separación efectiva de cuentas, código instalado con permisos administrados, política MAC validada, integración del worker real y pruebas del servicio activo/reinicio. Incluso una separación correcta no garantiza resistencia a root o al kernel. Estas tareas siguen siendo requisitos antes de comercializar; no se ocultan por completar el número del paso.

## Fuentes primarias consultadas
- Kernel Linux: https://docs.kernel.org/userspace-api/no_new_privs.html
- Kernel Linux / Yama: https://docs.kernel.org/admin-guide/LSM/Yama.html

Los resultados del laboratorio proceden de ejecución local, no de esas páginas. Las fuentes explican los límites de los mecanismos; no certifican IMMUNE.
