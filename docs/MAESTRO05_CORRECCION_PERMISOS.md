# Paso 5: corrección de permisos del entorno virtual

Objetivo → permitir crear el entorno con una máscara de permisos habitual en Ubuntu, conservando la validación estricta.

Qué se construye → creación secuencial con umask 077, restaurada en finally tanto si funciona como si falla. Solo afecta a entornos nuevos. No se cambian permisos de directorios existentes.

Archivos → immune_local/local_setup.py; tests/test_master_setup.py; README.md y docs/MAESTRO05_VM.md con la ruta de esta entrega.

Cómo ejecutar/probar → extraer en una carpeta nueva llamada immune_maestro_paso05_corregido dentro de ~/proyectos. Ejecutar sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso05_corregido
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso05.sh
bash scripts/instalar_paso05.sh verify
```

Pruebas → 37 pruebas del instalador ejecutadas: OK. Se comprobó creación/reutilización con umask 0002 y 0000, restauración de la máscara tras un fallo simulado y rechazo de un directorio existente con escritura de grupo sin modificarlo. No se repitió la suite completa ni se ejecutó la verificación real en la VM del usuario.

Análisis de fallos → antes de corregir, se reprodujo ValueError de safe_directory con umask 0002: EnvBuilder creaba la carpeta con permisos 775. Esto explica el error del test informado; el motivo exacto de cualquier otra fila blocked se debe revisar en su informe.

Correcciones → los entornos nuevos ahora se crean con permisos 700. La máscara anterior siempre se restaura. El instalador es secuencial; umask pertenece al proceso y no se debe usar este flujo simultáneamente en varios hilos. Los informes de validación anteriores son históricos.

Resultado esperado en la VM → prepare: prepared; pruebas: 37 y OK; verify: verified y runtime_verified true si las seis comprobaciones y dependencias pasan. Si sigue blocked, revisar errors y checks en el nuevo report.json. No ejecutar sobre el entorno anterior 775: esta entrega usa una carpeta nueva y conserva el trabajo anterior.

Límites → este arreglo no certifica protección antivirus ni zero-days; las pruebas reales de ClamAV y aislamiento siguen dependiendo de la VM.
