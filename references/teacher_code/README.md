# Código de referencia del docente — análisis

**Origen:** material del curso *2026-2E_32310021_Grp 1 — Inteligencia Artificial para Sistemas Ciberfísicos*, publicado en e-Aulas UR y transcrijo por el estudiante en el chat del proyecto (2026-11-07). La página del curso requiere autenticación; el contenido de esta carpeta proviene del texto pegado por el estudiante.

> Estos archivos son **referencia**, no código de producción. No se modifican. La implementación del proyecto vive en `firmware/` y `python/`.

## Archivos

| Archivo | Qué es |
|---|---|
| `esp32_no_camera_udp.ino` | ESP32 DevKit sin cámara: recibe paquetes UDP binarios, controla 2 LEDs y un servo; watchdog de 300 ms |
| `esp32_cam_mjpeg.ino` | ESP32-CAM: streaming MJPEG en `/mjpeg`, control HTTP en `/control`, LEDs y servo |
| `train_lbph.py` | Captura 50 rostros con la webcam del PC y entrena LBPH (`modelo_creador.xml`, etiqueta 0) |
| `recognize_udp.py` | Reconoce con LBPH, dibuja caja/error_x y envía `<Ihb` por UDP a la ESP32 |

## Arquitectura implícita del docente

```
Opción A (sin cámara):  Webcam del PC → Python (Haar + LBPH) → UDP <Ihb> → ESP32 DevKit → LEDs + servo
Opción B (con cámara):  ESP32-CAM → HTTP /mjpeg → navegador/PC
                        PC → HTTP /control?status=&angle= → ESP32-CAM → LEDs + servo
```

**Observación clave:** en el código del docente, el reconocimiento facial usa la **webcam del PC** (`cv2.VideoCapture(0)`), no el stream de la ESP32-CAM. La cámara de la ESP32 se usa para visualizar/streaming. El proyecto debe decidir si mantiene ese esquema o usa la ESP32-CAM como fuente del reconocimiento (el título del proyecto pide la ESP32-CAM como sensor).

## Protocolo del docente

### UDP (ESP32 sin cámara)

```c
struct __attribute__((__packed__)) VisionPacket {
    uint32_t sequence_id;  // 4 bytes
    int16_t  error_x;      // 2 bytes (píxeles respecto al centro)
    uint8_t  status;       // 1 byte (1 = autorizado, 0 = no)
};                          // 7 bytes en total
```

Python: `struct.pack('<Ihb', sequence_id, error_x, status)` — little-endian, sin padding.
Watchdog: si no llega un paquete en **300 ms**, LEDs a estado seguro y servo al centro.

### HTTP (ESP32 con cámara)

- `GET /mjpeg` → `multipart/x-mixed-replace`.
- `GET /control?status=1&angle=110` → aplica LEDs/servo y responde `200 OK` texto plano.
- Sin ACK estructurado, sin telemetría y sin autenticación.

## Decisiones del proyecto frente al material

| Tema | Material del docente | Decisión del proyecto |
|---|---|---|
| Fuente de vídeo | Webcam del PC | **ESP32-CAM** (prioridad del proyecto); webcam como modo simulación |
| Control | UDP `<Ihb` o HTTP `/control` | HTTP `/control` al mismo ESP32-CAM + extensión `/api/status` con ACK; UDP se conserva para el DevKit |
| Servo | Presente en ambos sketches | **Descartado en v1** por decisión del propietario; solo LEDs |
| LEDs | GPIO 2/4 (sin cámara) o 12/14 (con cámara) | **GPIO por confirmar** según modelo de placa y pines ocupados |
| Brownout | `WRITE_PERI_REG(RTC_CNTL_BROWNOUT_REG, 0)` | **No se desactiva**; se corrige la alimentación |
| Streaming | `WebServer` bloqueante | `esp_http_server` con handlers concurrentes |
| Umbral LBPH | 70.0 (menor = mejor) | Umbral configurable y calibrado con matriz de confusión |
| Credenciales | Literales en el sketch | `config/secrets.h` fuera de Git |

## Problemas detectados en el código de referencia (para no copiarlos)

1. **`pin_sscb_sda` / `pin_sscb_scl`**: nombres antiguos. En esp32-camera 2.x (core ESP32 3.x) los campos son `pin_sccb_sda` / `pin_sccb_scl`; el sketch puede no compilar tal cual.
2. **Brownout desactivado**: oculta problemas de alimentación; el proyecto no lo hará.
3. **Streaming bloqueante**: `handle_mjpeg()` deja el servidor ocupado; `/control` puede no atenderse durante el stream.
4. **GPIO 12**: es strapping (MTDI) y afecta el voltaje de flash al arrancar; usarlo para un LED es riesgoso.
5. **Sin ACK ni telemetría**: el PC no sabe si la orden se aplicó.
6. **IP y credenciales hardcodeadas**: no son reproducibles ni seguras.
7. **`cv2.VideoCapture(0, cv2.CAP_DSHOW)`**: específico de Windows; no funciona en otros sistemas.

## Lo que falta del docente

No hay en el material pegado:
- rúbrica con criterios y ponderaciones,
- lista formal de entregables y formato,
- fechas de entrega,
- enunciado completo del proyecto.

La página `https://e-aulas.urosario.edu.co/course/view.php?id=194503` redirige al login; no fue posible leerla sin credenciales. Ver `references/COURSE_PAGE_2026-2E.md`.
