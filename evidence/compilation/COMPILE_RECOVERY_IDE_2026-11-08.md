# Compilación de recuperación SCCB — 2026-11-08

| Campo | Valor |
|---|---|
| Sketch | `firmware/esp32cam_capture_recovery/esp32cam_capture_recovery.ino` |
| Entorno | Arduino IDE 1.8.19 (Store 1.8.57.0) |
| Compilación | ✅ 373 269 bytes (11 %), globales 34 100 (10 %) |
| Binario IDE | `esp32cam_capture_recovery.ino.bin` (374 016 bytes) |
| SHA-256 | `967D2B09337BE1B9F2C60F408016BFF899AB01A351D5D66388E56E849210B3DE` |
| Offset previsto | `0x10000` (solo app) |
| Estado | ✅ **Cargado y verificado** (2026-11-08 20:00) |
| Resultado | ⚠️ **Intermitente**: 1.er boot `ESP_OK` + JPEG; 2.º boot falló |

## 1. Cambio de software

Antes de `esp_camera_init`:

1. **Pulso de PWDN**: HIGH 20 ms, LOW 200 ms, para dejar el sensor en estado conocido.
2. **Recuperación I2C/SCCB**: SDA/SCL en `INPUT_PULLUP`; 9 pulsos de SCL en open-drain; STOP; vuelta a pull-up.
3. Delay de 100 ms y luego la **misma** configuración de cámara validada: VGA, JPEG, PSRAM, XCLK 20 MHz, `fb_count=1`, `grab_mode=WHEN_EMPTY`, pines AI-Thinker.

No cambia:

- pines,
- XCLK,
- resolución,
- formato,
- alimentación,
- cableado,
- bootloader/particiones.

El protocolo `P`/`C`/`S` se conserva.

## 2. Diferencia respecto al firmware instalado

| Dato | `capture_ctrl` instalado | `capture_recovery` |
|---|---|---|
| SHA-256 | `B707…9433` | `967D…B3DE` |
| PWDN pulse | No | Sí |
| SCCB recovery | No | Sí |
| P/C/S | Sí | Sí |
| Config cámara | VGA/JPEG/PSRAM | Idéntica |

## 3. Escritura ejecutada (2026-11-08 20:00)

```powershell
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 --baud 115200 `
  write-flash --flash-mode dio --flash-size 4MB --flash-freq 40m 0x10000 `
  evidence\compilation\esp32cam_capture_recovery_2026-11-08.bin
```

- ✅ Escritura correcta: 374 016 bytes, 215 137 comprimidos.
- ✅ `Hash of data verified.`
- Rango borrado/escrito: `0x10000–0x6bfff` (solo región de app).
- Sin `erase_flash`, sin bootloader ni tabla de particiones.
- Recuperación: `original_app0_2026-11-07.bin` o el binario `capture_ctrl` (B707) si se necesita volver.

## 4. Resultado de la prueba

1. **1.er boot:** `SCCB: power-cycle`, `9 SCL + STOP`, `esp_camera_init -> ESP_OK`, PID `0x3660`, `READY`.
2. **JPEG:** 16 928 bytes, SOI/EOI válidos, OpenCV 640×480.
3. **2.º boot controlado:** `CAMARA NO INICIALIZADA`; **no estable**.
4. La app de captura abrió, recibió 4 previews y falló con `frame no tiene cabecera/fin JPEG válidos`; no se capturaron fotos.
5. No se hicieron más reinicios.

Detalle: `OV3660_RECOVERY_INTERMITTENT_2026-11-08.md`.

## 5. Evidencia

- `evidence/compilation/arduino_ide_recovery_compile_2026-11-08.png`.
- Binario exportado en `evidence/compilation/esp32cam_capture_recovery_2026-11-08.bin`.
