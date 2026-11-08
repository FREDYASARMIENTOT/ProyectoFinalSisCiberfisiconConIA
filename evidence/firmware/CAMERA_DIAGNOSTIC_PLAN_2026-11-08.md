# CAMERA DIAGNOSTIC PLAN — 2026-11-08

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital — Sistemas Ciberfísicos con IA |
| Objetivo | Entender por qué la cámara OV3660 se detecta pero falla al configurar 1600×1200 |
| Estado | **Plan offline**; ninguna prueba física ejecutada |
| Sketch seguro | `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino` (compilado, no flasheado) |

---

## 1. Evidencia disponible

| Hecho | Evidencia |
|---|---|
| Sensor detectado como OV3660 | `evidence/firmware/COM11_boot_after_reconnect_2026-11-07.log` (`ov3660.c`) |
| Error actual `0x20002` | Mismo log: `set_framesize(1600x1200) failed` |
| Error anterior `0x20004` | `COM11_boot_full_2026-11-07.log` |
| Escrituras SCCB fallidas | `W [5825]=15 0 fail`, `W [3802]=00 1 fail` |
| PSRAM OK | Boot log |
| SD ausente | `Card Mount Failed` (normal sin tarjeta) |
| Firmware original | ESP-IDF v4.1-dirty, app0 3 MB |
| Modelo de placa | **No confirmado** (sin fotos) |

## 2. Matriz de hipótesis

| Hipótesis | Evidencia disponible | Cómo comprobarla | Riesgo | Estado |
|---|---|---|---|---|
| Cinta flex mal conectada / contacto marginal | El error cambió de `0x20004` a `0x20002` tras reconectar; fallan escrituras SCCB | Inspección y reseat autorizados; repetir arranque | Bajo | **No comprobada** |
| Alimentación insuficiente (5 V / 3.3 V / 2.8 V) | SCCB falla; no hay brownout registrado; PSRAM OK | Medir tensiones con multímetro; fuente 5 V ≥ 1 A | Medio | **No comprobada** |
| Resolución UXGA no soportada/sostenible | Falla exactamente al aplicar 1600×1200 | Probar VGA y SVGA antes de UXGA | Bajo | **No comprobada** |
| Mapa de pines incorrecto | Modelo de placa no confirmado; se usa mapa AI-Thinker candidato | Fotos/silkscreen; confirmar pinout | Medio | **No comprobada** |
| Problema SCCB (bus, pull-ups, sensor) | Dos escrituras fallidas en registros distintos | Diagnóstico con VGA/SVGA y lectura de PID; revisar cinta | Medio | **No comprobada** |
| Firmware/driver antiguo (IDF 4.1) | El firmware original es de 2019; puede manejar mal OV3660 | Probar sketch con core 3.3.12 (esp32-camera 2.x) | Bajo | **No comprobada** |
| Sensor dañado | No hay evidencia directa | Descartar tras probar cinta, alimentación y VGA | Bajo | **No asumir** |
| PSRAM/búfer insuficiente para UXGA | PSRAM OK, pero UXGA JPEG requiere más memoria | Probar VGA/SVGA; medir heap | Bajo | **No comprobada** |

> Ninguna hipótesis se declara causa confirmada.

## 3. Secuencia de pruebas (futura sesión autorizada)

1. **PID y versión del sensor**: imprimir PID/VER/MIDH/MIDL. Si `esp_camera_init` falla, no se puede leer por este sketch; anotarlo.
2. **Inicializar con el mapa de pines confirmado** (hoy es candidato AI-Thinker; no confirmado).
3. **VGA (640×480)**: capturar un frame; verificar `fb->len > 0`.
4. **SVGA (800×600)** solo si VGA funcionó.
5. **UXGA (1600×1200)** solo si SVGA funcionó.
6. **Un único frame por etapa**; no streaming.
7. **Registrar** resultado, errores SCCB, `esp_err_to_name`, heap libre y PSRAM.

## 4. Sketch seguro

`firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino`

| Característica | Implementación |
|---|---|
| Wi-Fi | **No** |
| SD | **No** |
| LEDs/servo | **No** |
| Escritura en flash | **No** (solo Serial) |
| Brownout | **No se desactiva** |
| Mapa de pines | AI-Thinker **candidato**, con `#error` si no se define |
| Resolución | `TEST_STAGE_MAX` (0=VGA, 1=+SVGA, 2=+UXGA) |
| Frame | Uno por etapa |
| Mensajes | Serial 115200, claros |
| Sensor | PID/VER/MIDH/MIDL si init OK |

### 4.1 Compilación

- FQBN: `esp32:esp32:esp32:PSRAM=enabled,PartitionScheme=huge_app`
- Resultado: **Compilado** (373 121 bytes, 11 %; globales 34 092 bytes, 10 %).
- Binario: `evidence/compilation/esp32cam_diag_safe_2026-11-08.bin`
- SHA-256: `87749351FDCF7412ADB7781917BF8C413B2473504B77A3B8DCE57C8DE1EE0B7F`
- **No flasheado.**

## 5. Árbol de decisión

```
init OK?
├─ NO → revisar cinta/contacto, alimentación, mapa de pines.
│        No se puede leer PID con este sketch; documentar error.
└─ SÍ → leer PID.
         ├─ PID != OV3660 → actualizar hipótesis/modelo.
         └─ PID == OV3660 → probar VGA.
              ├─ VGA falla → SCCB/alimentación/contacto.
              └─ VGA OK → probar SVGA.
                   ├─ SVGA falla → limitar app a VGA; documentar.
                   └─ SVGA OK → probar UXGA.
                        ├─ UXGA falla → usar VGA/SVGA; documentar.
                        └─ UXGA OK → resolución máxima validada.
```

## 6. Evidencia que debe capturarse

- Log serial completo de cada etapa.
- `esp_camera_init` y `set_framesize` con códigos.
- PID/VER/MIDH/MIDL.
- `fb->len`, `fb->width`, `fb->height`, `fb->format`.
- Heap libre / PSRAM.
- Fotos de la placa y del conector (si se autoriza).
- Medición de tensiones (si se autoriza).

## 7. Criterios de parada

- La placa se reinicia o COM11 desaparece.
- Olor/calentamiento anormal.
- `esp_camera_init` falla de forma repetida.
- Se detecta un modelo de placa distinto.
- Cualquier operación requiere flashear sin respaldo 64/64.

## 8. Limitaciones

- El sketch no puede leer el PID si `esp_camera_init` falla antes.
- El mapa de pines es una hipótesis; no se debe cambiar al azar.
- No se ha medido alimentación ni inspeccionado la cinta.
- No se ha confirmado el modelo comercial de la placa.
- No se ha capturado ningún frame todavía.

## 9. Autorización requerida

1. **Flashear** el sketch seguro (después de respaldo 64/64 verificado y autorización expresa).
2. **Abrir el puerto / Monitor Serie** para leer el diagnóstico.
3. **Inspección física** de cinta y medición de tensiones (la hace el usuario).

**No se ejecutó ninguna de estas acciones en esta sesión.**
