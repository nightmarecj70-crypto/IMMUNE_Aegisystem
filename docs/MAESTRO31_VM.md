# Paso 31: guía de arranque

## Objetivo
Contener acciones dentro de un flujo que pertenece a IMMUNE sin modificar archivos originales. Primer componente, no interceptación global ni cierre de la brecha comercial.

## Qué se construye
ActiveFlow almacena los bytes y su hash en SQLite privado. submit retiene; approve exige hash y revisión explícita; revoke cancela permiso antes del envío; dispatch reclama una vez y llama al ejecutor confiable; restore_bytes devuelve copia sin autorizar. El scanner y runner se inyectan como dependencias. Ninguno debe proceder de una muestra no confiable.

Datos: máximo64KiB/solicitud,100solicitudes por estado. Sin eliminación automática. Errores de análisis dejan unavailable y bloquean aprobación. no_match no habilita confianza. dispatching tras interrupción requiere reconciliación: no relanzar automáticamente.

## Archivos e integración
Nuevos: immune_local/active_flow.py, flow_immune.py, tests/test_master_active_flow.py, scripts/validar_paso31.sh y documentación. Python anterior intacto. La carpeta rc1 no cambia.

Esta rama de desarrollo no conserva su condición congelada. Los registros candidate_record y delivery_record son históricos del paquete anterior; no usar release_immune.py para aprobar esta rama. El Paso31 no está conectado al launcher general, ClamAV real ni sandbox: aporta su contrato inicial. flow_immune.py solo permite ejecutar los bytes de un print fijo benigno. Su scanner es un doble no_match. No acepta rutas arbitrarias ni autoriza programas del usuario.

## Cómo ejecutar en Ubuntu
Extraer ZIP en ~/proyectos, conservar carpeta30. En Ubuntu, no PowerShell:

```bash
cd ~/proyectos/immune_maestro_paso31
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso31.sh
```

Si falta venv: sudo apt install python3-venv y repetir creación. Ejecutar pruebas como usuario normal. No requiere modelos, red ni ClamAV.

## Pruebas
23 pruebas específicas con datos benignos, dobles y estados temporales. La demo después debe indicar passed_fixed_fixture, blocked_before_approval=true, fixed_benign_runner_calls=1 y duplicate_dispatch_blocked=true. report.json está en reports/flow-master31-… . Recuperar bytes no libera el estado.

## Análisis de fallos
No_match no basta para ejecutar: la retención es intencional. Cuota, corrupción o identidad errónea bloquean. Un error del ejecutor queda failed; una caída después de consumir queda dispatching y no se reintenta. Directorios deben pertenecer al usuario y ser privados. No resolver con sudo, chmod777 o borrar estados reales.

## Correcciones y límites
La primera invocación de pruebas del desarrollador se lanzó desde carpeta30 y no encontró el script; se corrigió el directorio. Se añadió rechazo de padres enlazados antes de crear estado. No hay identidad IPC, expiración de permisos, bitácora por transición ni aislamiento del ejecutor en este paso. Validación de permisos por rutas no resiste carreras de un adversario del mismo UID. SQLite y código del usuario pueden modificarse por ese usuario o root. El ejecutor inyectado debe imponer sus límites; solo la demo fija tiene timeout3s. Un código de salida normal no acredita seguridad. restore_bytes recupera datos en memoria: un adaptador futuro deberá crear destinos exclusivos sin sobrescribir originales.

El cierre de la brecha exige servicio dedicado, sandbox verificado y mecanismos de interceptación de alcance documentado en32–33. No introducir scanner o runner arbitrarios en producción usando esta demo.
