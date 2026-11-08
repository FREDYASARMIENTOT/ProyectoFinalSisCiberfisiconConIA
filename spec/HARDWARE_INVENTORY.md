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
| Cámara | **Falla la inicialización** con el firmware actual: `camera_probe(): Detected camera not supported`, error `0x20004` |
| Tarjeta SD | `Card Mount Failed` (no hay tarjeta insertada; esperado) |
| ESP32 DevKit auxiliar | **No detectada** |
| Modelo de placa | **Pendiente de confirmar con fotografías** (compatible con AI-Thinker ESP32-CAM) |
| Estado para flasheo | Chip y puerto identificados; **falta confirmar modelo físico, resolver la cámara y completar el respaldo** |
| Respaldo de flash | **Incompleto**: lecturas > ~192 KB fallan (`Read more than expected`); 64 KB estables |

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
| Inicialización | **Falla** de forma reproducible en dos arranques |
| Código | `camera_probe(): Detected camera not supported` |
| Error | `0x20004` (`ESP_ERR_NOT_SUPPORTED`) |
| Causas probables | (a) cinta FFC mal insertada o dañada; (b) sensor distinto al esperado por el firmware (p. ej., OV3660/OV5640 con configuración OV2640); (c) módulo de cámara ausente o defectuoso; (d) firmware antiguo (IDF 4.1) que no soporta el sensor instalado |
| Qué **no** se puede concluir aún | Que la cámara esté rota: primero hay que revisar la cinta y leer el PID del sensor |

**Acción recomendada (física, sin flashear):**
1. Desconectar la alimentación.
2. Reseatar la cinta FFC en el conector de la placa y en el módulo (levantar la pestaña, insertar hasta el fondo, cerrar).
3. Verificar orientación de los contactos.
4. Volver a alimentar y capturar el arranque.

Si persiste, se compilará un firmware de diagnóstico que lea el PID del sensor por SCCB (requiere autorización para flashear; antes se respalda la flash).

## 5. Hardware esperado según el enunciado

### 5.1 Dispositivo A — ESP32-CAM (prioritario)

| Característica | Esperado | Confirmado |
|---|---|---|
| Placa | ESP32-CAM (posible AI-Thinker) | ⚠️ Compatible; **modelo pendiente de fotos** |
| Chip | ESP32 | ✅ ESP32-D0WD-V3 rev 3.1 |
| Flash | 4 MB | ✅ 4 MB |
| PSRAM | 4–8 MB | ✅ Presente (`PSRAM OK`), tamaño por determinar |
| Cámara | OV2640 (posible OV3660/OV5640) | ❌ No inicializa; sensor por identificar |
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

**No se localizaron fotografías de los dispositivos** ni la guía docente del proyecto. Las fotos son necesarias para confirmar el modelo de placa y el sensor.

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
| Cámara | `FAIL` (firmware actual) — causa por diagnosticar |
| PSRAM | `PASS` (presente) |
| Servo / LEDs externos | `NOT TESTED` |
| ESP32 DevKit | `NOT DETECTED` |
