# OV3660 RECOVERY — RESULTADO INTERMITENTE — 2026-11-08

| Campo | Valor |
|---|---|
| Firmware cargado | `esp32cam_capture_recovery` |
| Offset | `0x10000` |
| SHA-256 | `967D2B09337BE1B9F2C60F408016BFF899AB01A351D5D66388E56E849210B3DE` |
| Escritura | ✅ verificada (hash correcto) |
| Primer arranque | ✅ `ESP_OK`, PID `0x3660`, JPEG 16 928 B, 640×480 |
| Segundo arranque | ❌ `CAMARA NO INICIALIZADA` |
| Estabilidad | ❌ **No demostrada** |
| Fotos nuevas | **0** |
| Dataset final | No |
| LBPH definitivo | No |

---

## 1. Primer arranque tras la escritura

Mensajes reales:

```
=== ESP32-CAM CAPTURE RECOVERY (VGA) ===
Chip: ESP32-D0WD-V3 rev 301
Flash: 4194304 | PSRAM: 1 (4194304)
SCCB: power-cycle del sensor
SCCB: recuperacion de bus (9 SCL + STOP)
esp_camera_init(VGA) -> 0x0 (ESP_OK)
Sensor: PID=0x3660 VER=0x00
READY
FRAME 16928 640x480 fmt=4
JPEG_BEGIN 16928
```

Verificación en memoria:

- Bytes: **16 928**
- SOI/EOI: ✅
- OpenCV: ✅ 640×480
- No se guardó como foto de dataset.

Log: `evidence/firmware/OV3660_RECOVERY_TEST_2026-11-08.log`.

## 2. Interfaz de captura

Se abrió `scripts/start_capture.cmd` con `--port COM11 --shots 5 --verbose`.

- La ESP32 arrancó con recuperación y `READY`.
- La app recibió varios frames de preview: 16 272, 15 901, 15 933, 15 929 bytes.
- Después falló:

```
ERROR: El frame no tiene cabecera/fin JPEG válidos
Presione una tecla para continuar...
```

- Se observaron **dos procesos Python** con la misma línea de comandos al inicio; no se determinó si la corrupción fue por competencia por COM11, por pérdida de bytes o por el parser.
- La app quedó en pausa y no abrió una sesión de captura utilizable.

## 3. Segundo arranque controlado

Para comprobar estabilidad se abrió **una sola** conexión y se esperó `READY`:

```
INIT_FAIL
READY False
```

La placa respondió `CAMARA NO INICIALIZADA`. No se capturó el código exacto (`0x20002`/`0xffffffff`) porque el script de prueba no imprimió las líneas previas; **no se reintentó** para no encadenar reinicios.

## 4. Interpretación

- La recuperación SCCB/PWDN **puede** llevar a `ESP_OK`, pero **no es estable**.
- El primer arranque demuestra que el sensor, el pinout y la configuración VGA son correctos.
- El segundo fallo demuestra que el problema persiste; no se puede declarar la cámara estabilizada.
- El fallo de la app es secundario y no se investiga más hasta estabilizar la cámara.
- No se declara el sensor dañado.

## 5. Estado

- No se hicieron más reinicios.
- No se capturaron fotos nuevas.
- No se preparó el dataset final.
- No se entrenó LBPH definitivo.
- El firmware de recuperación queda instalado; la app de captura no está corriendo.
- Se conserva el respaldo de flash y la app original.

## 6. Limitación

La causa raíz sigue sin identificarse. La evidencia apunta a una **inestabilidad SCCB/alimentación/contacto** que la recuperación por software no elimina de forma fiable. Se necesita una prueba eléctrica o de contacto, pero no se realizó en esta misión.
