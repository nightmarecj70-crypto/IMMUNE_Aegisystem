# Paso 30: candidata de laboratorio

## Objetivo
Congelar el código comprobado y distinguir integridad de preparación comercial. Las tres metas del proyecto se mantienen; su cumplimiento completo sigue pendiente.

## Qué se construye
`release_audit.py` compara las huellas del manifiesto y el inventario Python congelado. Detecta cambios, archivos Python añadidos o retirados. Valida un registro que conserva requisitos pendientes. `release_immune.py` genera informes JSON/HTML locales. No instala servicios ni ejecuta muestras.

## Archivos e integración
Se añaden `immune_local/release_audit.py`, `release_immune.py`, `tests/test_master_release.py`, `scripts/validar_paso30.sh`, `candidate_record.json`, `frozen_sources.json` y esta documentación. El núcleo del Paso 29 se conserva. `delivery_record.json` es histórico del Paso 28; el estado reciente está en `candidate_record.json`. Núcleo 0.8.0; distribución IMMUNE-Linux-lab-rc1.

## Cómo ejecutar en Ubuntu de la VM
1. Conserva la carpeta anterior y sus informes privados. Descarga y extrae el ZIP en `~/proyectos`; se creará `immune_maestro_paso30`.
2. Abre una terminal dentro de Ubuntu y ejecuta:

```bash
cd ~/proyectos/immune_maestro_paso30
python3 -m venv venv
source venv/bin/activate
bash scripts/validar_paso30.sh
python release_immune.py
```

Si falta venv, instala la dependencia con `sudo apt install python3-venv` y repite su creación. No uses sudo para ejecutar IMMUNE. No hace falta copiar modelos o configuración para esta auditoría.

## Pruebas y resultado esperado
15 pruebas nuevas de registro e integridad. Después, el informe debe indicar `laboratory_candidate_verified_commercial_blocked`, diferencias vacías e integridad verificada. El código de salida 0 corresponde a integridad; comercial sigue false. Los resultados de esta VM son nuevos: no se presentan las pruebas del desarrollador como ejecutadas aquí.

## Análisis de fallos
`integrity_failed`: no utilices el paquete como candidata congelada; revisa los archivos indicados y compara con una extracción nueva. Un error de permisos o directorio requiere ejecutar desde la carpeta indicada con tu usuario. No borres estados anteriores ni informes para resolverlo.

## Correcciones
No regeneres huellas para ocultar modificaciones. Un cambio posterior exige nueva versión, revisión y pruebas pertinentes. Las huellas locales no autentican autoría; quien modifique código y manifiestos puede alterar la auditoría. Archivos extra no Python no se inventarían exhaustivamente. No hay firma de lanzamiento.

No repitas las 48 horas por este empaquetado: el código anterior permanece intacto. Conserva su evidencia externa. Los modelos, configuración local, bases y reportes privados no se incluyen en el ZIP.
