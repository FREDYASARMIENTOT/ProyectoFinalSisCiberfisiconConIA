# HARDWARE INVENTORY — Inventario y estado del hardware

| Campo | Valor |
|---|---|
| Fecha de auditoría | 2026-11-07 20:55–21:10 (America/Bogota) |
| Equipo anfitrión | Lenovo 21MR · Windows 11 Enterprise 10.0.26200 |
| Método | `Get-PnpDevice`, `Win32_PnPEntity`, registro `SERIALCOMM`, `pnputil`, captura serial, `esptool` (solo lectura) |
| Evidencias | `evidence/environment/02…04, 10`, `evidence/firmware/COM11_boot_*`, `esptool_*` |

---

## 1. Resumen ejecutivo

| Hallazgo | Resultado |
|---|---|
| ¿ESP32 conectada? | **SÍ** — responde en `COM11` y es identificable por `esptool` |
| Chip | **ESP32-D0WD-V3** (revisión v3.1), 240 MHz, 40 MHz, Wi-Fi + BT |
| MAC | `20:50:0d:8d:0e:14` |
| Flash | **4 MB**, `mode DIO`, 40 MHz, fabricante JEDEC `0x5E` |
| PSRAM | **Presente** (el firmware imprime `PSRAM OK`); tamaño no determinado |
| Puente USB-UART | **FTDI FT232R** (`0403:6001`, serial `A5069RR4`), COM11 |
| Auto-reset | **Sí** — esptool entra al bootloader y reinicia por DTR/RTS |
| Cámara | **OV3660 detectado** por el driver del firmware; falla al configurar 1600×1200 (`0x20002`) por escrituras SCCB fallidas |
| Tarjeta SD | `Card Mount Failed` (no hay tarjeta insertada; esperado) |
| ESP32 DevKit auxiliar | **No detectada** |
| Modelo de placa | **Pendiente de confirmar con fotografías** (compatible con AI-Thinker ESP32-CAM) |
| Estado para flasheo | Chip y puerto identificados; **falta confirmar modelo físico, resolver la cámara y completar el respaldo** |
| Respaldo de flash | **Incompleto**: 30/64 archivos (1 966 080 bytes); 29 verificados y bloque 30 sin hash; faltan 34 bloques; E1 detenido por doble lectura |

> El dispositivo ya contiene un firmware (ESP-IDF v4.1-dirty) que arranca, detecta PSRAM y falla al inicializar la cámara. **No se ha escrito nada en la flash.** El respaldo completo de 4 MB está pendiente: las lecturas de más de ~192 KB fallan con el adaptador actual; las de 64 KB son estables.

---

## 2. Dispositivos USB detectados

| # | Dispositivo (PnP) | VID:PID | Clase | Función inferida |
|---|---|---|---|---|
| 1 | USB Serial Port (COM11) | `0403:6001` | Ports | **FTDI FT232R — adaptador de la ESP32-CAM** |
| 2 | USB Serial Converter | `0403:6001` | USB | Interfaz del FTDI |
| 3 | Integrated Camera / Camera DFU | `04F2:B808` | Camera | Webcam integrada (fuente de simulación) |
| 4 | FPC Fingerprint Reader | `10A5:D805` | Biometric | Huella del portátil |
| 5 | Realtek Bluetooth Adapter | `0BDA:4853` | Bluetooth | Bluetooth integrado |
| 6 | Combo teclado/mouse | `A8A4:2255` | HID | Periférico |
| 7 | Teclado | `1A2C:2C27` | HID | Periférico |
| 8 | Hub USB genérico | `0A05:7211` | USB | Concentrador |

**Nota:** la ESP32 no aparece como dispositivo USB propio porque la conexión es a través del puente FTDI. Su presencia se confirma por el puerto serie y por `esptool`, no por un VID de Espressif.

## 3. Puerto COM e identificación

| Dato | Valor |
|---|---|
| Puerto | `COM11` |
| Dispositivo | USB Serial Port (COM11) |
| Puente | FTDI FT232R |
| Driver | FTDI 2.12.36.20 (27/10/2024) |
| Apertura | Correcta; no bloqueado por otro proceso |
| Datos | Boot log ESP-IDF y respuesta a `esptool` |

### 3.1 Identificación del chip (`esptool chip-id`)

```
Chip type:          ESP32-D0WD-V3 (revision v3.1)
Features:           Wi-Fi, BT, Dual Core + LP Core, 240MHz, Vref calibration in eFuse
Crystal frequency:  40MHz
MAC:                20:50:0d:8d:0e:14
```

