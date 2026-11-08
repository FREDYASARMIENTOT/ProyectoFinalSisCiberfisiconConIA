# REQUIREMENTS — Especificación de requisitos

| Campo | Valor |
|---|---|
| Versión | 0.1 |
| Fecha | 2026-11-07 |
| Fuente principal | Enunciado del estudiante (SPEC-DRIVEN MASTER PROMPT) |
| Fuente secundaria | `references/digital_twins_Tao_2019.pdf` (marco conceptual de gemelos digitales) |
| Guía docente | **NO LOCALIZADA** — requisitos marcados `PENDIENTE DE CONTRASTE` |

## Convenciones

- **Prioridad**: `MUST` (obligatorio), `SHOULD` (deseable), `COULD` (opcional).
- **Verificación**: `T` prueba automatizada, `D` demostración manual, `I` inspección documental/código, `A` análisis.
- **Estado**: `NOT TESTED`, `PASS`, `FAIL`, `BLOCKED`, `PARTIAL`. Ningún requisito pasa a `PASS` sin evidencia en `evidence/`.
- Los requisitos marcados `PENDIENTE DE CONTRASTE` provienen del enunciado y deben validarse contra la guía oficial cuando esté disponible.

---

## 1. Requisitos funcionales

### RF-01 — Inicialización de cámara · MUST · T/D

El firmware de la ESP32-CAM debe inicializar el sensor de cámara al arrancar y reportar por serial y por HTTP si la inicialización fue exitosa, indicando el modelo de sensor detectado (`OV2640`, `OV3660`, `OV5640` u otro) y la resolución configurada.

**Criterio de verificación:** mensaje de arranque con `camera_status=OK` y sensor identificado; `GET /api/status` devuelve `camera.initialized=true`.

### RF-02 — Visualización de imágenes en Windows 11 · MUST · D/T

El dispositivo debe exponer un flujo MJPEG (`/stream`) y una captura individual (`/capture`) accesibles desde el PC en la LAN, visualizables en el navegador y consumibles por Python.

**Criterio:** el navegador muestra vídeo fluido y `GET /capture` devuelve un JPEG válido (`Content-Type: image/jpeg`).

### RF-03 — Recepción y procesamiento en Python · MUST · T

Un cliente Python debe recibir imágenes de la ESP32-CAM (o de la webcam local en modo simulación), decodificarlas con OpenCV y entregarlas al pipeline de visión a una tasa mínima de 5 FPS a 640×480.

**Criterio:** prueba de integración que consume N frames y verifica dimensiones, tipo y tasa.

### RF-04 — Detección de rostros · MUST · T

El sistema debe detectar rostros en cada frame con Haar Cascade y reportar cantidad, caja delimitadora y tiempo de inferencia.

**Criterio:** prueba con imágenes de referencia detecta el rostro esperado; prueba con imagen sin rostro reporta 0.

### RF-05 — Entrenamiento del modelo de reconocimiento · MUST · T

El sistema debe permitir capturar y etiquetar un conjunto de imágenes autorizado y entrenar un modelo LBPH persistible (`models/lbph_model.yml` + metadatos).

**Criterio:** script de entrenamiento produce el modelo y un reporte con número de sujetos, muestras y parámetros.

### RF-06 — Distinción autorizado / no reconocido · MUST · T

El sistema debe aplicar una política de umbral explícita sobre la distancia LBPH: distancia ≤ umbral ⇒ identidad autorizada; distancia > umbral ⇒ `UNKNOWN`. El umbral debe ser configurable y quedar registrado en el gemelo digital y en los logs.

**Criterio:** pruebas con rostro autorizado y con rostro no autorizado dentro de las condiciones evaluadas; matriz de confusión documentada.

### RF-07 — Decisión interpretable · MUST · T/I

Cada frame procesado debe producir una decisión con: identidad, confianza/distancia, umbral aplicado, motivo (`recognized`, `below_threshold`, `no_face`, `model_missing`, `error`) y timestamp.

**Criterio:** el log y la interfaz muestran el motivo, no solo el resultado.

### RF-08 — Recepción de comandos por Wi-Fi · MUST · T/D

La ESP32-CAM debe exponer una API HTTP autenticada o restringida a LAN para recibir comandos de actuación (`led`, `servo`, `reset`) y responder con JSON.

**Criterio:** `POST /api/control` devuelve `200` con `accepted=true` y el estado aplicado.

### RF-09 — Actualización de indicadores físicos · MUST · D

Cuando existan indicadores (LED integrado, LED externo, servo), el dispositivo debe aplicarlos y reflejarlos en su telemetría.

**Criterio:** observación física del LED/servo + telemetría coherente. Si no hay servo, el requisito se limita al LED y se documenta.

### RF-10 — Interfaz web de estado · MUST · D

La aplicación Python debe servir una interfaz web local que muestre: vídeo o última captura, recuadro de detección, identidad, confianza, estado de conexión, última orden, ACK, estado de indicadores y registro de eventos.

**Criterio:** la interfaz se actualiza en menos de 1 s tras un cambio de estado.

### RF-11 — Estado de conexión del dispositivo · MUST · T

