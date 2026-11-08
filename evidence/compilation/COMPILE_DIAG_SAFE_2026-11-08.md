# Compilación — sketch seguro de cámara (2026-11-08)

| Campo | Valor |
|---|---|
| Sketch | `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino` |
| FQBN | `esp32:esp32:esp32:PSRAM=enabled,PartitionScheme=huge_app` |
| Core | 3.3.12 |
| Arduino CLI | 1.5.1 |
| Resultado | **COMPILADO** (no flasheado) |
| Programa | 373 121 bytes (11 % de 3 145 728) |
| Variables globales | 34 092 bytes (10 % de 327 680) |
| Binario | `evidence/compilation/esp32cam_diag_safe_2026-11-08.bin` |
| Tamaño del binario | 373 264 bytes |
| SHA-256 | `87749351FDCF7412ADB7781917BF8C413B2473504B77A3B8DCE57C8DE1EE0B7F` |
| Log | `evidence/compilation/compile_diag_safe_2026-11-08.log` |

## Diferencias con `esp32cam_diag`

- No conecta Wi-Fi.
- No usa SD, LEDs ni servos.
- No desactiva brownout.
- Prueba VGA → SVGA → UXGA en una sola sesión, deteniéndose en el primer fallo.
- Imprime PID/VER/MIDH/MIDL si la inicialización funciona.
- Permite limitar la etapa con `TEST_STAGE_MAX`.

## Advertencia

El mapa de pines es **AI-Thinker candidato**, no confirmado. El binario **no se ha cargado**. Cualquier carga requiere:
1. respaldo 64/64 verificado,
2. modelo de placa confirmado o hipótesis documentada,
3. autorización expresa.