### 3.2 Flash (`esptool flash-id`)

```
Manufacturer: 5e
Device: 4016
Detected flash size: 4MB
Flash voltage set by a strapping pin: 3.3V
```

### 3.3 Boot log (evidencia)

```
ets Jul 29 2019 12:21:46
rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)
mode:DIO, clock div:2
I (31) boot: ESP-IDF v4.1-dirty 2nd stage bootloader
I (31) boot: chip revision: 3
I (46) boot.esp32: SPI Mode       : DIO
I (51) boot.esp32: SPI Flash Size : 4MB
I (60) boot: Partition Table:
I (71) boot:  0 nvs       WiFi data   01 02 00009000 00005000
I (79) boot:  1 otadata   OTA data    01 00 0000e000 00002000
I (86) boot:  2 app0      OTA app     00 10 00010000 00300000
I (94) boot:  3 spiffs    Unknown     01 82 00310000 000f0000
...
Card Mount Failed
PSRAM OK
[E][camera.c:1113] camera_probe(): Detected camera not supported.
[E][camera.c:1379] esp_camera_init(): Camera probe failed with error 0x20004
Camera init failed with error 0x20004
```

Archivos: `evidence/firmware/COM11_boot_full_2026-11-07.log`, `COM11_boot_2026-11-07.log`.

## 4. Diagnóstico de la cámara

| Aspecto | Observación |
|---|---|
| Inicialización (21:10) | **Falla** con `camera_probe(): Detected camera not supported` (`0x20004`) |
| Inicialización (21:32, tras reconectar) | **Detecta OV3660** (`ov3660.c`), pero falla al configurar 1600×1200 (`0x20002`) |
| SCCB | Dos escrituras fallidas: `W [5825]=15 0 fail` y `W [3802]=00 1 fail` |
| Causas probables | (a) cinta/conector con contacto marginal; (b) alimentación insuficiente; (c) resolución UXGA no sostenible; (d) firmware/driver antiguo |
| Qué **no** se puede concluir aún | Que la cámara esté rota o que la placa sea AI-Thinker; falta confirmar PID directo y fotos |
| Evidencia | `evidence/firmware/COM11_boot_after_reconnect_2026-11-07.log` |

**Hallazgo clave:** el sensor **sí responde** a la lectura de identificación (el driver lo reconoce como OV3660). El fallo está en la **escritura de registros** para aplicar la resolución, lo que apunta a contacto o alimentación, no a un sensor ausente.

## 5. Hardware esperado según el enunciado

### 5.1 Dispositivo A — ESP32-CAM (prioritario)

| Característica | Esperado | Confirmado |
|---|---|---|
| Placa | ESP32-CAM (posible AI-Thinker) | ⚠️ Compatible; **modelo pendiente de fotos** |
| Chip | ESP32 | ✅ ESP32-D0WD-V3 rev 3.1 |
| Flash | 4 MB | ✅ 4 MB |
| PSRAM | 4–8 MB | ✅ Presente (`PSRAM OK`), tamaño por determinar |
| Cámara | OV3660 (detectado por el driver; pendiente confirmación por PID directo) | ⚠️ Responde a identificación, falla al configurar 1600×1200 |
| Cinta FFC | Presente y bien conectada | ❌ Por verificar físicamente |
| Adaptador USB | CH340/CP2102/FTDI | ✅ FTDI FT232R con auto-reset |
| Alimentación | 5 V ≥ 1 A | ❌ No medida |
| LED | GPIO33 / GPIO4 | ❌ Por confirmar con la placa a la vista |
| Botones | En el adaptador (RST/IO0) | ❌ Por confirmar |

### 5.2 Dispositivo B — ESP32 DevKit (auxiliar)

| Característica | Esperado | Confirmado |
|---|---|---|
| Módulo | ESP-32S con antena PCB | ❌ No detectado |
| USB | CH340/CP2102 | ❌ No detectado |
| Cámara | No asumir que tiene | — |
| Uso propuesto | Indicadores remotos / banco de pruebas | Pendiente |

## 6. Fotografías y guía docente

En `references/` se preservaron:

| Archivo | Contenido |
|---|---|
| `digital_twins_Tao_2019.pdf` | Tao et al., *Digital Twin in Industry: State-of-the-Art*, IEEE TII 2019 |
| `Entregable_Lecciones_Aprendidas_Reto_ICT.docx` | Entregable de otra asignatura |

