# Revisión actual: IMMUNE 40 R1

Lee primero `LEEME_CORRECCION40_R1.md`. Esta revisión conserva trazas inconclusas; no resuelve por sí sola el fallo histórico ni habilita venta.

---

# IMMUNE · candidata Paso40

Entrega vigente: **IMMUNE-Linux-lab-rc2-step40**, núcleo **0.8.0**. Lee [LEEME_PASO40.md](LEEME_PASO40.md) y ejecuta `python3 lab_candidate40.py --run`.

Fuentes congeladas y firmas de laboratorio; las ocho brechas comerciales siguen parciales o pendientes. No se inicia48h ni se cambia la instalación de la VM. Paso36D requiere diagnóstico y nueva validación. Los documentos, manifiestos y candidatas de pasos anteriores se conservan como historial; no sustituyen `dist40/candidate.json`.

## Base histórica conservada

# IMMUNE · corrección Paso32-r1
Consultar docs/CORRECCION32_VM.md: actualización de la instalación32 existente, manteniendo las protecciones del broker y separando el executor en otra cuenta.

Código de laboratorio, núcleo0.8.0; comercialización pendiente. Solo controles benignos incorporados.
No usar el instalador inicial. Usar scripts/update_service32.py (plan por defecto).
Guía anterior MAESTRO32_VM es histórica y queda reemplazada por CORRECCION32_VM.
# IMMUNE_Aegisystem
