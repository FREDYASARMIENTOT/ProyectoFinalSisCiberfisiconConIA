# OV3660 HARDWARE STABILIZATION REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | 🟢 **Sesión estable: 10/10 frames; captura F01 en curso; monitorizar** |
| Git | `7f46ba9` + evidencia 20:12 |
| USB/FTDI | ✅ COM11, `VID_0403/PID_6001`, driver FTDI firmado, problema 0 |
| Firmware | `esp32cam_capture_recovery`, app-only en `0x10000` |
| Binario | 374 016 bytes, SHA-256 `967D…B3DE` |
| Cámara | ✅ 10/10 frames 640×480; histórico intermitente |
| Acciones de hardware | Sin cambios; sin mediciones |

---

## 1. Auditoría de solo lectura

### 1.1 Git y archivos

- Rama `master`, último commit `eee9882`.
- Sin cambios locales.
- No se modificó firmware, flash, bootloader ni particiones.
- No se abrió COM11 ni se reinició la placa en esta fase.

### 1.2 USB

| Comprobación | Resultado |
|---|---|
| USB Serial Converter | ✅ OK |
| USB Serial Port | ✅ COM11 |
| VID/PID | ✅ `0403/6001` |
| Driver | ✅ FTDI `2.12.36.20`, firmado |
| Problema | ✅ 0 |

### 1.3 Firmware

- Fuente: `firmware/esp32cam_capture_ctrl/esp32cam_capture_ctrl.ino`.
- Configuración: VGA, JPEG, PSRAM, 4 frames de calentamiento, `fb_count=1`.
- No usa Wi-Fi, SD, servo, LEDs ni reconocimiento.
- No desactiva brownout.
- Binario IDE: 373 424 bytes, SHA `B70703E7835A6242B5C6C7E701E2C74690F14C222A23BED43B45DC3514489433`.
- La app se escribió **solo** en `0x10000`; la app original sigue en `original_app0_2026-11-07.bin`.
- **No se releyó la flash** en esta auditoría (requeriría reiniciar); la correspondencia se basa en la escritura app-only verificada y el hash del binario.

### 1.4 Últimos registros

**Éxito previo:** `READY`, `PID=0x3660`, frame VGA de 18 979 bytes.

**Fallo posterior:**

```
E (1463) i2c_master: I2C hardware timeout detected
E (1463) sccb-ng: W [568e]=11 fail
E (1463) camera: Camera probe failed with error 0xffffffff(ESP_FAIL)
E (1463) esp_camera_init(): Camera init failed with error 0xffffffff
CAMARA NO INICIALIZADA
```

**Último intento:** `sccb-ng: W [583a]=15 fail`, `esp_camera_init -> 0xffffffff`.

### 1.5 Prueba única tras reseat/cable (19:43)

```
I2C bus is still busy but software timeout detected
sccb-ng: W [380f]=0f fail
ov3660: Setting framesize to: 640x480 failed
esp_camera_init(VGA) -> 0x20002
CAMARA NO INICIALIZADA
```

- El driver **sí reconoce OV3660** y llega a `set_framesize`.
- Falla el byte bajo de `Y_TOTAL_SIZE` (`0x380f`, VTS).
- No se envió `P`; no hay frame nuevo.
- Log: `evidence/firmware/OV3660_STABILIZATION_TEST_2026-11-08.log` (SHA-256 `A33BB980…6818`).

Los logs crudos tienen líneas duplicadas por la lectura por bloques; se conservan como evidencia, no se corrigen.

### 1.6 Recuperación SCCB cargada (20:00)

Se cargó `esp32cam_capture_recovery` (374 016 B, SHA `967D…B3DE`) solo en `0x10000`; escritura verificada.

**Primer arranque:** `SCCB: power-cycle`, `9 SCL + STOP`, `esp_camera_init -> ESP_OK`, PID `0x3660`, `READY`, JPEG 16 928 B 640×480 válido.

**Segundo arranque controlado:** `CAMARA NO INICIALIZADA`; sin READY.

La app de captura abrió, recibió 4 frames de preview y falló con `frame no tiene cabecera/fin JPEG válidos`; no se inició la captura. **No se hicieron más reinicios.**

Detalle: `OV3660_RECOVERY_INTERMITTENT_2026-11-08.md`.

### 1.7 Corrección de concurrencia/parser y 10 frames (20:12)

