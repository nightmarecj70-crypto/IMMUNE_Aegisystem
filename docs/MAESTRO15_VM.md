# Paso 15 · Advertir y elegir una revisión aislada

## Objetivo

Construir la primera capa de alertas de ingeniería social con elección explícita. Ante un HTML local ficticio, mostrar las señales soportadas y permitir cancelar o revisar su texto en una copia aislada. La revisión no aprueba el dominio ni activa reglas.

**Alcance actual:** continuación de revisión textual sin conexión. No abre la web real, no ejecuta JavaScript, no permite formularios y no descarga. La meta de navegación real aislada se conserva como trabajo pendiente: necesitará un perfil de navegador con sus procesos/dependencias y validación propia. Este backend no se presenta como navegación protegida ya implementada.

## Qué se construye y cómo se integra

- `immune_local/social_review.py`: lectura acotada de HTML, advertencias usando los filtros existentes y flujo de elección/consentimiento. Comprueba la huella del contenido revisado antes de continuar.
- `immune_local/preview_renderer.py`: transforma HTML tratado como datos en texto limitado a 1000 caracteres. Omite cuerpos de script, estilos y contenido embebido; no interpreta páginas como un navegador.
- `lab_social_review.py`: menú opcional de terminal e informes HTML/JSON inertes. Por defecto cancela.
- `examples/social_suspicious_paso15.html`: solicitud ficticia de contraseña, presión sobre cuenta y formulario hacia otro origen sin HTTPS.
- `examples/social_control_paso15.html`: texto de estudio sin las señales actuales.
- `examples/social_quoted_paso15.html`: cita educativa que activa una falsa alarma conocida; no se oculta para aparentar precisión.
- `tests/test_master_social_review.py` / `scripts/validar_paso15.sh`: 28 pruebas nuevas de lectura, consentimiento, huellas, salida inerte y backend doblado.

No se modifica ningún archivo Python anterior. Se reutiliza `filters.inspect` sin cambiar reglas y el sandbox con traza externa del Paso 14. No se repiten pruebas anteriores sin cambios.

La copia HTML se codifica como Base64 dentro de un visor Python incorporado confiable. El contenido recibido nunca se concatena como instrucciones Python. Solo ese visor se ejecuta en el sandbox; el HTML se analiza como datos. Los límites del Paso 13 y la observación del Paso 14 siguen vigentes. Una vista se muestra solo si se completa la observación externa y el contrato de salida; una actividad seleccionada inesperada de conexión, creación de proceso, ejecución nativa o acceso de escritura al señuelo impide mostrarla.

## Advertencias y límites

- Solicitud de contraseña o código y presión de suspensión de cuenta, según las frases actualmente soportadas.
- Formulario de contraseña que apunta a otro origen o transporte no HTTPS, según el DOM estático recibido.
- No encontrar esas señales mantiene `assessment: unknown`, nunca `safe: true`.
- El origen es declarado por el usuario, no autenticado. No se consulta DNS ni reputación, ni se visita ninguna URL.
- Texto educativo puede causar alertas; scripts, cambios dinámicos, formularios complejos y frases no contempladas pueden causar omisiones. No se mejoró precisión en este paso ni se corrió el SLM.
- La vista puede omitir información y truncar texto. Contar enlaces/formularios no verifica sus destinos ni los abre.
- La salida textual se guarda en el informe local privado; usa solo ejemplos ficticios, sin datos personales ni claves.

## Preparación en tu VM Ubuntu

1. Descarga `immune_maestro_paso15.zip` dentro de Ubuntu.
2. En **Archivos → Descargas**, clic derecho → **Extraer aquí**.
3. Mueve la carpeta que contiene `immune.py`, `lab_social_review.py`, `immune_local` y `tests` a `~/proyectos/immune_maestro_paso15`.
4. Ejecuta cada línea en la terminal:

```bash
cd ~/proyectos/immune_maestro_paso15
ls lab_social_review.py tests/test_master_social_review.py
bash scripts/instalar_paso05.sh prepare
source venv/bin/activate
bash scripts/validar_paso15.sh
```

Espera **28 pruebas y OK**. No uses `sudo` para ejecutar IMMUNE. No descargues otro modelo ni cambies AppArmor. La vista usa los mismos componentes de aislamiento y trazado que ya comprobaste en la VM.

## Prueba 1 · Advertir y cancelar

```bash
python lab_social_review.py
```

El archivo predeterminado es `examples/social_suspicious_paso15.html`; la URL declarada es `https://school.example.invalid/`. Ninguna URL se abre.

Espera advertencias por presión, solicitud de contraseña, formulario hacia otro origen y transporte no HTTPS. Resultado final:

- `status: cancelled`.
- `assessment: review`.
- `sandbox_attempted: false`.
- Ninguna página ejecutada, formulario enviado ni confianza añadida.

