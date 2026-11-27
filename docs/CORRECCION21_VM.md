# Corrección del Paso 21

Objetivo: corregir la prueba real de trazas al ejecutarla desde un venv.

Causa: sys.executable puede terminar en /venv/bin/python. El lector requiere python3; el sandbox de producción utiliza /usr/bin/python3. La prueba ahora usa ese mismo intérprete. No se cambió el lector ni el filtro.

Archivos modificados: tests/test_master_sandbox_trace.py. Archivo nuevo: tests/test_master_trace_interpreter.py (regresión con traza ficticia). El resto del núcleo se conserva.

En Ubuntu, extrae esta carpeta completa dentro de ~/proyectos. Luego:

```bash
cd ~/proyectos/immune_maestro_paso21_corregido
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
python -m unittest discover -s tests -p test_master_trace_interpreter.py -v
python -m unittest discover -s tests -p test_master_sandbox_trace.py -v
python lab_platform.py --probe-filter
```

Resultados esperados: 1 prueba de regresión OK; 26 pruebas de trazas OK; informe native_filter_verified. No hace falta repetir las 23 de plataforma ni las 21 de sandbox ya superadas en tu VM, porque sus componentes no se modificaron en esta corrección.

Pruebas realizadas al entregar: regresión nueva 1/1 aprobada con doble. Suite de trazas: 25 aprobadas y 1 fallida por PTRACE_TRACEME no permitido en este entorno de desarrollo. No se atribuye este fallo a tu VM: tu ejecución sí pudo generar la traza. La ejecución real corregida queda pendiente de tu comprobación. No se afirma aprobación completa.

Si aparece inconclusive, comparte el fallo completo. Si aparece Operation not permitted, comparte ese diagnóstico sin desactivar protecciones globales. ARM real continúa pendiente.