**No se localizaron fotografías de los dispositivos** en el repositorio, en Descargas, en OneDrive ni en los adjuntos de la sesión de DSH. El estudiante indica que las proporcionó, pero **no llegaron al agente**. Se necesitan para confirmar el modelo de placa y el sensor; ver §11.

## 7. Procedimiento de identificación: estado

| Paso | Estado |
|---|---|
| 1. Fotos frontal/trasera | ⬜ Pendiente |
| 2. Leer silkscreen | ⬜ Pendiente (requiere fotos) |
| 3. Identificar sensor | ⬜ Pendiente (requiere revisar cinta / leer PID) |
| 4. Medir alimentación | ⬜ Pendiente |
| 5. Enumerar USB | ✅ COM11 / FTDI |
| 6. `esptool chip_id` / `flash_id` | ✅ ESP32-D0WD-V3, 4 MB |
| 7. Confirmar objetivo único | ✅ Solo un ESP32 presente |
| 8. Fijar placa y compilar | ⬜ Pendiente de confirmación física |

## 8. Mapa de pines de referencia (hipótesis AI-Thinker, **no confirmado**)

| Función | GPIO |
|---|---|
| Cámara D0–D7 | 5, 18, 19, 21, 36, 39, 34, 35 |
| XCLK / PCLK / VSYNC / HREF | 0 / 22 / 25 / 23 |
| SIOD / SIOC | 26 / 27 |
| PWDN / RESET | 32 / -1 |
| LED rojo | 33 |
| LED flash | 4 |
| SD (comparte) | 2, 4, 12, 13, 14, 15 |
| UART0 | 1 (TX), 3 (RX) |

> No se usará hasta confirmar la placa. Si el módulo es distinto, el mapa cambia.

## 9. Energía y cableado

- Alimentar con **5 V ≥ 1 A**; el puerto USB puede no bastar al encender Wi-Fi + cámara.
- No alimentar el servo desde 3.3 V; usar fuente externa de 5 V con GND común.
- No ocultar caídas de tensión deshabilitando protecciones.
- Verificar polaridad antes de conectar.

## 10. Estado del inventario

| Elemento | Estado |
|---|---|
| PC y herramientas | `PASS` |
| Adaptador FTDI + auto-reset | `PASS` |
| ESP32 (chip, flash, MAC) | `PASS` |
| Modelo de placa | `PARTIAL` — pendiente de fotos |
| Cámara | `FAIL` — OV3660 detectado, `0x20002` al configurar 1600×1200 |
| PSRAM | `PASS` (presente) |
| Servo / LEDs externos | `NOT TESTED` |
| ESP32 DevKit | `NOT DETECTED` |
| Respaldo de flash | `INCOMPLETO` (30/64; 29 verificados, bloque 30 sin hash) |
| Prueba de 3 arranques | `NOT EXECUTED` (`spawn UNKNOWN`) |
| Arduino IDE | **Microsoft Store 1.8.57.0 (IDE 1.8.19)**; preferencias corregidas a `board=esp32`, `serial.port=COM11` (ver §11.9) |

## 11. Eventos recientes y bloqueos (2026-11-07 21:20–21:45)

### 11.1 Desconexión del adaptador USB

| Hora | Evento |
|---|---|
| 21:24:09 | Inicia respaldo en bloques de 64 KB |
| 21:24:09–21:25:07 | Bloques 1–7 leídos correctamente (0x00000–0x6FFFF, 448 KB) |
| 21:25:08 | Bloque 8: `PermissionError(13, 'Acceso denegado')` al configurar el puerto |
| 21:25:10 | `Could not open COM11 ... FileNotFoundError` (el puerto ya no existe) |
| 21:25:12 | Tercer intento: el puerto sigue ausente |
| 21:26+ | `Get-PnpDevice` no muestra el FTDI `VID_0403`; no hay ningún puerto COM; no aparecen eventos en el log de Sistema |
| 21:32 | El usuario reconecta el adaptador; COM11 vuelve con el mismo VID/PID |
| 21:33:24 | Reanudación con `-Resume`; se reutilizan los 7 bloques |
| 21:34:04 | Bloque 12: el puerto desaparece de nuevo; reaparece a las 21:34:09 (5 s) |
| 21:34:19 | Bloque 13 completado; se detiene por instrucción del usuario (13/64) |

