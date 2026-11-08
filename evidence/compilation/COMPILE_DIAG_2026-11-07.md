# Evidencia de compilación — sketch de diagnóstico ESP32-CAM

| Campo | Valor |
|---|---|
| Fecha | 2026-11-07 |
| Sketch | `firmware/esp32cam_diag/esp32cam_diag.ino` |
| FQBN | `esp32:esp32:esp32cam` |
| Core ESP32 | 3.3.12 |
| Arduino CLI | 1.5.1 (portátil en `tools/arduino-cli/`) |
| Resultado | **COMPILADO** (no flasheado) |
| Uso de programa | 372 525 bytes (11 % de 3 145 728) |
| Variables globales | 34 092 bytes (10 % de 327 680) |
| Binario | `esp32cam_diag_2026-11-07.bin` (372 672 bytes) |
| SHA-256 | Se registra en el manifiesto de evidencias |

## Qué hace el sketch

1. Imprime modelo de chip, revisión, tamaño de flash y PSRAM.
2. Inicializa la cámara con el mapa de pines **candidato** AI-Thinker.
3. Imprime `esp_camera_init` y el **PID/VER/MIDH/MIDL** del sensor.
4. Solicita **QVGA (320×240)** para reducir el riesgo de fallo por resolución.
5. Captura un frame y reporta tamaño.
6. No conecta Wi-Fi, no escribe en flash ni en SD.

## Advertencia

Este binario **no se ha cargado** en la placa. Requiere:
- respaldo completo y verificado de la flash (actualmente 13/64 bloques),
- autorización expresa del usuario,
- confirmación del modelo de placa (el mapa de pines es una hipótesis).

## Nota de toolchain

El primer intento de compilación falló con un error transitorio de .NET
(`The type initializer for 'System.Collections.Generic.EqualityComparer`1' threw an exception`).
El segundo intento, con `--verbose`, compiló sin errores. Se documenta para trazabilidad;
no se atribuye al código del sketch.
