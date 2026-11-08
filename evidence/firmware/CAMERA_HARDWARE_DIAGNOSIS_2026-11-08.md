# CAMERA HARDWARE DIAGNOSIS — 2026-11-08

| Campo | Valor |
|---|---|
| Objetivo | Entender por qué el OV3660 se detecta pero falla al configurar 1600×1200 |
| Prioridad | **Cámara**; respaldo parcial diferido (ADR D-035) |
| Estado | Diagnóstico offline; **sin frame válido** |
| Pinout | **No confirmado** (faltan fotos) |

---

## 1. Evidencia disponible

| Hecho | Evidencia |
|---|---|
| Sensor detectado como OV3660 | `COM11_boot_after_reconnect_2026-11-07.log` (`ov3660.c`) |
| Error actual `0x20002` | `set_framesize(1600x1200) failed` |
| Error anterior `0x20004` | `COM11_boot_full_2026-11-07.log` |
| SCCB falla al escribir | `W [5825]=15 0 fail`, `W [3802]=00 1 fail` |
| PSRAM OK | Boot log |
| Firmware original | ESP-IDF v4.1-dirty (2019) |
| Core de prueba | ESP32 3.3.12 (esp32-camera 2.x) |
| Modelo de placa | No confirmado |
| Frame VGA | No obtenido |

## 2. Qué significan los errores

| Código | Nombre | Interpretación |
|---|---|---|
| `0x20004` | `ESP_ERR_CAMERA_NOT_SUPPORTED` | El PID leído no estaba en la tabla del driver (o SCCB no respondió) |
| `0x20002` | `ESP_ERR_CAMERA_FAILED_TO_SET_FRAME_SIZE` | El sensor se detectó, pero falló la escritura de registros para la resolución |

`0x20002` **no** significa “sensor quemado”. Indica que la configuración de resolución no se pudo aplicar.

## 3. Secuencia observada

1. Arranque inicial: no se reconocía el sensor (`0x20004`).
2. Tras reconectar/reseat: el driver detecta OV3660 y lee su PID.
3. Intenta 1600×1200 (UXGA).
4. Dos escrituras SCCB fallan (`0x5825`, `0x3802`).
5. `set_framesize` falla con `0x20002`.
6. No se llega a capturar un frame.

## 4. Hipótesis y pruebas

| Hipótesis | Evidencia | Prueba necesaria | Riesgo | Estado |
|---|---|---|---|---|
| Cinta/contacto marginal | El error cambió tras reconectar; SCCB falla al escribir | Reseat autorizado + repetir arranque | Bajo | No comprobada |
| Alimentación insuficiente (5 V/3.3 V/2.8 V) | SCCB falla; no hay brownout; PSRAM OK | Medir tensiones; fuente 5 V ≥ 1 A | Medio | No comprobada |
| UXGA no sostenible | Falla exactamente al aplicar 1600×1200 | Probar VGA primero | Bajo | No comprobada |
| Pinout incorrecto | Modelo no confirmado; mapa AI-Thinker candidato | Fotos + confirmación | Medio | **Bloqueante** |
| SCCB/bus | Dos writes fallidos | Diagnóstico con VGA y PID | Medio | No comprobada |
| Driver IDF 4.1 antiguo | Firmware de 2019 | Probar core 3.3.12 con VGA | Bajo | No comprobada |
| Sensor dañado | Sin evidencia directa | Descartar tras cinta/alimentación/VGA | Bajo | **No asumir** |

## 5. Diagnóstico preliminar

**Causa más probable:** el sensor responde a la lectura de identificación, pero el enlace SCCB no completa las escrituras de configuración, o el firmware/driver antiguo intenta una resolución que no puede aplicar. La cinta/contacto y la alimentación son candidatas; el pinout no confirmado impide descartar un mapa incorrecto.

**No hay evidencia suficiente para declarar el sensor dañado.**

**Prueba decisiva:** firmware mínimo, pinout confirmado, VGA 640×480, un solo frame. Si VGA funciona, el sensor y el bus están operativos y el problema está en UXGA/driver. Si VGA falla, revisar cinta/alimentación/SCCB antes de cambiar de resolución.

## 6. Qué falta para ejecutar la prueba

1. **Fotos de la placa** para confirmar modelo/pinout.
2. Firmware mínimo VGA compilado para ese pinout.
3. Autorización de escritura (separada de la lectura).
4. Monitor Serie y captura.

### 6.1 Capturador Serial (prueba offline)

`scripts/capture_serial_jpeg.py` fue probado en modo `--file` con un JPEG **sintético** de 640×480:

```
Guardado: captured.jpg (5428 bytes)
JPEG válido: 640x480 (5428 bytes)
EXIT=0
```

Esto valida el parser del protocolo `JPEG_BEGIN`/`JPEG_END` y la decodificación OpenCV, **no** la cámara. La imagen sintética no se guarda como evidencia de cámara.

## 7. Limitaciones

- El sketch mínimo no puede leer el PID si `esp_camera_init` falla antes.
- El mapa AI-Thinker no se usará como confirmado.
- No se ha medido alimentación ni inspeccionado la cinta.
- No se ha capturado ningún frame.

## 8. Decisión

La validación funcional de la cámara es la prioridad. El respaldo parcial queda preservado y diferido; no bloquea este diagnóstico. No se flashea hasta confirmar el pinout y obtener autorización de escritura.