- Mutex `Local\SisCiberfisicoCaptura_COM11`: una sola instancia; log `logs/capture_instance.json`.
- Parser: lectura exacta, consumo de `JPEG_END`, reintento acotado solo para frame corrupto.
- Validación: **10/10 frames** de 14 814–17 058 B, SOI/EOI y OpenCV 640×480; sin reinicios.
- Aviso OpenCV `premature end of data segment` en 4 frames, no bloqueante.
- UI abierta en **F01**, 0/5 aceptadas; captura manual.

Detalle: `evidence/facial_dataset/CAPTURE_RECOVERY_10FRAME_2026-11-08.md`.

## 2. Hechos vs. hipótesis

| Hecho | Evidencia |
|---|---|
| USB/FTDI funciona | COM11, driver firmado, problema 0 |
| La ESP32 arranca | Chip, flash 4 MB, PSRAM 4 MB |
| La cámara a veces inicializa | `READY`, PID `0x3660`, frame 18 979 B |
| La cámara a veces falla en SCCB | `I2C timeout`, `W [568e]/[583a] fail`, `0xffffffff` |
| No es un fallo reproducible del binario | El mismo binario ya funcionó |

| Hipótesis | Estado |
|---|---|
| Alimentación insuficiente/inestable | **Sin medir** |
| Cable USB deficiente | Parcialmente mitigado con cable corto; no medido |
| FFC mal asentada | **Pendiente de reseat** |
| Conector FFC dañado | **Pendiente de inspección** |
| Módulo OV3660 defectuoso | **No demostrado**; no asumir |
| Firmware/configuración | Poco probable: mismo binario funcionó |

## 3. Procedimiento físico (placa apagada)

### B1. Apagado

1. Cerrar la interfaz de captura y cualquier Monitor Serie.
2. Desconectar el USB del FTDI.
3. Esperar **10 s**.
4. Confirmar que no hay LED de alimentación.

### B2. FTDI y alimentación

- Identificar modelo/serigrafía del adaptador.
- Confirmar si tiene selector **3,3 V / 5 V** y qué controla.
- **No mover el selector sin saber su función.**
- La placa debe recibir **5 V regulados** por su entrada 5 V; las señales UART deben ser 3,3 V.
- Si no hay multímetro, no improvisar mediciones.

### B3. Alimentación externa (solo si se sabe hacer)

- 5 V regulados, ≥ 1 A, GND común.
- Desconectar VCC del FTDI para no alimentar desde dos fuentes.
- Mantener TX/RX/GND.
- **Nunca** conectar 5 V al pin 3V3.

### B4. Cinta FFC

1. Identificar el conector.
2. Liberar la pestaña sin forzar.
3. Extraer la cinta recta.
4. Inspeccionar contactos: suciedad, doblez, daño.
5. Verificar orientación.
6. Insertar a fondo, paralela.
7. Cerrar la pestaña.
8. No usar herramientas metálicas ni raspar contactos.
9. Si la pestaña está rota o no bloquea, **detenerse y documentar**.

### B5. Reconexión

- Cable USB corto de datos, puerto directo, sin hub.
- Confirmar LED/alimentación.
- **Detenerse y escribir `listo`.**

## 4. Criterios

| ID | Criterio | Estado |
|---|---|---|
| HW-01 | FTDI COM11 | ✅ PASS |
| HW-02 | 5 V verificado | ⏳ PENDIENTE |
| HW-03 | 3V3 verificado | ⏳ PENDIENTE |
| HW-04 | FFC inspeccionada/asentada | ⚠️ PARTIAL (reseat reportado; sin foto) |
| HW-05 | Init VGA ESP_OK | ✅ PASS (10/10; histórico intermitente) |
| HW-06 | PID 0x3660 | ✅ PASS |
| HW-07 | Frame JPEG | ✅ PASS (10 frames) |
| HW-08 | 640×480 decodificado | ✅ PASS |
| HW-09 | Sin SCCB/I2C | ✅ PASS (sesión de 10 frames) |
| HW-10 | Evidencia | ✅ PASS (informe + JSON) |

## 5. Próximo paso

Continuar la captura manual de F01 (5 aceptadas) y las 13 poses. Si aparece `CAMARA NO INICIALIZADA` o falla SCCB, detener la captura y probar primero alimentación 5 V/contacto FFC; no reiniciar en bucle. Decisión provisional: **NO COMPRAR**.
