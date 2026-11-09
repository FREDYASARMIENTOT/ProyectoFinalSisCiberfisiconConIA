# RESOURCE DIAGNOSTIC REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Firmware | `esp32cam_capture_recovery` (sin reflash) |
| SHA-256 | `967D2B09337BE1B9F2C60F408016BFF899AB01A351D5D66388E56E849210B3DE` |
| Puerto | COM11, 115200 8N1 |
| Prueba A | Headless: **0/10** válidos; fallo en frame 1 |
| Prueba B | GUI + YuNet: **0/10** válidos; fallo en frame 1 |
| Memoria Python | Sin crecimiento progresivo; fallo en el primer frame |
| Red | **No usada** en la ruta de captura |
| Heap ESP32 | **No medido** (firmware actual no lo expone) |
| Decisión | **`NO COMPRAR / MEDIR`** |

---

## 1. Hechos confirmados

### 1.1 No es un problema específico de la GUI

- Headless falló en el **primer** frame: declaró 34 998 B, recibió 34 998 B, SOI `ffd8`, EOI `888f`.
- GUI falló también en el **primer** frame: declaró 16 904 B, recibió 16 668 B y agotó 20 s (`Timeout leyendo JPEG`).
- En ambos casos la cámara inicializó (`ESP_OK`, PID `0x3660`) y `READY` apareció.
- La UI no llegó a procesar 10 frames; por tanto no se puede culpar a una lista/cola de imágenes.

### 1.2 Memoria del host

| Métrica | Headless | GUI |
|---|---|---|
| RSS inicial | 44 707 840 B | 53 628 928 B |
| RSS final | 44 826 624 B | 53 669 888 B |
| Cambio RSS | **+118 784 B** | **+40 960 B** |
| Private Bytes | 569 937 920 B → igual | 572 092 416 B → igual |
| Handles | 303 → 303 | 385 → 385 |
| Threads Python | 1 | 1 |
| `tracemalloc` pico | 93 140 B | 50 769 B |
| Disponible Windows | 4.65 GB → 4.46 GB | 4.21 GB → 4.17 GB |
| Carga de memoria | 86 % | 87 % |

No hay crecimiento sostenido de RSS/Private Bytes/handles. El fallo ocurrió **antes** de que existiera una segunda iteración; una fuga por acumulación no explica el primer frame.

### 1.3 UART

- 115200 8N1: capacidad teórica ≈ 11 520 B/s.
- Headless: 34 998 B en 2.95 s; longitud exacta, pero **EOI inválido** y 32 B remanentes.
- GUI: 16 904 B declarados, 16 668 B recibidos en 20.57 s; **236 B faltantes**, `in_waiting=0`, 22 lecturas.
- No hubo acumulación de `in_waiting`; no es una simple saturación por lectura lenta.
- El GUI no añade lectores: mutex y una sola conexión.

### 1.4 Framebuffer en el firmware

Auditoría de `sendFrame()`:

- 4 warmup: `fb_get` + `fb_return` en cada uno.
- Frame final: `fb_get`; `Serial.write(fb->buf, fb->len)`; `Serial.println`; `fb_return(fb)`.
- No hay `fb` global, no hay copia intermedia, no hay doble `return` visible.
- `fb_count=1`, `grab_mode=CAMERA_GRAB_WHEN_EMPTY`, PSRAM si existe.
- No se conserva el framebuffer después de devolverlo.

**No se observa una fuga de framebuffer en el código**, pero **no se puede medir** el heap/PSRAM real sin telemetría.

### 1.5 Red

No hay `requests`, `urllib`, HTTP, sockets, Wi-Fi ni subida de imágenes en la ruta auditada. La adquisición es **UART local + OpenCV local**. No se identificó conexión de red del proceso.

## 2. Hipótesis descartadas o debilitadas