**Interpretación:** no es un bloqueo de software (otro proceso); el dispositivo USB **desapareció del sistema**. Causas probables:
- **manipulación física del montaje**: la primera desaparición (21:25) coincide con la reconexión del usuario a las 21:32; si se desenchufó para revisar la cinta, no es un fallo del adaptador. La segunda (21:34, 5 s) pudo ser movimiento del cable,
- cable USB o conector flojo,
- adaptador FTDI sobrecalentado o defectuoso,
- caída de alimentación durante la operación sostenida,
- puerto/hub USB inestable.

**Estado:** el respaldo queda pausado en **13/64 bloques**. Los bloques se conservan en
`evidence/environment/flash_backup/_chunks_original_flash_2026-11-07/`.

**Reanudación (cuando el puerto vuelva):**

```powershell
.\scripts\detect_ports.ps1
.\scripts\backup_flash.ps1 -Port COMx -Output evidence\environment\flash_backup\original_flash_2026-11-07.bin -Resume
```

### 11.2 Fotografías

No se encontraron imágenes de la placa ni del montaje en:
`references/`, `evidence/`, Descargas, OneDrive, ni en los adjuntos de la sesión.
El estudiante afirma haberlas proporcionado, pero no están accesibles para el agente.
**Acción:** subirlas de nuevo (frontal y trasera, nítidas, con el silkscreen legible).

### 11.3 Cámara

El error cambió tras reconectar: de `0x20004` (sensor no detectado) a `0x20002` (OV3660 detectado, fallo al configurar 1600×1200). Diagnóstico detallado y procedimiento seguro en `docs/CAMERA_ERROR_0x20004.md` y `docs/CAMERA_RIBBON_CHECK.md`.

### 11.4 Estado del respaldo

| Elemento | Valor |
|---|---|
| Bloques en disco | **30 de 64** (1 966 080 bytes) |
| Bloques verificados | **29** (1 900 544 bytes) |
| Bloque 30 | `0x1D0000`: archivo de 65 536 bytes, **sin hash** |
| Cobertura | 0x000000–0x1DFFFF (1.875 MB de 4 MB) |
| Faltantes | 34 (0x1E0000–0x3FFFFF) |
| Archivo concatenado | No generado |
| SHA-256 del respaldo | Pendiente |
| Integridad parcial | 29/29 hashes vs manifiesto; bloque 30 sin verificar |
| Integridad global | No verificable hasta completar los 64 bloques |

**Decisión:** E1 se detuvo en el bloque 30 por fallo de la segunda lectura. No se reintenta automáticamente. Se propone cuarentenar el bloque 30 (preservándolo) y reanudar con autorización. Ver `evidence/environment/FLASH_BACKUP_VERIFICATION.md`.

### 11.5 Prueba de tres arranques — NO EJECUTADA

La prueba se intentó a las ~21:36, pero el arnés devolvió `Error: spawn UNKNOWN` y DeepSeek Harness se cerró. **No se creó ningún archivo** `COM11_boot_test_*.log` y no hay evidencia de reinicio de la placa por esa prueba. El último arranque válido es el de las 21:32.

### 11.6 Auditoría de recuperación

Informe completo: `evidence/environment/RECOVERY_REPORT_2026-11-07.md`.
Resumen: 13/64 bloques verificados (13/13 hashes OK), COM11 presente y estable, sin procesos bloqueando el puerto, sketch de diagnóstico compilado y **nada escrito en la flash**.

### 11.7 Auditoría pre-reanudación (22:00)

Informe: `evidence/environment/PRE_RESUME_AUDIT_2026-11-07.md`.

| Dato | Valor |
|---|---|
| Bloques | 13/64; offsets consecutivos; 13/13 hashes vs manifiesto; sin duplicados ni bloques constantes |
| Archivo final 4 MB | No existe |
| COM11 | Presente; problem code 0; driver 2.12.36.20; última llegada 21:27:30; 12 s de sondeo pasivo estable |
| Script | v1 con defectos D1–D7; **v2 los corrige** (SelfTest 7/7); no ejecutado |
| Arduino IDE | Microsoft Store 1.8.57.0 (IDE 1.8.19); `preferences.txt` corregido a `board=esp32` y `serial.port=COM11`; core 3.3.12 y CLI 1.5.1 disponibles |
| `spawn UNKNOWN` | Sin crash dumps ni eventos; Python y COM11 funcionan |
| Decisión | No reanudar ni modificar el script hasta autorización |

### 11.8 Auditoría de Arduino IDE (22:10)

Informe: `evidence/environment/ARDUINO_IDE_AUDIT_2026-11-07.md`.

