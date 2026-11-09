# Fase 3 — Wi-Fi, transmisión y trazabilidad

| Campo | Valor |
|---|---|
| Estado | 🟡 **Diseño y auditoría; firmware Wi-Fi pendiente de cámara/credenciales** |
| SSID | `Sarmiroa` (2,4 GHz; confirmar capitalización) |
| Modo | `WIFI_STA` |
| Puerto serial | COM11 (hoy no enumerado) |
| Seguridad | Contraseña solo en `wifi_secrets.h` (ignorado por Git) |

---

## 1. Arquitectura propuesta

```
ESP32-CAM OV3660 (VGA JPEG)
        │  Wi-Fi STA 2,4 GHz
        ▼
HTTP local (ESP32 WebServer)
  /health  /status  /capture  /stream  /metrics
        │  LAN 192.168.1.0/24
        ▼
Portátil Windows
  - cliente Python (requests)
  - YuNet + LBPH
  - telemetría JSONL
  - captura PCAP (Wireshark/pktmon)
```

No hay AP propio, port forwarding ni exposición a Internet.

## 2. Endpoints

| Endpoint | Respuesta |
|---|---|
| `/health` | `200` texto/JSON mínimo |
| `/status` | JSON de Wi-Fi, cámara, memoria y contadores |
| `/capture` | JPEG + cabeceras `X-Frame-*` |
| `/stream` | MJPEG multipart con `X-Frame-*` por parte |
| `/metrics` | JSON de frames, fallos, CRC, RSSI y reconexiones |

### Cabeceras de `/capture`

`X-Frame-Seq`, `X-Frame-Length`, `X-Frame-CRC32`, `X-Frame-Width`,
`X-Frame-Height`, `X-Capture-Millis`, `X-WiFi-RSSI`.

## 3. Telemetría de aplicación

`evidence/network/<session_id>/capture_trace.jsonl` con un registro por frame:

- timestamp de captura/recepción,
- secuencia y sesión,
- IP/endpoint/estado HTTP,
- longitud declarada/recibida,
- CRC32 declarado/calculado,
- SOI/EOI JPEG,
- resultado `cv2.imdecode` y resolución,
- tiempos de transmisión/latencia/intervalo,
- RSSI, reconexiones, `FB-OVF`, errores,
- PASS/FAIL.

## 4. Captura de red

- **Preferida:** Wireshark GUI, filtro `ip.addr == <IP_ESP32> && tcp.port == 80`.
- **Alternativa:** `pktmon` (requiere administrador) con filtro por IP/puerto.
- Guardar PCAPNG **fuera de Git**; puede contener imágenes personales.
- No confundir telemetría HTTP con PCAP.

## 5. Pruebas

| Prueba | Criterio |
|---|---|
| D1 asociación | `WL_CONNECTED`, IP, gateway, máscara, DNS, RSSI, canal |
| D2 HTTP | `/health`, `/status`, `/metrics` responden |
| D3 estabilidad | 5 min: RSSI, reconexiones, latencia, disponibilidad |
| E1 | 5 `/capture` con CRC32 y OpenCV |
| E2 | 60 frames a 1–2 fps; ≥98 % íntegros; sin duplicados |
| E3 | `/stream` 3 min; comparar con PCAP |
| E4 | separar sensor, `FB-OVF`, TCP/HTTP, decodificación y detección |

## 6. `FB-OVF`

No se asumirá que `FB-OVF` es pérdida Wi-Fi. Se medirá:

- frames capturados vs. fallos de `esp_camera_fb_get`,
- `fb_count`/`grab_mode`,
- tiempo de envío,
- `FB-OVF` en serial,
- CRC/longitud en el cliente.

## 7. Credenciales

1. Ejecutar `scripts/set_wifi_secrets.ps1` en una terminal local.
2. Introducir SSID y contraseña con entrada oculta.
3. El script crea `firmware/esp32cam_wifi/wifi_secrets.h`, ignorado por Git.
4. No imprimir ni documentar la contraseña.

## 8. Estado

- No se ha escrito ni cargado firmware Wi-Fi.
- COM11 no está presente.
- No hay modelo LBPH ni dataset de 65 fotos.
- La captura guiada por poses ya está lista para cuando la cámara esté estable.
