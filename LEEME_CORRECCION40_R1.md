# IMMUNE · Evidencia de trazas incompletas · 40 R1

## Objetivo

Conservar lo necesario para diagnosticar una nueva observación inconclusa del sandbox. El fallo histórico de cycle-0143 no está resuelto: el intento de red fue denegado, pero quedó una llamada pendiente y la traza original fue descartada. Los 100 controles cortos posteriores no reprodujeron el fallo.

## Qué se construye y cómo funciona

Candidata separada `IMMUNE-Linux-lab-rc3-step40-r1`, núcleo 0.8.0, secuencia de paquete 41. La firma y clave incluidas son de laboratorio; no autentican a un distribuidor independiente. Se conservan las ocho brechas comerciales.

El analizador sigue rechazando observaciones con llamadas pendientes, incluso si encuentra `exit_group` o un marcador de salida. Ahora informa PID, llamada y fase donde empezó cada pendiente, sin copiar sus argumentos al resumen. La lista se limita a 64 entradas; el contador conserva el total.

Los cuatro controles fijos del ensayo integrado solicitan guardar la traza cuando la observación queda incompleta. Se guarda un archivo nuevo, privado0600, de hasta1MiB por control. Una traza mayor se identifica como prefijo truncado. Los errores de lectura/escritura se informan y no convierten el resultado en aprobado. Una carpeta no privada o un destino existente se rechazan. No se garantiza resistencia a otro proceso del mismo usuario ni a root.

Las trazas pueden contener rutas y argumentos del entorno. Se conservan dentro del informe privado y no deben publicarse indiscriminadamente. No hay retención periódica nueva; sigue el límite existente de informes comprobado entre ciclos. Los consumidores que no piden retención mantienen el descarte anterior.

## Archivos

- `immune_local/sandbox_trace.py`: diagnóstico y conservación optativa; mismo criterio de aprobación.
- `immune_local/integrated_lab.py`: conecta la conservación con los cuatro controles benignos.
- `lab_tracecheck40r1.py`: prueba corta explícita de esos cuatro controles, sin SLM, ClamAV o servicios instalados.
- `tests/test_trace_retention40r1.py` y `tests/test_tracecheck40r1.py`: pruebas de límites, privacidad, fallos y conexión del flujo.
- `immune_local/candidate40.py`: identidad y secuencia nuevas; prueba de candidata adaptada a la secuencia.
- `docs/step40/`: estado actualizado con la última evidencia aportada.
- `dist40/`: nueva congelación firmada. No contiene claves privadas.
- `VALIDACION_PASO40_R1.json`: resultados reales de desarrollo, incluido el bloqueo nativo.

Esta carpeta no sustituye la candidata anterior ni actualiza el broker o ejecutor instalados. Las instrucciones antiguas incluidas son históricas; usa este documento para esta revisión.

## Cómo ejecutar y probar

Extrae el ZIP en `/home/charls/proyectos`. Debe aparecer la carpeta `immune_maestro_paso40_r1`. En la terminal de Linux, como charls y sin sudo:

```bash
cd ~/proyectos/immune_maestro_paso40_r1
bash scripts/validar_trazas40r1.sh
```

El script se detiene si alguna prueba falla. Si termina correctamente:

```bash
python3 lab_tracecheck40r1.py --run
```

Ese comando ejecuta únicamente copias de cuatro controles benignos dentro del sandbox y muestra la ruta del informe. No inicia las48horas. Comparte el resultado antes de reiniciar la prueba larga.

Después de verificar esa salida, el piloto de300segundos de la candidata nueva se puede lanzar con el entorno y configuración ya usados:

```bash
source ~/proyectos/immune_maestro_paso36d_r1/.venv/bin/activate
cd ~/proyectos/immune_maestro_paso40_r1
python lab_scheduled36d.py start --config ~/proyectos/immune_maestro_paso36/config36.local.json
```

No reutilices una aprobación de piloto anterior: las fuentes cambiaron. Si el entorno o la configuración no existen, detente y conserva el error; no inventes una ruta ni instales dependencias al azar. El planificador conserva sus límites y requisitos anteriores.

## Pruebas ejecutadas aquí

102 pruebas:101 aprobadas,1 fallo nativo porque este entorno rechaza `ptrace` (`PTRACE_TRACEME: Operation not permitted`). No se omitió ni relajó la prueba. El script exige repetirla en tu VM. Las19 pruebas nuevas de retención y las4 del lanzador aprobaron. Las23 de integración y30 de candidata aprobaron.

Una primera invocación del test del lanzador desde la carpeta superior falló al importar el módulo; desde la raíz del proyecto aprobaron sus4 pruebas. El script entra automáticamente en esa raíz.

La traza de referencia que aportaste se interpretó como observada, con0 pendientes y `ENETUNREACH`. Leer esa evidencia no es una ejecución nativa nueva. No se ejecutaron aquí los cuatro controles reales ni un piloto de48horas.

## Análisis de fallos y correcciones

Se corrige la pérdida de evidencia en el ensayo integrado, no la causa de la llamada pendiente histórica. No se han aumentado los tiempos de ClamAV ni del sandbox, añadido reintentos o ignorado llamadas pendientes.

Si vuelve a fallar, el informe de sandbox muestra `pending_details`, `trace_retention_status` y, cuando exista, `retained_trace_path`. El archivo estará junto al resultado del sandbox, con nombre `inconclusive_network_denied.trace` o el del otro control afectado. Conserva el informe y la traza de esa misma ejecución; no los mezcles con una referencia exitosa.

Una prueba corta aprobada valida esta ruta limitada. La ejecución larga, la recuperación del servicio de producción, la evaluación externa, ARM/móviles, temperatura y las demás brechas siguen pendientes. `commercial_release_ready` permanece en false.
