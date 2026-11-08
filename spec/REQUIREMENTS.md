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

## 0. Fuentes y alineación con el material del docente

| Código | Fuente | Ubicación |
|---|---|---|
| `DOCENTE` | Código/enunciado del curso 2026-2E (IA para Sistemas Ciberfísicos) | `references/teacher_code/`, `references/COURSE_PAGE_2026-2E.md` |
| `ENCARGO` | Enunciado del proyecto entregado por el estudiante (SPEC-DRIVEN MASTER PROMPT) | Conversación del proyecto |
| `DERIVADO` | Requisito técnico derivado del análisis (no exigido explícitamente) | Este documento |

### 0.1 Lo que el material del docente sí establece

| Tema | Evidencia en el material | Requisito |
|---|---|---|
| Stream MJPEG | `GET /mjpeg` en el sketch con cámara | RF-02 |
| Detección Haar | `haarcascade_frontalface_default.xml` | RF-04 |
| Reconocimiento LBPH | `cv2.face.LBPHFaceRecognizer_create()` | RF-05, RF-06 |
| Umbral de confianza | `CONFIDENCE_THRESHOLD = 70.0` | RF-06, RF-07 |
| LEDs verde/rojo | `PIN_LED_VERDE`, `PIN_LED_ROJO` | RF-09 |
| Watchdog | `WATCHDOG_TIMEOUT_MS = 300` | RF-12 |
| Control HTTP | `GET /control?status=&angle=` | RF-08 |
| Control UDP | `struct '<Ihb'` | RF-08 (alternativa DevKit) |
| Servo | `ESP32Servo` | **Descartado en v1** (decisión del propietario) |

### 0.2 Lo que el material **no** establece

- Rúbrica con criterios y porcentajes (la página de e-Aulas requiere login).
- Entregables formales, fechas y formato de sustentación.
- Gemelo digital, interfaz web, ACK o telemetría (provienen del `ENCARGO`, no del docente).
- Modelo de placa ni sensor exactos.

> **Regla:** ningún requisito del `ENCARGO` se presentará como exigencia del docente. Se implementará como valor agregado, marcado `ENCARGO` o `DERIVADO`.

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

Cuando existan indicadores (LED integrado o LEDs externos), el dispositivo debe aplicarlos y reflejarlos en su telemetría. En v1 se usan **solo LEDs**; el servomotor está descartado.

**Criterio:** observación física del LED verde/rojo + telemetría coherente. Cada LED externo debe llevar resistencia limitadora y estar documentado en `docs/LED_WIRING.md`.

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
| RF-19 | Cada LED externo debe tener resistencia limitadora de corriente, montaje soldado sin protoboard y diagrama documentado; los GPIO no se fijan hasta confirmar la placa. | MUST | I/D |
| RF-20 | El sistema debe identificar el modelo de placa y el PID del sensor de cámara con diagnóstico no destructivo, y documentarlo antes de fijar la configuración de pines. | MUST | T/I |
| RF-21 | El firmware debe exponer los endpoints compatibles con el material del docente (`/mjpeg`, `/control`) además de la API extendida (`/api/status`). | SHOULD | T |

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
| NFR-11 | No se desactivan protecciones eléctricas (brownout, watchdog) para ocultar problemas de alimentación; se mide y se corrige la causa. | MUST | I/T |
| NFR-12 | El respaldo de la flash debe ser verificable (bloques completos, tamaño, SHA-256 y relectura) antes de cualquier escritura. | MUST | T/I |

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
| Rúbrica, criterios y ponderación | **NO DISPONIBLE** (e-Aulas requiere login; no está en el texto aportado) | Solicitar PDF o captura al estudiante |
| Entregables exactos y formato | PENDIENTE DE CONTRASTE | Solicitar guía al estudiante |
| ¿Se exige clasificación de emociones? | PENDIENTE DE CONTRASTE | No implementar hasta confirmar |
| ¿Se exige un modelo específico (Eigenfaces/Fisherfaces/LBPH/CNN)? | PENDIENTE DE CONTRASTE | LBPH por defecto (coincide con el docente) |
| ¿Se exige servo? | **Descartado por el propietario en v1** | Reevaluar solo si la rúbrica lo exige |
| PDF “Gemelos digitales” del curso (15.3 MB) | Parcial: se tiene Tao et al. 2019 (6.8 MB), no coincide | Solicitar el PDF del curso si es distinto |
| Fechas y formato de sustentación | PENDIENTE DE CONTRASTE | Ajustar `docs/` |

---

## 5. Criterios de cierre de cámara (prioridad Fase 1)

| ID | Criterio | Prioridad | Verificación |
|---|---|---|---|
| P1-C01 | Modelo de placa y pinout confirmados con evidencia fotográfica | MUST | I |
| P1-C02 | OV3660 inicializa sin errores | MUST | T |
| P1-C03 | Frame VGA real de 640×480 | MUST | T |
| P1-C04 | JPEG decodificable y no vacío | MUST | T |
| P1-C05 | Imagen guardada en `evidence/camera/` y mostrada | MUST | I/T |
| P1-C06 | Sin borrado ni escritura no autorizada | MUST | I |
| P1-C07 | Logs, configuración, código y hashes documentados | MUST | I |

> El respaldo completo de 4 MB está **completado** (64/64). El pinout confirmado sigue siendo obligatorio antes de cualquier escritura.

---

## 6. Fase 2 — captura facial y dataset LBPH

| ID | Criterio | Prioridad | Verificación |
|---|---|---|---|
| P2-01 | Firmware compilado desde Arduino IDE | MUST | I |
| P2-02 | Firmware cargado y verificado | MUST | T |
| P2-03 | Previsualización de cámara | MUST | T |
| P2-04 | 13 poses capturadas | MUST | T |
| P2-05 | 5 imágenes válidas por pose | MUST | T |
| P2-06 | Fotografías originales preservadas | MUST | I |
| P2-07 | Metadata completa | MUST | T/I |
| P2-08 | Control de calidad (luz, nitidez, encuadre, landmarks, duplicados) | MUST | T |
| P2-09 | Dataset train/validation/test sin fuga | MUST | T |
| P2-10 | LBPH entrenado y guardado | MUST | T |
| P2-11 | Inferencia con datos independientes | MUST | T |
| P2-12 | Métricas de evaluación documentadas | MUST | I |
| P2-13 | Demostración visual | MUST | T |
| P2-14 | Trazabilidad y documentación | MUST | I |

> No se entrena LBPH hasta verificar **65 imágenes aceptadas** y la distribución del dataset. Las fotos y el modelo no se versionan.
