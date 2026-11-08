# ARCHITECTURE — Diseño técnico

| Campo | Valor |
|---|---|
| Versión | 0.1 |
| Fecha | 2026-11-07 |
| Estado | Diseño preliminar; sujeto a confirmación del modelo de placa |

## 1. Vista de contexto

```
┌───────────────────────────── MUNDO FÍSICO ─────────────────────────────┐
│                                                                        │
│   ESP32-CAM (AI-Thinker u otra)          ESP32 DevKit (auxiliar, opcional) │
│   ├─ Sensor OV2640/OV3660                ├─ LEDs (si se usa)               │
│   ├─ LED rojo GPIO33 / flash GPIO4       └─ (sin servo en v1)              │
│   ├─ LEDs externos (GPIO por confirmar)                                   │
│   └─ Wi-Fi STA                                                            │
│                                                                           │
└───────────────┬───────────────────────────────────────────────┬──────────┘
                │ MJPEG / JPEG (HTTP)                            │ HTTP JSON
                │                                                │
┌───────────────▼────────────────────────────────────────────────▼──────────┐
│                        PC — Windows 11 (LAN)                              │
│                                                                           │
│  ┌──────────────┐   frames   ┌──────────────┐   rostros   ┌────────────┐  │
│  │ camera       │───────────▶│ vision       │────────────▶│ recognition│  │
│  │ FrameSource  │            │ Haar Cascade │             │ LBPH       │  │
│  └──────────────┘            └──────────────┘             └─────┬──────┘  │
│         ▲                                                       │         │
│         │                                                       ▼         │
│  ┌──────┴───────┐   comandos   ┌──────────────┐   decisión  ┌────────────┐│
│  │ communication│◀─────────────│ decision     │◀────────────│ threshold  ││
│  │ DeviceClient │─────────────▶│ engine       │             └────────────┘│
│  └──────┬───────┘   ACK        └──────┬───────┘                           │
│         │                             │                                   │
│         │                    ┌────────▼────────┐                          │
│         └───────────────────▶│ twin state      │──────▶ FastAPI + Web UI  │
│                              │ + event log     │        (localhost:8000)  │
│                              └─────────────────┘                          │
└───────────────────────────────────────────────────────────────────────────┘
```

## 2. Componentes

| Componente | Ubicación | Responsabilidad | Estado |
|---|---|---|---|
| Firmware ESP32-CAM | `firmware/esp32cam/` | Cámara, Wi-Fi STA, HTTP server (`/stream`, `/capture`, `/api/status`, `/api/control`), LED/servo, telemetría | No implementado |
| Firmware auxiliar | `firmware/esp32_devkit_aux/` | Indicadores remotos opcionales; se decide tras inventario físico | No implementado |
| Fuente de frames | `python/camera/` | Interfaz `FrameSource`: ESP32 MJPEG, webcam local, archivo | No implementado |
| Detección | `python/vision/` | Haar Cascade, cajas, recorte y normalización | No implementado |
| Reconocimiento | `python/recognition/` | Dataset, entrenamiento LBPH, inferencia y umbral | No implementado |
| Decisión | `python/twin/decision.py` | Política `AUTHORIZED/UNKNOWN/NO_FACE/ERROR` | No implementado |
| Cliente de dispositivo | `python/communication/` | HTTP JSON, timeouts, reintentos, latencia, ACK | No implementado |
| Gemelo digital | `python/twin/state.py` | Estado autoritativo, eventos, snapshot JSON | No implementado |
| Orquestador | `python/app/pipeline.py` | Hilo de captura/proceso, watchdog, comandos | No implementado |
| API y web | `python/app/` | FastAPI, SSE/WebSocket, UI estática | No implementado |
| Scripts | `scripts/` | Inventario, puertos, preflight, compilar, flashear, monitor | Parcial (3 de 6) |

## 3. Flujo de datos

1. El firmware captura un frame JPEG y lo publica en `/stream` (MJPEG) y `/capture`.
2. `Esp32CamClient` mantiene una conexión de streaming y publica el último frame en un búfer de tamaño 1 (descarta frames viejos).
3. El orquestador toma el último frame, lo pasa a `FaceDetector` (Haar) y, por cada rostro, a `LbphRecognizer`.
4. `DecisionEngine` aplica el umbral y produce `Decision` (identidad, distancia, motivo).
5. `DeviceClient` envía la acción correspondiente (`led`, `servo`) con `request_id`.
6. La ESP32 aplica la acción y responde con ACK + estado; el cliente mide la latencia.
7. `TwinState` actualiza `commanded_action` y `physical_ack` por separado; registra un evento.
8. La UI consume `/api/twin` y `/api/events` (SSE o polling) y muestra vídeo anotado en `/video`.