Cancelar confirma ese comportamiento del flujo; no indica que se haya bloqueado una web ya abierta en otro navegador.

## Prueba 2 · Elegir la vista aislada

```bash
python lab_social_review.py --interactive --execute-benign
```

La terminal muestra la advertencia y la huella. Cuando aparezca la elección, escribe exactamente:

```text
AISLAR
```

y presiona Enter. Cualquier otra respuesta, o Enter sin texto, cancela. `--execute-benign` autoriza ejecutar el visor incorporado dentro del sandbox, no los scripts de la página. La palabra AISLAR expresa que entendiste el alcance de la revisión textual.

Espera:

- `status: isolated_preview_completed`.
- `sandbox_attempted: true`.
- `isolated_review.preview.preview_text` con el texto de la solicitud ficticia.
- `isolated_review.execution.observation_completed: true`.
- `actual_web_navigation_available: false`.
- `original_page_code_executed: false`, `network_page_requested: false`, `forms_submitted: false`, `downloads_started: false`.
- `trust_auto_added: false` y `active_rules_changed: false`.

No aparece un navegador navegando al sitio. La vista es texto en el informe. No hay campos para escribir contraseñas ni enlaces activos. El script ficticio `throw new Error(...)` no debe aparecer como texto de la vista ni ejecutarse.

## Prueba 3 · Control sin señal

```bash
python lab_social_review.py --file examples/social_control_paso15.html
```

Espera `assessment: unknown`, ninguna señal y `status: cancelled`. Esto es ausencia de las señales soportadas en ese ejemplo, no aprobación de seguridad. Para revisarlo como texto aislado, agrega `--interactive --execute-benign` y elige AISLAR.

## Prueba 4 · Falsa alarma educativa explícita

```bash
python lab_social_review.py --file examples/social_quoted_paso15.html
```

Espera `password_request` aunque sea una cita educativa ficticia. El filtro existente no entiende completamente la intención del texto. Esta prueba documenta el límite, no intenta clasificar la cita como ataque confirmado. No se añade confianza para ocultar la alerta.

## Abrir el informe en el navegador

La terminal imprime `Informe visual:`. En **Archivos → carpeta personal → proyectos → immune_maestro_paso15 → reports**, abre la carpeta `social-master15-...` más reciente y haz doble clic en `report.html`.

No necesitas localhost ni extensión. El HTML del informe escapa todos los valores y aplica CSP sin red, formularios ni código activo. No incluye el HTML original como página ejecutable. No confundir el informe seguro para leer con una garantía de seguridad del origen declarado.

## Alternativa sin menú: huella explícita

Si necesitas automatizar la prueba de la muestra ficticia conocida:

```bash
HTML_SHA="$(sha256sum examples/social_suspicious_paso15.html | cut -d ' ' -f 1)"
python lab_social_review.py --choice isolate --sha256 "$HTML_SHA" --acknowledge-warning --execute-benign
```

Debes revisar el ejemplo antes de autorizar. Si cambia después de calcular la huella, se rechaza y requiere una nueva revisión. El menú interactivo fija automáticamente la huella mostrada antes de tu elección.

## Análisis de fallos y correcciones

- `awaiting_consent`: falta autorización de ejecución o reconocimiento de la advertencia; no se ejecuta el sandbox. No se toma una espera ni un clic genérico como consentimiento.
- Huella distinta: el HTML cambió; revisar de nuevo. No recalcularla para ocultar un cambio no revisado.
- `isolated_preview_unavailable`: falta completar el sandbox, la traza o el contrato de salida. `preview` permanece `null`. Comparte `isolated_review.execution.status`, `reason` si aparece, `diagnostic` y `trace`.
- `unexpected_selected_activity: true`: la vista no se acepta por actividad seleccionada inesperada. Conserva el informe.
- HTML mayor de 16 KiB, UTF-8 inválido, enlace simbólico o archivo no regular: rechazo previo. No se elimina el límite para forzar entrada.
- Una alerta en texto educativo es una falsa alarma conocida, no un fallo oculto. La calibración requiere casos nuevos y evidencia, no una lista blanca automática.

No se abre la página real como alternativa si falla el aislamiento. Tampoco se muestran resultados parciales como aprobados.

## Resultados reales de desarrollo

28 pruebas nuevas aprobadas. Flujo real de advertencia/cancelación completado, con las cuatro señales esperadas y sin ejecución. La vista aislada se intentó y quedó **isolated_preview_unavailable** porque el probe de bubblewrap agotó el tiempo en este entorno. No se ejecutó la copia y no se presentó una vista sin aislamiento.

La generación de la vista y el flujo completo se probaron con dobles del backend, no con aislamiento real aquí. La integración real del visor queda pendiente en tu VM; tu informe anterior sí comprobó el sandbox y la traza del Paso 14. No se ocultaron fallos ni se relajaron controles. Los archivos Python anteriores se conservaron sin cambios.
