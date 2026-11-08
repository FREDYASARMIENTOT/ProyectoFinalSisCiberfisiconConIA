# CAMERA HARDWARE DIAGNOSIS — 2026-11-08

| Campo | Valor |
|---|---|
| Objetivo | Entender por qué el OV3660 se detecta pero falla al configurar 1600×1200 |
| Prioridad | **Cámara**; respaldo completo |
| Estado | ✅ **Cámara validada en VGA** (2026-11-08 07:47) |
| Pinout | **AI-Thinker validado empíricamente** (modelo comercial no confirmado) |

---

## 0. Resultado final

| Prueba | Resultado |
|---|---|
| `esp_camera_init(VGA)` | ✅ `ESP_OK` |
| PID | ✅ `0x3660` (OV3660) |
| Frame | ✅ 640×480 JPEG, 13 093 bytes |
| Imagen | ✅ `camera_vga_test_2026-11-08_074719.jpg` |
| Foto del usuario | ✅ `face_capture_2026-11-08_074743.jpg` |

El firmware mínimo con mapa AI-Thinker inicializó el sensor y capturó un frame. El fallo original `0x20002` ocurría al configurar **UXGA 1600×1200**; en **VGA** el hardware funciona. **No era un sensor muerto.**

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

**Resultado:** VGA funcionó. El sensor, la cinta y el bus SCCB están operativos. El problema original estaba en la configuración UXGA/driver, no en el hardware. Queda un warning SCCB aislado (`0x503d`) que no impide VGA.

## 6. Prueba ejecutada

1. Se compiló `esp32cam_vga_min_test` con mapa AI-Thinker candidato.
2. Se cargó **solo la app** en `0x10000` (sin erase ni cambio de bootloader/particiones).
3. Se reinició y se capturó el arranque: `ESP_OK`, PID `0x3660`.
4. Se capturó un frame VGA y una foto del usuario.
5. OpenCV validó ambas imágenes como 640×480 JPEG.

> La prueba usó el mapa AI-Thinker como **hipótesis empírica**. Al funcionar, el pinout de cámara quedó validado para esta placa; el modelo comercial sigue sin confirmarse por fotos.

### 6.1 Capturador Serial (prueba offline)

`scripts/capture_serial_jpeg.py` fue probado en modo `--file` con un JPEG **sintético** de 640×480:

```
Guardado: captured.jpg (5428 bytes)
JPEG válido: 640x480 (5428 bytes)
EXIT=0
```

Esto valida el parser del protocolo `JPEG_BEGIN`/`JPEG_END` y la decodificación OpenCV, **no** la cámara. La imagen sintética no se guarda como evidencia de cámara.

## 7. Limitaciones

- **UXGA 1600×1200 no se volvió a probar**; el criterio era VGA.
- El **modelo comercial** de la placa sigue sin confirmarse por fotos; el pinout de cámara sí quedó validado funcionalmente.
- Queda un warning SCCB (`0x503d`) aislado que no afecta VGA.
- No se midió alimentación ni se inspeccionó la cinta con instrumentos.
- La imagen es oscura/verdosa por la iluminación.

## 8. Decisión

La cámara **está validada en VGA** y el respaldo está completo. El siguiente paso es integrar la cámara en el firmware del proyecto (Wi-Fi + HTTP/MJPEG) usando el pinout ya validado. UXGA queda como mejora opcional, no como bloqueo.
