# CAMERA DIAGNOSTIC READINESS — 2026-11-08

| Campo | Valor |
|---|---|
| Sketch | `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino` |
| Estado | Auditado y **compilado**; **no flasheado** |
| Sensor | OV3660 detectado por el firmware original |
| Error actual | `0x20002` al configurar 1600×1200 |
| Frame válido | **No obtenido** |
| Autorización | **Pendiente** (Nivel 2, separada del respaldo) |

---

## 1. Checklist del sketch

| Requisito | Estado | Detalle |
|---|---|---|
| Mapa de pines como hipótesis | ✅ PASS | `USE_AI_THINKER_CANDIDATE=1`, comentario explícito; no confirmado |
| Sin Wi-Fi | ✅ PASS | No incluye `WiFi.h` |
| Sin SD | ✅ PASS | No usa `SD` |
| Sin servo | ✅ PASS | No incluye `ESP32Servo` |
| Sin LEDs | ✅ PASS | No configura GPIO de LED |
| No desactiva brownout | ✅ PASS | No usa `WRITE_PERI_REG` |
| No escribe flash | ✅ PASS | Solo Serial |
| Información de sensor | ✅ PASS (si init OK) | PID/VER/MIDH/MIDL |
| Secuencia VGA/SVGA/UXGA | ✅ PASS | `TEST_STAGE_MAX=2`; se detiene en el primer fallo |
| Errores de init | ✅ PASS | Imprime `esp_err_to_name` |
| No confunde detección con captura | ✅ PASS | Exige `fb != nullptr` y reporta bytes |
| Limitación OV3660 | ✅ PASS | Documentada: si init falla, no hay PID por este sketch |
| Compilación 3.3.12 | ✅ PASS | FQBN `esp32:esp32:esp32:PSRAM=enabled,PartitionScheme=huge_app` |

## 2. Compilación verificada

| Dato | Valor |
|---|---|
| Programa | 373 121 bytes (11 %) |
| Globales | 34 092 bytes (10 %) |
| Binario | `evidence/compilation/esp32cam_diag_safe_2026-11-08.bin` |
| Tamaño | 373 264 bytes |
| SHA-256 | `87749351FDCF7412ADB7781917BF8C413B2473504B77A3B8DCE57C8DE1EE0B7F` |
| Log | `evidence/compilation/compile_diag_safe_2026-11-08.log` |
| Flasheado | **No** |

## 3. Qué sabemos y qué no

| Hecho | Hipótesis | Pendiente |
|---|---|---|
| OV3660 detectado (`ov3660.c`) | Cinta/contacto | PID directo |
| `0x20002` al aplicar 1600×1200 | Alimentación | Frame VGA |
| SCCB falla en `0x5825`/`0x3802` | UXGA no sostenible | Frame SVGA |
| PSRAM OK | Pinout incorrecto | Frame UXGA |
| `0x20004` antes de reconectar | Driver IDF 4.1 | Modelo de placa |
| — | Sensor dañado (no asumir) | Fotos/inspección |

## 4. Procedimiento E2 — diagnóstico real (NO ejecutado)

> **Precondición absoluta:** respaldo 64/64 verificado + SHA-256 final registrado. Sin eso, **no se flashea**.

### 4.1 Qué se flashearía

- Sketch: `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino`
- Binario: `evidence/compilation/esp32cam_diag_safe_2026-11-08.bin`
- SHA-256: `87749351…0B7F`
- FQBN: `esp32:esp32:esp32:PSRAM=enabled,PartitionScheme=huge_app`

### 4.2 Riesgo

Flashear **reemplaza la app original** en la partición `app0`. El bootloader y la tabla de particiones también pueden cambiar si el esquema difiere. La recuperación depende del respaldo 4 MB.

### 4.3 Recuperación

Con el respaldo completo:

```powershell
# NO ejecutar sin autorización
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 write-flash 0x0 evidence\environment\flash_backup\original_flash_2026-11-07.bin
```

Esto restaura el contenido original byte a byte. Requiere autorización separada.

### 4.4 Secuencia de prueba

1. Abrir Monitor Serie a 115200 (autorizado).
2. Leer PID/VER/MIDH/MIDL.
3. VGA: capturar un frame; verificar `FRAME OK`.
4. SVGA solo si VGA OK.
5. UXGA solo si SVGA OK.
6. Registrar errores SCCB y heap/PSRAM.

### 4.5 Criterio de éxito

- **P1-06:** al menos un frame VGA válido (`fb->len > 0`, `fb->width=640`, `fb->height=480`).
- La detección OV3660 **no** cuenta como éxito.

## 5. Limitaciones

- Si `esp_camera_init` falla, el sketch no puede leer el PID.
- El mapa AI-Thinker es candidato; no se debe cambiar al azar.
- No se ha medido alimentación ni inspeccionado la cinta.
- No se ha confirmado el modelo de placa.
- No se ha capturado ningún frame.

## 6. Autorización solicitada

**Una sola autorización, separada del respaldo:** flashear `esp32cam_diag_safe` y abrir el Monitor Serie, **solo después de 64/64**. No incluye borrar toda la flash.

## 7. Conclusión

El sketch está listo y compilado, pero **no hay evidencia de captura**. La Fase 1 no puede cerrarse con la sola detección del sensor.