## 4. Máquina de estados

### 4.1 Estado de comunicación

```
INIT ──▶ CONNECTING ──▶ STREAMING ──▶ (operación normal)
             ▲               │
             │               │ timeout / error
             │               ▼
         RECONNECTING ◀── COMM_LOST
             │
             └── backoff exponencial (1, 2, 4, 8 s; máx. 30 s)
```

| Estado | Entrada | Salida | Efecto en el gemelo |
|---|---|---|---|
| `INIT` | arranque | `CONNECTING` | `device_connected=false` |
| `CONNECTING` | inicio/reintento | `STREAMING` o `COMM_LOST` | `device_connected=false` |
| `STREAMING` | primer frame/telemetría | `COMM_LOST` | `device_connected=true` |
| `COMM_LOST` | sin telemetría > 5 s | `RECONNECTING` | `device_connected=false`, evento |
| `RECONNECTING` | backoff | `CONNECTING` | `device_connected=false` |

### 4.2 Estado de rostro

```
NO_FACE ──detección──▶ FACE_DETECTED ──LBPH──▶ AUTHORIZED
   ▲                        │                     │
   └────────pérdida─────────┴────distancia>umbral──▶ UNKNOWN
```

## 5. Protocolo HTTP del dispositivo

### 5.1 `GET /api/status`

```json
{
  "device_id": "esp32cam-a1b2c3",
  "firmware": "1.0.0",
  "uptime_ms": 123456,
  "wifi": { "rssi": -62, "ip": "192.168.1.50" },
  "camera": { "initialized": true, "sensor": "OV3660", "resolution": "640x480" },
  "led": false,
  "servo": null,
  "heap_free": 145000
}
```

### 5.2 `POST /api/control`

Solicitud:

```json
{ "action": "led", "value": true, "request_id": "8f14e45f-ceea-4f3a-9c1d-000000000001" }
```

Respuesta (ACK):

```json
{
  "accepted": true,
  "request_id": "8f14e45f-ceea-4f3a-9c1d-000000000001",
  "applied": { "led": true },
  "device_id": "esp32cam-a1b2c3",
  "ts": 1760000000
}
```

Acciones: `led` (`value`: bool), `status` (`value`: 0/1, compatible con el docente), `ping` (sin efecto). El servo se omite en v1.

### 5.3 Endpoints de imagen

| Endpoint | Método | Respuesta |
|---|---|---|
| `/mjpeg` | GET | `multipart/x-mixed-replace; boundary=frame` (nombre compatible con el docente) |
| `/stream` | GET | Alias de `/mjpeg` |
| `/capture` | GET | `image/jpeg` |
| `/control?status=0\|1` | GET | `200 OK` texto plano (compatible con el docente) |
| `/health` | GET | `200 OK` texto plano |

### 5.4 Seguridad del endpoint de control

- Cabecera opcional `X-Device-Token` validada contra `config/secrets.h`.
- Sin token válido ⇒ `401`.
- El servidor solo escucha en la LAN; no se configura NAT/port forwarding.

### 5.5 Compatibilidad con el material del docente

El sketch del docente expone `GET /mjpeg` y `GET /control?status=1&angle=110`. Para no romper esa interfaz:

| Ruta del docente | Comportamiento en el proyecto |
|---|---|
| `GET /mjpeg` | Idéntico (stream MJPEG) |
| `GET /control?status=0` | LED rojo encendido, verde apagado (estado seguro) |
| `GET /control?status=1` | LED verde encendido, rojo apagado |
| `angle` | Se acepta y se ignora (no hay servo en v1); se registra en el log |

La API extendida (`/api/status`, `/api/control` JSON, ACK) convive con la anterior; el cliente Python del proyecto usará la extendida, y el código del docente seguirá funcionando con la básica.

## 6. Modelo del gemelo digital