El gemelo digital debe exponer `device_connected`, `last_seen`, `communication_latency_ms` y `camera_status`, calculados a partir de telemetría real.

**Criterio:** al desconectar la ESP32, `device_connected=false` en ≤ 5 s; al reconectar, vuelve a `true`.

### RF-12 — Detección de pérdida de comunicación · MUST · T

Un watchdog debe marcar `COMM_LOST` cuando no se reciba telemetría en `N` segundos, registrar el evento y reintentar la conexión con backoff.

**Criterio:** prueba de integración con servidor simulado que deja de responder; se observa la transición y el reintento.

### RF-13 — Registro de eventos y errores · MUST · T

Todos los eventos relevantes (arranque, conexión, detección, decisión, comando, ACK, timeout, error) deben registrarse con timestamp ISO 8601, `device_id`, severidad y payload, en archivo JSONL rotativo y en memoria para la interfaz.

**Criterio:** el archivo de log contiene los eventos de una sesión de prueba y puede reconstruirse la secuencia.

### RF-14 — Sincronización estado digital ↔ respuesta física · MUST · T/D

El gemelo digital debe distinguir `commanded_action` (esperado) de `physical_ack` (confirmado). Una orden enviada sin ACK no puede mostrarse como acción física ejecutada.

**Criterio:** prueba con ACK y prueba con pérdida de ACK; la interfaz muestra estados distintos.

### Requisitos derivados

| ID | Requisito | Prioridad | Verificación |
|---|---|---|---|
| RF-15 | `GET /api/status` debe devolver telemetría completa (uptime, RSSI, heap libre, estado de cámara, LED, servo, versión de firmware). | MUST | T |
| RF-16 | El umbral LBPH y los parámetros de cámara deben ser configurables por archivo de configuración, sin recompilar. | SHOULD | I/T |
| RF-17 | El sistema debe operar en modo `simulation` con webcam local o video pregrabado cuando la ESP32-CAM no esté disponible, marcando claramente los datos como simulados. | SHOULD | T |
| RF-18 | El firmware debe identificarse con `device_id` único y versión, visibles en `/api/status`. | MUST | T |

---

## 2. Requisitos no funcionales

| ID | Requisito | Prioridad | Verificación |
|---|---|---|---|
| NFR-01 | Latencia orden→ACK en LAN ≤ 1000 ms (p95). | MUST | T |
| NFR-02 | Pipeline de visión ≥ 5 FPS a 640×480 en el PC de desarrollo. | SHOULD | T |
| NFR-03 | Reconexión automática tras restablecer la red en ≤ 15 s. | MUST | T |
| NFR-04 | Consumo de RAM del proceso Python ≤ 1 GB en operación normal. | SHOULD | T |
| NFR-05 | Reproducibilidad: `requirements.txt` fijado y scripts idempotentes. | MUST | I |
| NFR-06 | Privacidad: las imágenes no salen de la LAN; el dataset se almacena localmente y se excluye del repositorio. | MUST | I |
| NFR-07 | Mantenibilidad: separación en paquetes `camera`, `vision`, `recognition`, `communication`, `twin`, `app`. | MUST | I |
| NFR-08 | Portabilidad: Python ≥ 3.11 (probado en 3.14) y PowerShell 7 en Windows 11. | SHOULD | T |
| NFR-09 | Seguridad: sin credenciales en el repositorio; endpoints de control solo en LAN; validación de payloads. | MUST | I/T |
| NFR-10 | Trazabilidad: todo evento con timestamp, `device_id` y severidad. | MUST | T |

---

## 3. Restricciones técnicas

- **RT-01**: La ESP32-CAM clásica no tiene USB nativo; requiere adaptador USB-UART y modo bootloader (GPIO0 a GND) para flashear.
- **RT-02**: La alimentación debe ser 5 V con capacidad ≥ 1 A; el módulo es sensible a caídas de tensión durante Wi-Fi + cámara.
- **RT-03**: El servo, si existe, no debe alimentarse desde el regulador de 3.3 V de la placa.
- **RT-04**: El firmware debe compilar con el núcleo ESP32 instalado (3.3.12 detectado) y la configuración de placa que corresponda al modelo real.
- **RT-05**: El reconocimiento LBPH requiere rostros alineados y condiciones de iluminación controladas; no es un sistema biométrico de seguridad.

---

## 4. Requisitos pendientes de contraste con la guía docente

| Tema | Estado | Acción |
|---|---|---|
| Entregables exactos y ponderación | PENDIENTE DE CONTRASTE | Solicitar guía al estudiante |
| ¿Se exige clasificación de emociones? | PENDIENTE DE CONTRASTE | No implementar hasta confirmar |
| ¿Se exige un modelo específico (Eigenfaces/Fisherfaces/LBPH/CNN)? | PENDIENTE DE CONTRASTE | LBPH por defecto |
| ¿Se exige servo/seguimiento motorizado? | PENDIENTE DE CONTRASTE | Implementar solo si hay hardware |
| Formato de informe y sustentación | PENDIENTE DE CONTRASTE | Ajustar `docs/` |
