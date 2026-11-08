# Compilación en Arduino IDE 1.8.19 — 2026-11-07 22:13

| Campo | Valor |
|---|---|
| IDE | Arduino 1.8.19 (paquete Microsoft Store 1.8.57.0) |
| Sketch | `firmware/esp32cam_diag/esp32cam_diag.ino` |
| Placa | ESP32 Dev Module (`esp32:esp32:esp32`) |
| Flash | 4 MB (32Mb) |
| Flash Mode | DIO |
| Flash Frequency | 40 MHz |
| PSRAM | Enabled |
| Partition Scheme | Huge APP (3MB No OTA/1MB SPIFFS) |
| CPU | 240 MHz |
| Upload Speed | 115200 |
| Puerto | COM11 (seleccionado, **no abierto**) |
| Resultado | **Compilado** (sin subir) |

## Mensajes de compilación

```
Compilado
El Sketch usa 372749 bytes (11%) del espacio de almacenamiento de programa.
El máximo es 3145728 bytes.
Las variables Globales usan 34092 bytes (10%) de la memoria dinámica,
dejando 293588 bytes para las variables locales. El máximo es 327680 bytes.
```

## Artefactos

| Archivo | Bytes |
|---|---|
| `esp32cam_diag.ino.bin` | 372 896 |
| `esp32cam_diag.ino.bootloader.bin` | 23 520 |
| `esp32cam_diag.ino.partitions.bin` | 3 072 |
| `build.options.json` | 6 580 |

SHA-256 del binario:

```
8BF06B85996488607CDDB3F00AD3F899A8EA4B1BE5FD0E897F6595CCF9796126
```

## Ruta temporal del build

`%LOCALAPPDATA%\Temp\arduino_build_134500`

Allí quedan también `esp32cam_diag.ino.elf` y `.map` (grandes, no copiados al repositorio).

## Evidencia visual

- `../arduino_ide_compile_success_2026-11-07.png` — “Compilado” y barra de configuración.
- `../arduino_ide_config_ok_2026-11-07.png` — configuración antes de compilar.
- `../arduino_ide_tools_menu_2026-11-07.png` — menú Herramientas.
- `../arduino_ide_port_com11b_2026-11-07.png` — puerto COM11.

## Advertencia

Este directorio contiene **solo archivos de compilación**. **No se ha flasheado ni subido nada a la placa.** El binario no debe cargarse sin autorización expresa y respaldo de 4 MB verificado.
