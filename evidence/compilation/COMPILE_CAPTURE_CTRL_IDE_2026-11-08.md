# Compilación en Arduino IDE — esp32cam_capture_ctrl

| Campo | Valor |
|---|---|
| Fecha | 2026-11-08 10:18 (America/Bogota) |
| IDE | Arduino IDE 1.8.19 (Microsoft Store 1.8.57.0) |
| Sketch | `firmware/esp32cam_capture_ctrl/esp32cam_capture_ctrl.ino` |
| Resultado | ✅ **Compilado** |
| Programa | 373 269 bytes (11 %) |
| Globales | 34 100 bytes (10 %) |
| Upload | ❌ **No ejecutado** |
| Puerto | COM11 (visible en la IDE) |

## 1. Configuración verificada en Herramientas

| Opción | Valor |
|---|---|
| Placa | ESP32 Dev Module |
| Upload Speed | 115200 |
| CPU Frequency | 240 MHz (WiFi/BT) |
| Flash Frequency | 40 MHz |
| Flash Mode | DIO |
| Flash Size | 4 MB (32 Mb) |
| Partition Scheme | Huge APP (3 MB No OTA/1 MB SPIFFS) |
| PSRAM | **Enabled** |
| Erase All Flash Before Sketch Upload | **Disabled** |
| Puerto | **COM11** |

## 2. Binario exportado desde la IDE

| Dato | Valor |
|---|---|
| Archivo | `firmware/esp32cam_capture_ctrl/build/esp32.esp32.esp32/esp32cam_capture_ctrl.ino.bin` |
| Tamaño | **373 424 bytes** |
| SHA-256 | `B70703E7835A6242B5C6C7E701E2C74690F14C222A23BED43B45DC3514489433` |
| Offset previsto | `0x10000` (solo app) |
| Bootloader/particiones | No se tocarían con escritura app-only |

## 3. Limitación detectada antes de Subir

El **Upload normal de Arduino IDE** para ESP32 no escribe solo la app: su receta incluye bootloader (0x1000), tabla de particiones (0x8000), `boot_app0` (0xe000) y app (0x10000). Eso modificaría regiones que la misión pide preservar.

Por eso **no se pulsó Subir**. Para cumplir “solo app en 0x10000” hay dos caminos:

1. **Recomendado:** usar el binario exportado por la IDE y escribir **solo** `0x10000` con una operación auxiliar `esptool` (sin erase, sin bootloader, sin particiones).
2. **No recomendado:** Upload estándar de la IDE (modifica bootloader/particiones; requeriría una autorización nueva y el respaldo completo como recuperación).

## 4. Evidencias visuales

- `evidence/compilation/arduino_ide_tools_capture_ctrl_2026-11-08.png` — Herramientas con PSRAM/COM11/Erase.
- `evidence/compilation/arduino_ide_compile_capture_ctrl_2026-11-08.png` — “Compilado”, 373 269 bytes.

> La captura con vista previa del rostro se movió a `Fotografias/capturas_sesion/` (ignorada por Git) para no versionar datos biométricos.

## 5. Estado

- P2-01 (compilado desde IDE): ✅ PASS.
- P2-02 (cargado/verificado): ✅ PASS (app-only en `0x10000`; `READY`, PID `0x3660`, frame 18 979 bytes).
- P2-03 (previsualización): ⚠️ PARTIAL; la UI abrió, pero un arranque posterior falló por `I2C hardware timeout`/SCCB (contacto/alimentación).
- No se abrió el Monitor Serie de la IDE; la verificación serial se hizo con el capturador local.
- No se borró flash ni se tocaron bootloader/particiones.
