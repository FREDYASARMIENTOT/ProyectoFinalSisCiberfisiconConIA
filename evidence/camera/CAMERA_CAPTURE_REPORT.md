# CAMERA CAPTURE REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ✅ **PASS — cámara validada en VGA** |
| Sensor | **OV3660** (PID `0x3660`) |
| Inicialización | `esp_camera_init(VGA) -> 0x0 (ESP_OK)` |
| Frame | **640×480 JPEG**, 13 093 bytes (primer frame) |
| Fotografía del usuario | ✅ Capturada |
| Firmware | `esp32cam_vga_min_test` (build de prueba, app-only) |
| Escritura | Solo `app0` en `0x10000`; sin erase ni cambio de bootloader/particiones |

---

## 1. Resultado

La cámara **funciona en VGA**. El firmware mínimo inicializó el OV3660, leyó su PID y capturó un frame JPEG real de 640×480. Después se capturó una segunda imagen con el usuario frente a la cámara.

| Evidencia | Archivo | Tamaño | SHA-256 |
|---|---|---|---|
| Frame VGA de prueba | `camera_vga_test_2026-11-08_074719.jpg` | 13 060 bytes | `CC704A1A414A104DBFE2F831010C91F18F4EF2201697E14436458AD636BB92EF` |
| Fotografía del usuario | `face_capture_2026-11-08_074743.jpg` | 13 463 bytes | `2D657D66E5CAB9FBB14C7BCFAED66293F6C441F5A7BB8AC317FA4105E092D3E1` |
| Log de arranque | `camera_vga_boot_2026-11-08.log` | 25 237 bytes | — |

Ambas imágenes fueron decodificadas con OpenCV: **640×480**, JPEG válido, no vacías.

## 2. Salida del firmware

```
=== ESP32-CAM VGA MIN (sin Wi-Fi) ===
Chip: ESP32-D0WD-V3 rev 301
Flash: 4194304 bytes | PSRAM: 1 (4194304 bytes)
E (1892) sccb-ng: W [503d]=01 fail.
esp_camera_init(VGA) -> 0x0 (ESP_OK)
Sensor: PID=0x3660 VER=0x00 MIDH=0x00 MIDL=0x00 (OV3660)
FRAME VGA: 13093 bytes, 640x480, formato 4
JPEG_BEGIN 13093
RESULTADO: FRAME VGA ENVIADO.
```

- `formato 4` = JPEG.
- Hay un fallo SCCB aislado (`W [503d]=01 fail`) que **no impidió** la inicialización ni el frame.
- El firmware original fallaba en **UXGA 1600×1200** (`0x20002`); en **VGA** el mismo hardware funciona. El problema no era un sensor muerto.

## 3. Firmware y flash

| Dato | Valor |
|---|---|
| Fuente base | `firmware/esp32cam_vga_min/esp32cam_vga_min.ino` |
| Build de prueba | `build/esp32cam_vga_min_test/` (no versionado) |
| Binario | `esp32cam_vga_min_test.ino.bin` |
| Tamaño | 372 768 bytes |
| SHA-256 | `C393CF10697D119ED126859BAD45400CEC50F4A78F14A6DAA69EEF6F8D0C0EB5` |
| FQBN | `esp32:esp32:esp32:PSRAM=enabled,PartitionScheme=huge_app` |
| Offset | `0x10000` (solo app) |
| Borrado | No |
| Bootloader/particiones | Sin cambios |

La app original está en `original_app0_2026-11-07.bin` (3 MB) y el respaldo completo en `original_flash_2026-11-07.bin`.

## 4. Criterios de cámara

| ID | Criterio | Estado |
|---|---|---|
| P1-C01 | Identificación/pinout | ✅ **PASS** (mapa AI-Thinker validado empíricamente; modelo comercial no confirmado) |
| P1-C02 | OV3660 inicializa | ✅ **PASS** |
| P1-C03 | Frame VGA 640×480 | ✅ **PASS** |
| P1-C04 | JPEG decodificable | ✅ **PASS** |
| P1-C05 | Imagen guardada y mostrada | ✅ **PASS** |
| P1-C06 | Sin borrado/escritura no autorizada | ✅ **PASS** (solo app0, autorizado) |
| P1-C07 | Logs/config documentados | ✅ **PASS** |

## 5. Privacidad

- Solo se capturó al usuario, que se colocó voluntariamente frente a la cámara.
- No se capturaron terceros.
- No se ejecutó reconocimiento facial ni se guardaron plantillas biométricas.
- Las imágenes no se enviaron a servicios externos.

## 6. Limitaciones

- **UXGA 1600×1200 no se volvió a probar**; el criterio era VGA.
- El modelo comercial de la placa sigue sin confirmarse por fotos; el **pinout funcional** sí quedó validado.
- Queda un warning SCCB (`0x503d`) que no afecta VGA; se puede investigar después.
- La imagen es oscura/verdosa por la iluminación; se puede mejorar con luz frontal.

## 7. Próximo paso

Integrar la cámara en el firmware del proyecto (Wi-Fi + HTTP/MJPEG o el pipeline definido) usando el pinout ya validado, y conservar este firmware mínimo como prueba de regresión.
