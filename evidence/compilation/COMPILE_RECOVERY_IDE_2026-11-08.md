# Compilación de recuperación SCCB — 2026-11-08

| Campo | Valor |
|---|---|
| Sketch | `firmware/esp32cam_capture_recovery/esp32cam_capture_recovery.ino` |
| Entorno | Arduino IDE 1.8.19 (Store 1.8.57.0) |
| Compilación | ✅ 373 269 bytes (11 %), globales 34 100 (10 %) |
| Binario IDE | `esp32cam_capture_recovery.ino.bin` (374 016 bytes) |
| SHA-256 | `967D2B09337BE1B9F2C60F408016BFF899AB01A351D5D66388E56E849210B3DE` |
| Offset previsto | `0x10000` (solo app) |
| Estado | ❌ **No flasheado**; requiere autorización |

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

## 3. Escritura propuesta (NO ejecutada)

```powershell
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x10000 `
  evidence\compilation\esp32cam_capture_recovery_2026-11-08.bin
```

- Sin `erase_flash`.
- Sin bootloader ni tabla de particiones.
- Recuperación: `original_app0_2026-11-07.bin` o el binario `capture_ctrl` (B707) si se necesita volver.

## 4. Prueba prevista

1. Escribir app-only.
2. Una sola lectura: `esp_camera_init(VGA) -> ESP_OK`, `READY`, PID `0x3660`.
3. Si funciona, una sola `P` y verificar JPEG 640×480 en memoria.
4. Si falla, detenerse y conservar el log; no reiniciar repetidamente.

## 5. Evidencia

- `evidence/compilation/arduino_ide_recovery_compile_2026-11-08.png`.
- Binario exportado en `evidence/compilation/esp32cam_capture_recovery_2026-11-08.bin`.
