# Diagnóstico del error `Detected camera not supported` (0x20004)

| Campo | Valor |
|---|---|
| Fecha | 2026-11-07 |
| Dispositivo | ESP32-CAM, ESP32-D0WD-V3 rev 3.1, 4 MB, PSRAM OK |
| Firmware actual | ESP-IDF v4.1-dirty (preexistente en la placa) |
| Evidencia | `evidence/firmware/COM11_boot_full_2026-11-07.log` |

## 1. Qué significa el error

`0x20004` corresponde a `ESP_ERR_CAMERA_NOT_SUPPORTED` en el componente `esp32-camera` (base de errores de cámara `0x20000`). Lo emite `camera_probe()` cuando **no reconoce el PID del sensor** leído por SCCB (I²C).

`0x20002` corresponde a `ESP_ERR_CAMERA_FAILED_TO_SET_FRAME_SIZE`: el sensor **sí fue reconocido**, pero falló la escritura de registros para configurar la resolución.

No significan automáticamente "cámara rota". El primero suele indicar cable/contacto o sensor no soportado; el segundo, fallo de escritura SCCB (contacto, alimentación o configuración de resolución).

## 2. Evidencia observada

### 2.1 Arranque inicial (21:10) — error 0x20004

```
Card Mount Failed
PSRAM OK
[E][camera.c:1113] camera_probe(): Detected camera not supported.
[E][camera.c:1379] esp_camera_init(): Camera probe failed with error 0x20004
Camera init failed with error 0x20004
```

- La placa arranca, la PSRAM responde y el bus de cámara se inicializa.
- La SD no está insertada (`Card Mount Failed`), lo cual es normal.
- El fallo es reproducible en dos arranques.

### 2.2 Arranque tras reconectar (21:32) — sensor OV3660 y error 0x20002

```
PSRAM OK
[E][sccb.c:162] SCCB_Write16(): W [5825]=15 0 fail
[E][sccb.c:162] SCCB_Write16(): W [3802]=00 1 fail
[E][ov3660.c:382] set_framesize(): Setting framesize to: 1600x1200 failed
[E][camera.c:1344] camera_init(): Failed to set frame size
[E][camera.c:1406] esp_camera_init(): Camera init failed with error 0x20002
```

Archivo: `evidence/firmware/COM11_boot_after_reconnect_2026-11-07.log`.

**Interpretación:** el firmware **sí detectó un OV3660** (driver `ov3660.c`) e intentó configurar 1600×1200 (UXGA). Fallaron dos escrituras SCCB (`0x5825`, `0x3802`), por lo que no pudo aplicar la resolución. Esto es **mejor** que el error anterior: el sensor responde a la lectura de identificación, pero el enlace SCCB no es fiable o la alimentación no sostiene la configuración.

**Causas probables (en orden):**
1. Cinta/conector con contacto marginal (mejoró al reconectar, pero no es estable).
2. Alimentación insuficiente en 3.3 V/2.8 V durante la configuración.
3. Resolución solicitada (UXGA) incompatible con el módulo/PSRAM o con la configuración actual.
4. Sensor OV3660 con firmware/driver que no aplica bien la secuencia de registros.

**No se puede concluir todavía** que el sensor esté dañado ni que la placa sea AI-Thinker. La evidencia apunta a **OV3660**; falta confirmar el PID directo y el modelo de placa.

## 3. Causas posibles y cómo distinguirlas

| # | Causa | Probabilidad | Cómo se distingue |
|---|---|---|---|
| 1 | Cinta FFC floja, mal insertada o sucia | **Alta** (explica los fallos SCCB) | Reseatar; repetir arranques; si el error cambia o desaparece |
| 2 | Sensor distinto al esperado (OV3660 vs OV2640) | **Confirmada** por el driver `ov3660.c` | El firmware del docente asume OV2640; el proyecto debe soportar OV3660 |
| 3 | Configuración de pines de otra placa (no AI-Thinker) | Media | Comparar modelo/silkscreen; probar otro mapa de pines |
| 4 | Firmware antiguo (IDF 4.1) que no configura bien UXGA | Media | Compilar con esp32-camera 2.x (core 3.x) y resolución menor |
| 5 | Módulo de cámara o cinta dañados | Media | Probar con cámara/cinta de repuesto |
| 6 | Alimentación insuficiente | Media (fallos de escritura SCCB) | Medir 5 V/3.3 V/2.8 V; buscar brownouts o reinicios |

> La alimentación suele producir errores de captura, frames corruptos o reinicios (`Brownout detector was triggered`), no típicamente `NOT_SUPPORTED`. Aun así, se debe medir.

## 4. Plan de diagnóstico no destructivo (sin flashear)

1. **Reseatar la cinta** siguiendo `docs/CAMERA_RIBBON_CHECK.md`.
2. **Repetir el arranque 3 veces** y comparar: si a veces detecta OV3660 y a veces no, el contacto es intermitente.
3. **Verificar el modelo de placa** con fotos nítidas (frontal/trasera) y el silkscreen.
4. **Medir alimentación** en 5 V, 3.3 V y 2.8 V con multímetro.
5. Si persiste: **firmware de diagnóstico** que:
   - inicialice SCCB,
   - lea los registros PID/VER del sensor,
   - imprima el PID en hexadecimal,
   - pruebe VGA/SVGA (no UXGA) y la autodetección de esp32-camera 2.x.
   Ese paso **requiere autorización de flasheo** y respaldo completo.

## 5. Lo que NO se hará

- No se desactivará el detector de brownout (`WRITE_PERI_REG(RTC_CNTL_BROWNOUT_REG, 0)`) para "hacer que funcione".
- No se forzará el conector.
- No se flasheará sin respaldo verificado y autorización expresa.
- No se afirmará que la cámara está dañada sin antes leer el PID y probar una cinta/módulo alternativo.

## 6. Prueba de tres arranques — pendiente de autorización

La prueba se intentó el 2026-11-07 a las ~21:36, pero **no llegó a ejecutarse**: DeepSeek Harness devolvió `Error: spawn UNKNOWN` y se cerró. No se creó ningún archivo `COM11_boot_test_*.log` y no hay evidencia de reinicio por esa prueba.

**Plan cuando el usuario autorice:**

1. Confirmar que COM11 está presente y que ningún proceso lo ocupa.
2. Hacer hasta 3 capturas de arranque de solo lectura (6 s cada una), guardando cada log por separado.
3. Comparar: ¿aparece `ov3660` en las 3? ¿El error es siempre `0x20002` o a veces `0x20004`?
4. Si el puerto desaparece, detenerse y registrar.

Cada captura reinicia la placa, por eso requiere autorización (D-025).

## 7. Fuentes consultadas

- Espressif esp32-camera, issue #508: “Detected camera not supported only after a software reset” — https://github.com/espressif/esp32-camera/issues/508
- Espressif esp32-camera, issue #74: “Detected camera not supported” — https://github.com/espressif/esp32-camera/issues/74
- Espressif esp32-camera, issue #102: “esp-32 Camera probe failed with error 0x20004” — https://github.com/espressif/esp32-camera/issues/102
- espressif/arduino-esp32, discussion #12172: “ESP32-CAM (AI Thinker) camera_init() fails — error 0x20004” — https://github.com/espressif/arduino-esp32/discussions/12172

> Las fuentes externas se citan como referencia; no sustituyen la prueba en el hardware real.
