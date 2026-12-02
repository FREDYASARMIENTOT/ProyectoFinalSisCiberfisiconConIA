# Discrepancia de rutas HTTP: firmware `esp32cam_dual.ino` vs `network_state.py` (Prioridad 3)

**Fecha:** 2026-11-14.
**Propósito:** resolver la aparente anomalía "la ESP32 responde `/api/status` pero `/api/led` y `/status` dan 404". No es un fallo de firmware: es una confusión de **dominio** (servidor web local vs placa).

---

## 1. Dominios distintos: no mezclar

Hay DOS servidores HTTP en el sistema, con juegos de rutas diferentes:

| Dominio | Qué lo sirve | Rutas |
|---|---|---|
| **Servidor web local** | `src/web/app.py` (FastAPI, múlfiple puerto) | `/api/status`, `/api/led`, `/api/reboot`, `/api/pause`, `/api/resume`, `/video`, ... |
| **Placa ESP32-CAM** | `esp32cam_dual.ino` (HTTPD) | `/`, `/mjpeg`, `/capture`, `/health`, `/api/status`, `/api/control`, `/api/reboot`, `/control` |

> Apuntar a `http://<ip-placa>/api/led` NO puede dar otra cosa que 404, porque **el firmware no lo implementa**: el LED de la placa se gobierna por su **propio** `/api/control?led=…`, no por el `/api/led` del equipo.

---

## 2. Qué rutas expone realmente el firmware dual (verificado en `.ino`)

Registro en `firmware/esp32cam_dual/esp32cam_dual.ino` L486-508:

| Ruta | Método | Handler | Autenticación | Uso |
|---|---|---|---|---|
| `/` | GET | lambda | no | texto informativo |
| `/mjpeg`, `/stream` | GET | `streamHandler` | no | stream MJPEG |
| `/capture` | GET | `captureHandler` | no | foto JPEG |
| `/health` | GET | `healthHandler` | no | sondeo |
| `/api/status` | GET | `statusHandler` | no | JSON: `device_id`, `firmware`, `transport`, `wifi{ssid,ip,rssi}`, `camera{initialized,sensor_pid}`, `led`, `heap_free`, `frames_*`, `battery{}`, `power{}` |
| `/api/control` | GET | `controlApiHandler` | **Bearer** o `X-Device-Token` | control (ej. `?led=1`) |
| `/control` | GET | `controlCompatHandler` | no (compat) | `?status=0|1` (material del docente) |
| `/api/reboot` | GET | `rebootHandler` | **Bearer** | reinicio remoto |

**No existe** ni `/api/led` ni `/esp32_led` ni `/esp32_status` ni `/status` en el firmware.

---

## 3. Cómo habla el servidor con la placa (`network_state.py`)

| Función | URL a la placa | Autenticación | Ruta esperada |
|---|---|---|---|
| `esp32_status(ip)` | `http://{ip}/api/status` | no | existe ✓ |
| `esp32_led(ip, on)` | `http://{ip}/api/control?led=…` | `Authorization: Bearer <DEVICE_TOKEN>` | existe ✓ |
| `esp32_reboot(ip)` | `http://{ip}/api/reboot` | `Authorization: Bearer <DEVICE_TOKEN>` | existe ✓ |
| `probe_wifi(ip)` | `http://{ip}/health` | no | existe ✓ |
| `probe_usb(...)` | no HTTP — busca puerto COM11 y `'S'` | — | — |

Es decir, `network_state.py` invoca correctamente la API **autenticada** de la placa. Un `401` (no 404) en `/api/control` revelaría mismatch de `DEVICE_TOKEN`; un `404` en `/api/led` significa que se llamó a la **placa** con la ruta del **servidor local**.

---

## 4. Diagnóstico de la discrepancia observada

- `192.168.1.94/api/status → 200`: coherente (ruta de placa).
- `192.168.1.94/api/led → 404`: **correcto y esperado**; esa ruta pertenece al servidor local (`app.py`), no a la placa.
- `192.168.1.94/status → 404`: **esperado**; la placa sirve `/api/status`, no `/status` (ese es endpoint del servidor local del equipo, que va precedido de `/api/`).

**Conclusión:** no hay bug en el firmware ni en `network_state.py`. La ambigüedad es conceptual: **`/api/led` y `/api/status` se sirven desde el equipo (FastAPI) para la UI**, mientras la **placa** expone su propio `/api/status` (telemetría) y `/api/control` (control autenticado). La lectura de estado `led` desde la placa se obtiene vía `/api/status` (campo `led` bool), y el encendido/apagado vía `/api/control?led=…`.

---

## 5. Recomendación de clarificación (sin tocar código)
- En la UI, etiquetar siempre la vía: "placa `/api/control`" vs "servidor `/api/led`".
- En documentación/Telemetría, recordar que el estado del LED de la placa llega como campo `led` dentro de `/api/status` (no es un endpoint propio).
- No añadir un `/api/led` espejo al firmware salvo pedido explícito (evitaría la ambigüedad pero duplicaría API sin necesidad).

---

*Documento de corroboración de rutas — no implica modificación de código.*