```json
{
  "timestamp": "2026-11-07T20:00:00-05:00",
  "device_id": "esp32cam-a1b2c3",
  "device_connected": true,
  "camera_status": "streaming",
  "face_detected": true,
  "recognized": true,
  "identity": "fredy",
  "confidence": 42.7,
  "decision": "AUTHORIZED",
  "commanded_action": "led=on",
  "physical_ack": true,
  "led_state": "on",
  "servo_position": null,
  "communication_latency_ms": 38,
  "last_telemetry": "2026-11-07T20:00:00-05:00"
}
```

Campos adicionales internos (no exigidos, útiles para trazabilidad):

- `threshold` (umbral aplicado), `distance` (distancia LBPH), `reason`, `mode` (`real`/`simulation`), `frame_age_ms`.

**Regla de oro:** `commanded_action` es lo que el PC pidió; `physical_ack` es lo que el dispositivo confirmó. La UI nunca pinta una acción como ejecutada si `physical_ack=false`.

## 7. Decisiones de diseño relevantes

| Tema | Decisión | Motivo |
|---|---|---|
| Concurrencia del firmware | `esp_http_server` con un handler de streaming y handlers independientes para control/estado | Permite atender control mientras se transmite vídeo |
| Transporte | HTTP/JSON sobre LAN | Simple, depurable con `curl`, sin broker adicional |
| Reconocimiento | Haar + LBPH | Bajo costo, sin GPU, alineado con visión clásica |
| Fuente de vídeo | ESP32-CAM (`/mjpeg`) | Es el objeto del proyecto; la webcam queda como simulación |
| Compatibilidad docente | `/mjpeg` y `/control` se mantienen | El código de referencia del docente sigue funcionando |
| Servo | Fuera de v1 | Decisión del propietario (2026-11-07) |
| Umbral | Configurable, con registro del valor aplicado | Permite analizar falsos positivos/negativos |
| UI | FastAPI + HTML/JS estático, sin build | Menos dependencias, reproducible |
| Estado | En memoria + log JSONL | Suficiente para demo; auditable |
| Simulación | `WebcamSource` y `FileSource` con marca `mode=simulation` | Permite avanzar sin hardware y probar el pipeline |

## 8. Despliegue local

| Elemento | Valor |
|---|---|
| PC | Windows 11, Python 3.14 (venv), PowerShell 7 |
| Red | LAN 192.168.1.0/24 (Ethernet del PC: 192.168.1.36) |
| ESP32-CAM | IP asignada por DHCP (reserva sugerida en el router) |
| Web | `http://127.0.0.1:8000` |
| Puertos | 80/tcp ESP32; 8000/tcp PC |
| Firewall | Regla de entrada solo para la subred local si se accede desde otro equipo |

## 9. Riesgos arquitectónicos

1. **Streaming y control comparten Wi-Fi**: la saturación puede elevar la latencia del ACK. Mitigación: resolución 640×480, calidad JPEG ~12, priorizar `/api/control`, medir latencia.
2. **Pérdida de frames**: el búfer de tamaño 1 descarta frames viejos; es intencional para mantener latencia baja.
3. **LBPH sensible a iluminación/pose**: se documenta como limitación y se controla en la demo.
4. **Modelo de placa desconocido**: la configuración de pines y de cámara no se fija hasta identificarla (ver `HARDWARE_INVENTORY.md`).

## 10. Diagnóstico mínimo de cámara (prioridad Fase 1)

Para aislar el fallo `0x20002` se define un camino mínimo **sin Wi-Fi**:

```
ESP32-CAM ──Serial 115200──▶ PC
  init cámara → PID/VER → VGA 640×480 → 1 frame JPEG
  protocolo: JPEG_BEGIN <bytes>\n + bytes + \nJPEG_END\n
```

- Firmware base: `firmware/esp32cam_vga_min/esp32cam_vga_min.ino` (plantilla con `PIN_MAP_CONFIRMED=0`; el build de prueba se generó en `build/`).
- Capturador: `scripts/capture_serial_jpeg.py` (guarda y valida el JPEG con OpenCV; `--reset`).
- No usa Wi-Fi, SD, servo, LEDs ni reconocimiento facial.
- No desactiva brownout.
- **Validado en VGA:** `ESP_OK`, PID `0x3660`, frame 640×480; build de prueba cargado **solo en app0**.

Este camino es independiente del respaldo de flash, que ya está **completo** (64/64). El firmware de prueba se cargó solo en `0x10000`; la app original está respaldada.
