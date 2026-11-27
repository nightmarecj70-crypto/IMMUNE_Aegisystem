# Conector SLM 0.2.0

La guía vigente es `PASO_A_PASO_WSL.md`. Usa el Qwen2.5-Coder-1.5B-Instruct Q4_K_M que ya descargaste. El modelo pesa aproximadamente 1.12 GB y no se incluye en el ZIP. IMMUNE tampoco distribuye llama.cpp. Sus licencias y pesos se obtienen de sus proyectos respectivos.

La herramienta por lotes `llama-completion` permite `--no-conversation`, `--no-display-prompt` y `--json-schema-file`. Referencia oficial consultada: https://github.com/ggml-org/llama.cpp/blob/master/tools/completion/README.md . Se requiere verificar compatibilidad con la compilación que tienes; no se probó ese binario real en esta entrega.

La plantilla ChatML es específica de Qwen Instruct. No cambiar a cualquier GGUF suponiendo que funcionará igual. `configure_slm.py` verifica la huella del modelo usado anteriormente. El hash fija bytes, no valida la calidad de las respuestas.

La muestra se monta como texto dentro de bubblewrap sin red; no se le da una shell ni herramientas al modelo. Ninguna hipótesis modifica reglas. Los límites de memoria virtual y CPU pueden detener un análisis si el equipo no permite ejecutarlo. Ese resultado se presenta como error, no como archivo seguro.

stdout contiene únicamente el contrato JSON; stderr se recoge por separado con límite agregado. Si el motor imprime banner/estadísticas en stdout, el validador rechaza la respuesta. No se extraen llaves arbitrariamente de una salida mezclada. En un fallo operativo se guarda un fragmento de stderr para diagnóstico; no envíes muestras confidenciales ni compartas diagnósticos sin revisarlos.
