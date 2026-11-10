# Compilación del diagnóstico de memoria ESP32 — 2026-11-09

| Campo | Valor |
|---|---|
| Sketch | `firmware/esp32cam_mem_diag/esp32cam_mem_diag.ino` |
| Entorno | Arduino IDE 1.8.19 (Store 1.8.57.0) |
| Resultado | ✅ Compilado |
| Binario | `evidence/compilation/esp32cam_mem_diag_2026-11-09.bin` (versionado) |
| Copia local | `firmware/esp32cam_mem_diag/esp32cam_mem_diag.bin` (ignorada por Git) |
| Tamaño | **373 648 bytes** |
| SHA-256 | `712C8F9E21294F706D5D1EF319DA681FB89E583FB94829B35DC00044B9FCF545` |
| Fecha de compilación | 2026-11-09 22:27:51 |
| Offset previsto | **`0x10000`** (solo app) |
| Estado | ❌ **No cargado**; requiere autorización |

## 1. Configuración de compilación (FQBN)

```text
esp32:esp32:esp32:JTAGAdapter=default,PSRAM=enabled,PartitionScheme=huge_app,
CPUFreq=240,FlashMode=dio,FlashFreq=40,FlashSize=4M,UploadSpeed=115200,
LoopCore=1,EventsCore=1,DebugLevel=none,EraseFlash=none,ZigbeeMode=default
```

Coincide con la configuración documentada del firmware instalado.

## 2. Dependencias

Solo las del core instalado (ESP32 core 3.3.12):

| Cabecera | Uso |
|---|---|
| `esp_camera.h` | cámara OV3660, framebuffer |
| `esp_heap_caps.h` | heap y PSRAM |
| `esp_system.h` | chip, flash, PSRAM |
| `freertos/FreeRTOS.h`, `freertos/task.h` | `uxTaskGetStackHighWaterMark` |

APIs verificadas como disponibles en `esp32-libs/3.3.12`:

- `heap_caps_get_free_size`, `heap_caps_get_largest_free_block`, `heap_caps_get_minimum_free_size`
- `uxTaskGetStackHighWaterMark` (`INCLUDE_uxTaskGetStackHighWaterMark=1`)
- `camera_fb_t` expone `buf`, `len`, `width`, `height`, `format`, `timestamp` (no expone capacidad del buffer)

## 3. Qué mide

Por cada ciclo (hasta 10):

| Momento | Métricas |
|---|---|
| `BEFORE_GET` | heap libre, mayor bloque, heap mínimo, PSRAM libre, mayor bloque PSRAM, PSRAM mínima, stack libre |
| `AFTER_GET` | las mismas, con el framebuffer retenido |
| `AFTER_RETURN` | las mismas, tras `esp_camera_fb_return` |

Por frame: `fb->len`, ancho, alto, formato, SOI (`FFD8`), EOI (`FFD9`), dimensiones 640×480, primeros y últimos bytes, y `DELTA_HEAP_VS_BEFORE` / `DELTA_PSRAM_VS_BEFORE`.

## 4. Qué NO hace

- **No transmite bytes JPEG** (no hay `Serial.write(fb->buf, fb->len)`).
- No usa Wi-Fi, SD, LED ni reconocimiento.
- No envía comandos `P` ni `C`.
- No cambia pines, XCLK, resolución, formato, PSRAM, `fb_count` ni `grab_mode`.
- No escribe registros arbitrarios del OV3660.
- No toca bootloader ni tabla de particiones.

## 5. Diferencias con el firmware instalado

| Aspecto | `capture_recovery` (instalado) | `mem_diag` |
|---|---|---|
| SHA-256 | `967D…B3DE` | `712C…F545` |
| Transmite JPEG | Sí | **No** |
| Telemetría heap/PSRAM | No | **Sí** |
| Valida SOI/EOI en el framebuffer | No | **Sí** |
| Recuperación SCCB/PWDN | Sí | No (no la necesita para medir) |
| Config de cámara | VGA/JPEG/PSRAM | **Idéntica** |

## 6. Plan de carga propuesto (NO ejecutado)

```powershell
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 --baud 115200 `
  write-flash --flash-mode dio --flash-size 4MB --flash-freq 40m 0x10000 `
  evidence\compilation\esp32cam_mem_diag_2026-11-09.bin
```

- Solo `0x10000`. Sin `erase_flash`, sin bootloader, sin particiones.
- Recuperación: reescribir `evidence/compilation/esp32cam_capture_recovery_2026-11-08.bin` (SHA `967D…B3DE`) en `0x10000`.

## 7. Artefactos de compilación (no se usarán)

El build genera también `esp32cam_mem_diag.ino.bootloader.bin` (23 520 B) y `esp32cam_mem_diag.ino.partitions.bin` (3 072 B). **No se escribirán**: el bootloader y la tabla de particiones actuales se conservan.