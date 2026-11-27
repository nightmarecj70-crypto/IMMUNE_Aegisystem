> Documento histórico de la edición 0.1.0. Para la entrega actual sigue README.md, PASO_A_PASO_WSL.md y VALIDACION_PASO2.md.

# Corrección de portabilidad de la prueba SLM

El usuario reportó 1 fallo en `test_slm_output_is_only_candidate`: el resultado era `error` en vez de `candidate`. El traceback no mostraba `reason`, así que no permite confirmar la causa exacta en su equipo.

Se encontró una dependencia ambiental innecesaria: dos pruebas usaban `/usr/bin/true` como sustituto del ejecutable. El validador rechaza enlaces simbólicos y archivos ausentes. Se reprodujo un rechazo previo al runner usando un enlace temporal: `llama_cli debe ser un archivo local absoluto, sin enlace`.

Ahora ambas pruebas crean un archivo temporal regular y simulan el proceso. La prueba de hash exige además el motivo correcto, para evitar que otro error la haga pasar. La aserción del candidato imprime el resultado completo si falla. Se añadió una regresión que confirma que un ejecutable enlazado sigue siendo rechazado antes de ejecutar el motor. No se relajó la validación del producto.

Resultado local: 34 pruebas totales, 32 aprobadas y 2 omitidas. Sigue pendiente confirmar la corrección en el entorno del usuario. No se ejecutó un modelo SLM real.