- IDE 1.8.19 (paquete Store 1.8.57.0), datos en `Documents\ArduinoData`.
- Perfil **ESP32 Dev Module** (`esp32:esp32:esp32`) disponible.
- **Discrepancia inicial:** `preferences.txt` guardaba `board=nano` y `serial.port=COM9`; se corrigió en la sesión de las 22:13 (ver §11.9).
- Core 3.3.12; sketch de diagnóstico compilado con CLI, no flasheado.
- El sketch `monitoreo_temperatura_sleep_nano` es de Arduino Nano y no se tocó.

### 11.9 Sesión supervisada de Arduino IDE (22:05–22:13)

| Acción | Resultado |
|---|---|
| IDE abierta (Store 1.8.57.0 / IDE 1.8.19) | Visible |
| Sketch abierto | `firmware/esp32cam_diag/esp32cam_diag.ino` |
| Puerto | **COM11** seleccionado (no abierto) |
| Configuración | ESP32 Dev Module · 4 MB · DIO · 40 MHz · PSRAM Enabled · Huge APP · 240 MHz · 115200 · Erase Disabled |
| Compilación (`Ctrl+R`) | **PASS**: “Compilado”, 372 749 bytes (11 %), 34 092 bytes globales (10 %) |
| Binario | `evidence/compilation/arduino_ide_build_2026-11-07/esp32cam_diag.ino.bin` (372 896 bytes) |
| SHA-256 del binario | `8BF06B85996488607CDDB3F00AD3F899A8EA4B1BE5FD0E897F6595CCF9796126` |
| Upload / Monitor / Erase / Burn | **No ejecutados** |
| Evidencia | `evidence/compilation/arduino_ide_compile_success_2026-11-07.png` |

> El primer `Ctrl+R` compiló por error `sketch_nov07a` (ventana vacía). Se cerró esa ventana y el segundo intento compiló el sketch correcto. Solo `arduino_build_134500` es válido.

### 11.10 Auditoría offline y preparación del respaldo seguro (2026-11-08)

| Elemento | Resultado |
|---|---|
| Respaldo | **13/64**; 51 faltantes (0x0D0000–0x3F0000); sin archivo final |
| `backup_flash_safe_v2.ps1` | Creado; `-DryRun`, `-Resume`, `-SelfTest`, `-DoubleRead`, SHA-256, MAC, protección de archivos |
| SelfTest | **7/7 PASS** con 64 bloques ficticios |
| DryRun real | 13/64 OK, 51 faltantes, **no ensambla** (exit 2) |
| `esp32cam_diag_safe.ino` | Creado y **compilado** (373 121 bytes, 11 %); no flasheado |
| COM11 / placa | **No se abrió, no se reinició** |
| Fase 1 | **NO validada** (falta 64/64 y un frame de cámara) |

Evidencias: `evidence/environment/OFFLINE_AUDIT_2026-11-08.md`, `BACKUP_SCRIPT_AUDIT_2026-11-08.md`, `PHASE1_AUDIT_2026-11-08.md`, `evidence/firmware/CAMERA_DIAGNOSTIC_PLAN_2026-11-08.md`.

### 11.11 Ejecución E1 real (2026-11-07 22:38–22:43)

| Evento | Resultado |
|---|---|
| Inicio | `backup_flash_safe_v2.ps1 -Port COM11 -Resume -DoubleRead` |
| MAC | `20:50:0D:8D:0E:14` correcta |
| Bloques 1–13 | Reutilizados (13/13 hashes OK) |
| Bloques 14–29 | Leídos con doble lectura OK |
| Bloque 30 (`0x1D0000`) | Primera lectura OK; **segunda lectura falló** a las 22:43:57 |
| Acción | Script detenido; sin reintento automático |
| Archivos en disco | **30** (1 966 080 bytes) |
| Verificados en manifiesto | **29** |
| Bloque 30 | `chunk_029_001D0000.bin` (65 536 bytes) **sin hash** |
| Faltantes | **34** (0x1E0000–0x3FFFFF) |
| Archivo final 4 MB | **No existe** |
| Escritura en flash | **Ninguna** |

**Recuperación propuesta (no ejecutada):** cuarentenar `chunk_029_001D0000.bin` (sin borrarlo), reanudar con `-Resume -DoubleRead`; el script relee el bloque 30 y continúa. Requiere autorización.

**E2/cámara:** no ejecutado. Sin respaldo 64/64 y sin fotos que confirmen el pinout, no se flashea ni se captura. Ver `evidence/camera/CAMERA_CAPTURE_REPORT.md`.