| Hipótesis | Estado | Evidencia |
|---|---|---|
| Fuga de RAM Python | ❌ Descartada como causa del frame 1 | RSS +0.04–0.12 MB; private sin cambio; tracemalloc <100 KB |
| Fuga nativa OpenCV/YuNet | ❌ No demostrada | GUI falla en frame 1; handles/threads estables |
| Acumulación de frames/cola | ❌ No aplica al frame 1 | No hubo segunda iteración; no listas de imágenes |
| Saturación de handles/threads | ❌ No | 303/303 y 385/385; 1 thread Python |
| Red | ❌ No usada | Sin imports/conexiones de red |
| Saturación UART por host lento | ⚠️ Debilitada | GUI se quedó esperando 236 B; headless exacto pero EOI malo; no `in_waiting` creciente |
| Memoria PSRAM/ESP32 | ⏳ **No medida** | El firmware no expone heap/PSRAM |
| Framebuffer no liberado | ⏳ No observado en código | Pares `fb_get`/`fb_return`; falta telemetría |
| Alimentación | ⏳ **No medida** | Sin multímetro; sin brownout registrado |
| Parser | ⚠️ Posible contribuyente | Fallo en frame 1; longitudes/EOI anómalos; hace falta capturar el frame crudo del firmware |

## 3. Causa más probable

**Inestabilidad en el lado ESP32 de la adquisición/transmisión del frame**, no memoria del portátil ni la GUI.

Dos síntomas distintos en el primer frame:

1. **Headless:** longitud declarada exacta, pero EOI incorrecto (`888f`) y 32 B remanentes.
2. **GUI:** frame truncado (16 668/16 904) con timeout y sin `JPEG_END`.

Ambos apuntan a que el JPEG se corrompe o se corta **antes de que Python/OpenCV lo procesen**. Las candidatas restantes son:

- framebuffer/PSRAM del ESP32,
- corrupción del `fb->len`/buffer,
- pérdida UART/FTDI,
- alimentación/contacto.

No hay evidencia suficiente para elegir una sola.

**Confianza: media-baja.** Se descartó con fuerza la memoria del host/GUI, pero no se midió el heap/PSRAM ni se observó el framebuffer antes de transmitir.

## 4. Prueba que falta (sin cargar)

`firmware/esp32cam_mem_diag/esp32cam_mem_diag.ino` (propuesta, **no flasheada**):

- Misma cámara, pines, VGA y `fb_count=1`.
- Imprime `heap_caps_get_free_size/largest/min` para RAM y PSRAM.
- Imprime `uxTaskGetStackHighWaterMark`.
- Captura 10 frames, imprime `fb->len`, dimensiones, primeros/últimos bytes y `fb_return`.
- **No transmite JPEG**, para separar framebuffer de UART.

Interpretación prevista:

- Si `fb->len`/EOI ya es inválido antes de UART → ESP32/cámara/PSRAM.
- Si el framebuffer es válido y el host trunca → UART/FTDI/alimentación.
- Si el heap/PSRAM cae sin recuperarse → fuga/fragmentación.

Requiere autorización app-only; **no se cargó**.

## 5. Cambio recomendado

1. **No comprar** fuente, FFC, OV3660 ni placa todavía.
2. Solicitar autorización para cargar **solo** `esp32cam_mem_diag` en `0x10000` (futuro, no ahora).
3. Ejecutar una sesión de 10 frames y comparar `fb->len`/EOI con lo recibido.
4. Si el framebuffer es inválido, medir 5 V/3V3 y revisar FFC.
5. Si el framebuffer es válido pero el host trunca, investigar UART/FTDI/fuente.

## 6. Decisión de compra

# `NO COMPRAR / MEDIR`

No hay evidencia suficiente para sustituir fuente, cinta, módulo o placa. La compra de una fuente 5 V recomendada anteriormente queda **suspendida** hasta medir el framebuffer y el heap/PSRAM.

## 7. Riesgos restantes

- No se midió heap/PSRAM; una fuga o fragmentación del ESP32 sigue posible.
- No se midió 5 V/3V3; una caída eléctrica sigue posible.
- El protocolo no tiene CRC; la integridad se valida solo por SOI/EOI y longitud.
- Los frames corruptos no se guardan (privacidad), así que no hay inspección byte a byte del JPEG.
- La muestra es de un frame por modo; no demuestra estabilidad ni descarta fallos intermitentes.

## 8. Evidencia

- `evidence/firmware/RESOURCE_DIAGNOSTIC_METRICS.json`
- `evidence/firmware/RESOURCE_DIAGNOSTIC_HEADLESS.json`
- `evidence/firmware/RESOURCE_DIAGNOSTIC_GUI.json`
- `evidence/facial_dataset/GUI_VS_HEADLESS_COMPARISON.md`
- `scripts/diagnostic_camera_resources.py`
- `firmware/esp32cam_mem_diag/esp32cam_mem_diag.ino` (no cargado)
