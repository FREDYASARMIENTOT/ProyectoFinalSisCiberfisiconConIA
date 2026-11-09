# ACCEPTANCE TESTS — Criterios de aceptación y plan de pruebas

| Campo | Valor |
|---|---|
| Versión | 0.1 |
| Fecha | 2026-11-07 |
| Convención de estados | `PASS`, `FAIL`, `BLOCKED` (depende de hardware/autorización), `NOT TESTED` |
| Evidencias | `evidence/acceptance/CA-XX_*.{md,png,json,txt,log}` |

> **Regla:** ningún criterio se marca `PASS` sin evidencia archivada. Un resultado `BLOCKED` no es un fallo del sistema: es una dependencia externa (hardware, autorización) que debe resolverse.

---

## 1. Matriz de criterios de aceptación

| ID | Criterio | Método | Precondición | Estado actual | Evidencia esperada |
|---|---|---|---|---|---|
| CA-01 | Windows reconoce el dispositivo USB | D/I | ESP32-CAM conectada por adaptador | **PASS** (FTDI COM11 + ESP32 responde a `esptool`; el adaptador se desconectó a las 21:25, ver `HARDWARE_INVENTORY` §11) | `evidence/firmware/COM11_boot_full_*.log`, `esptool_chipid_*.log` |
| CA-02 | El agente identifica el puerto COM correcto | I/T | Dispositivo conectado | **PARTIAL** (COM11 = ESP32-D0WD-V3; modelo de placa pendiente de fotos) | `10_port_detection.json` + `esptool_chipid_*.log` |
| CA-03 | El firmware compila | T | arduino-cli + core ESP32 + sketch | **BLOCKED** (sin sketch ni arduino-cli) | `evidence/compilation/compile_*.log` + `.bin` |
| CA-04 | El firmware se carga correctamente | T/D | Puerto confirmado, modo bootloader | **BLOCKED** (no autorizado aún; respaldo de flash en curso) | `evidence/firmware/flash_*.log` + arranque serial |
| CA-05 | La cámara se inicializa | T | Firmware cargado | **FAIL**: primero `0x20004`; tras reconectar, OV3660 detectado y fallo `0x20002` al configurar 1600×1200. Ver `docs/CAMERA_ERROR_0x20004.md` | `evidence/firmware/COM11_boot_full_*.log`, `COM11_boot_after_reconnect_*.log` |
| CA-06 | Se reciben imágenes | T | Cámara OK + Wi-Fi | **BLOCKED** | JPEG de `/capture` + métricas de FPS |
| CA-07 | Python detecta rostros | T | Fuente de frames (ESP32 o webcam/video) | **NOT TESTED** | Test unitario + imagen anotada |
| CA-08 | El modelo reconoce el rostro autorizado | T/D | Modelo entrenado + iluminación controlada | **NOT TESTED** | Matriz de confusión + captura de la UI |
| CA-09 | Un rostro no autorizado no se clasifica como autorizado | T/D | Modelo + rostro de otra persona | **NOT TESTED** | Matriz de confusión + umbral aplicado |
| CA-10 | El dispositivo recibe las órdenes | T | Firmware + red | **BLOCKED** | Respuesta JSON de `/api/control` |
| CA-11 | La respuesta física se comprueba | D | LED/servo observable | **BLOCKED** | Video/foto del LED + telemetría |
| CA-12 | La interfaz muestra el estado actualizado | D | App Python corriendo | **NOT TESTED** | Captura de la UI |
| CA-13 | Se detecta la pérdida de comunicación | T | Simulador o desconexión real | **NOT TESTED** | Log de transición `STREAMING → COMM_LOST` |
| CA-14 | Se conserva evidencia de las pruebas | I | Ejecución de pruebas | **PARTIAL** (solo entorno) | Índice de evidencias + hashes |

## 1.1 Pruebas de diagnóstico adicionales (2026-11-07)

| ID | Prueba | Resultado | Evidencia |
|---|---|---|---|
| P-01 | Enumeración USB/serie | `PASS` | `evidence/environment/10_port_detection.*` |
| P-02 | Identificación de chip (`esptool chip-id`) | `PASS` | `evidence/firmware/esptool_chipid_2026-11-07.log` |
| P-03 | Identificación de flash (`esptool flash-id`) | `PASS` | `evidence/firmware/esptool_flashid_2026-11-07.log` |
| P-04 | Captura de arranque | `PASS` (log obtenido) | `evidence/firmware/COM11_boot_full_2026-11-07.log` |
| P-05 | Inicialización de cámara | `FAIL` (`0x20004` primero; tras reconectar, OV3660 y `0x20002`) | `COM11_boot_full_*.log`, `COM11_boot_after_reconnect_*.log` |
| P-06 | Lectura del PID del sensor | `NOT TESTED` (requiere firmware de diagnóstico y autorización) | — |
| P-07 | Respaldo completo de 4 MB | `INCOMPLETE` (13/64 bloques; dos desconexiones USB) | `evidence/environment/flash_backup/`, `USB_DROPOUT_2026-11-07.md` |
| P-08 | Fotos / modelo de placa | `BLOCKED` (no accesibles) | `evidence/environment/INITIAL_ENVIRONMENT_AUDIT.md` §8 |
| P-09 | Rúbrica del docente | `BLOCKED` (e-Aulas requiere login) | `references/COURSE_PAGE_2026-2E.md` |
| P-10 | LEDs soldados y probados | `NOT TESTED` | — |
| P-11 | Tres capturas de arranque para OV3660 | `NOT EXECUTED` (`spawn UNKNOWN`) | `evidence/environment/RECOVERY_REPORT_2026-11-07.md` |
| P-12 | Auditoría pasiva de los 13 bloques | `PASS` (13/13 hashes, offsets consecutivos, sin duplicados, final ausente) | `evidence/environment/PRE_RESUME_AUDIT_2026-11-07.md` |
| P-13 | Auditoría del script de respaldo | `FAIL` (D1–D7: sin hash/MAC, borra el final, regenera manifiesto) | `PRE_RESUME_AUDIT_2026-11-07.md` §3 |
| P-14 | Arduino IDE localizada | `PASS` (Microsoft Store 1.8.57.0 / IDE 1.8.19) | `ARDUINO_IDE_AUDIT_2026-11-07.md` |
| P-15 | COM11 sin abrir el puerto | `PASS` (problem code 0; 12 s estable) | `PRE_RESUME_AUDIT_2026-11-07.md` §4 |
| P-16 | Perfil ESP32 Dev Module disponible | `PASS` (`esp32:esp32:esp32`) | `ARDUINO_IDE_AUDIT_2026-11-07.md` §4 |
| P-17 | Configuración de compilación en la IDE | `PASS` (4 MB, DIO, 40 MHz, PSRAM, Huge APP, 115200, COM11) | `arduino_ide_compile_success_2026-11-07.png` |
| P-18 | Compilación del sketch de diagnóstico en la IDE | `PASS` (“Compilado”, 372 749 bytes, 11 %) | `evidence/compilation/arduino_ide_build_2026-11-07/` |
| P-19 | Upload / Monitor / Erase / Burn | `NOT EXECUTED` (correcto) | Sin procesos esptool/avrdude |
| P-20 | SelfTest del script v2 (64 bloques ficticios) | `PASS` (7/7: cobertura, ensamblado, faltante, hash, truncado, sin hash, protección) | `BACKUP_SCRIPT_AUDIT_2026-11-08.md` |
| P-21 | DryRun v2 contra 13 bloques reales | `PASS` (13/64, 51 faltantes, no ensambla) | `OFFLINE_AUDIT_2026-11-08.md` |
| P-22 | Compilación del sketch seguro de cámara | `PASS` (373 121 bytes, 11 %) | `COMPILE_DIAG_SAFE_2026-11-08.md` |
| P-23 | Respaldo completo 64/64 | `PASS` (64/64; 4 MB; SHA-256) | `FLASH_BACKUP_VERIFICATION.md` |
| P-24 | Captura de un frame de cámara | `PASS` (VGA 640×480, JPEG válido) | `CAMERA_CAPTURE_REPORT.md` |
| P-25 | E1 lectura real de flash | `PASS` (64/64 con reintentos; NVS volátil documentada) | `FLASH_BACKUP_VERIFICATION.md` |
| P-26 | Captura de rostro del usuario | `PASS` (640×480, OpenCV) | `face_capture_2026-11-08_074743.jpg` |

## 1.2 Criterios de cierre de Fase 1

| ID | Criterio | Evidencia exigida | Estado |
|---|---|---|---|
| P1-01 | Inventario de hardware | Modelo/pinout identificados o limitación documentada | ✅ PASS (pinout validado; modelo comercial no confirmado) |
| P1-02 | Respaldo completo | 64/64 bloques | ✅ PASS |
| P1-03 | Integridad del respaldo | Archivo 4 MB + SHA-256 final | ✅ PASS (`254D91B5…61ADA`) |
| P1-04 | Recuperabilidad | Procedimiento de restauración documentado | ✅ PASS (documentado; no ejecutado) |
| P1-05 | Diagnóstico de cámara | Sensor/errores identificados | ✅ PASS (OV3660/0x20002; VGA OK) |
| P1-06 | Captura de imagen | Al menos un frame VGA válido | ✅ PASS (640×480) |
| P1-07 | Estabilidad | Logs y prueba reproducible | ✅ PASS (respaldo 64/64 + dos capturas; warning SCCB aislado) |
| P1-08 | Trazabilidad | Requisitos → pruebas → evidencias | ✅ PASS |
| P1-09 | Seguridad | Historial de operaciones y autorizaciones | ✅ PASS |

### 1.3 Criterios de cámara

| ID | Criterio | Evidencia exigida | Estado |
|---|---|---|---|
| P1-C01 | Identificación de hardware | Fotos + pinout confirmado | ✅ PASS (pinout funcional; modelo no confirmado) |
| P1-C02 | Inicialización | OV3660 inicializa sin errores | ✅ PASS (`ESP_OK`) |
| P1-C03 | Captura VGA | Frame real 640×480 | ✅ PASS |
| P1-C04 | Integridad de imagen | JPEG decodificable y no vacío | ✅ PASS (OpenCV) |
| P1-C05 | Evidencia | Imagen guardada y mostrada | ✅ PASS |
| P1-C06 | Seguridad | Sin borrado ni escritura no autorizada | ✅ PASS |
| P1-C07 | Trazabilidad | Logs, configuración, código y resultados | ✅ PASS |

### 1.4 Fase 2 — captura facial

| ID | Criterio | Estado |
|---|---|---|
| P2-01 | Firmware compilado desde Arduino IDE | ✅ PASS (373 269 bytes) |
| P2-02 | Firmware cargado y verificado | ✅ PASS (app-only; READY/PID/frame) |
| P2-03 | Previsualización de cámara | ⚠️ PARTIAL (UI abrió; init intermitente) |
| P2-04 | 13 poses capturadas | ⏳ NOT TESTED (solo F01 piloto) |
| P2-05 | 5 imágenes válidas por pose | ⏳ NOT TESTED (solo 1) |
| P2-06 | Fotografías originales preservadas | ✅ PASS (piloto) |
| P2-07 | Metadata completa | ⚠️ PARTIAL (1 fila) |
| P2-08 | Control de calidad | ✅ PASS (métricas implementadas) |
| P2-09 | Dataset separado sin fuga | ⚠️ PARTIAL (split test implementado) |
| P2-10 | LBPH entrenado y guardado | ⏳ NOT TESTED (correcto) |
| P2-11 | Inferencia con datos independientes | ⏳ NOT TESTED |
| P2-12 | Métricas de evaluación | ⏳ NOT TESTED |
| P2-13 | Demostración visual | ⏳ NOT TESTED |
| P2-14 | Trazabilidad y documentación | ⚠️ PARTIAL |

### 1.5 Recuperación USB/FTDI (P3.1)

| ID | Criterio | Estado |
|---|---|---|
| USB-01 | Windows detecta FTDI | ✅ PASS |
| USB-02 | VID/PID real | ✅ PASS (`0403/6001`) |
| USB-03 | Estado del controlador | ✅ PASS (FTDI 2.12.36.20 firmado) |
| USB-04 | Virtual COM Port | ✅ PASS (COM11) |
| USB-05 | Arduino IDE muestra COM | ✅ PASS |
| USB-06 | Número COM exacto | ✅ PASS (COM11) |
| USB-07 | Lectura serial controlada | ✅ Comunicación; ❌ cámara |
| USB-08 | Sin modificar firmware/flash | ✅ PASS |
| USB-09 | Sin tocar FFC energizada | ✅ PASS |
| USB-10 | Resultados documentados | ✅ PASS |

### 1.6 Estabilización OV3660 (P2-HARDWARE)

| ID | Criterio | Estado |
|---|---|---|
| HW-01 | FTDI COM11 | ✅ PASS |
| HW-02 | Alimentación 5 V verificada | ⏳ PENDING |
| HW-03 | Alimentación 3V3 verificada | ⏳ PENDING |
| HW-04 | FFC inspeccionada/asentada | ⏳ PENDING |
| HW-05 | Init VGA `ESP_OK` | ⚠️ PARTIAL (1.er boot OK; 2.º falló) |
| HW-06 | PID `0x3660` | ✅ PASS (1.er boot) |
| HW-07 | Frame JPEG completo | ✅ PASS (16 928 B) |
| HW-08 | 640×480 decodificado | ✅ PASS |
| HW-09 | Sin SCCB/I2C | ⚠️ PARTIAL (no estable) |
| HW-10 | Evidencia | ⚠️ PARTIAL |

### 1.7 Diagnóstico eléctrico/SCCB OV3660 (P2-HW-DIAG-03)

| ID | Criterio | Estado |
|---|---|---|
| EDIAG-01 | Modelo de placa identificado | ⛔ PENDING |
| EDIAG-02 | FTDI identificado | ⚠️ PARTIAL |
| EDIAG-03 | Esquema de alimentación | ⛔ PENDING |
| EDIAG-04 | Puntos seguros de medición | ⛔ PENDING |
| EDIAG-05 | 5 V medido | ⛔ NOT TESTED |
| EDIAG-06 | 3V3 medido | ⛔ NOT TESTED |
| EDIAG-07 | SCCB comparado con referencia | ✅ PASS (config idéntica) |
| EDIAG-08 | Causa probable | ⛔ PENDING |
| EDIAG-09 | Prueba correctiva autorizada | ⛔ PENDING |
| EDIAG-10 | Init VGA comprobada | ❌ FAIL (`0x20002`) |

### 1.8 Recuperación, captura y entrenamiento (P2-RECOVERY-TRAIN)

| ID | Criterio | Estado |
|---|---|---|
| REC-01 | COM11/UART operativos | ✅ PASS |
| REC-02 | Configuración histórica comparada | ✅ PASS |
| REC-03 | Causa SCCB investigada | ✅ PASS (`0x380f` VTS, bus busy) |
| REC-04 | Recuperación software intentada con evidencia | ✅ PASS (cargada; resultado intermitente) |
| REC-05 | OV3660 inicializa en VGA | ✅ PASS (10/10 frames) |
| REC-06 | Frame JPEG completo | ✅ PASS (10/10; aviso OpenCV no bloqueante) |
| REC-07 | Interfaz de captura funcionando | ⚠️ PARTIAL (abrió; frames corruptos) |
| TR-01 | Dataset existente auditado | ✅ PASS (1 foto) |
| TR-02 | YuNet validado | ✅ PASS |
| TR-03 | Entrenamiento piloto ejecutado | ✅ PASS (1 imagen) |
| TR-04 | Modelo piloto preservado | ✅ PASS (ignorado por Git) |
| TR-05 | Captura guiada iniciada | ⚠️ PARTIAL (F01; 0 fotos) |
| TR-06 | 65 fotografías aceptadas | ⏳ 0/65 |
| TR-07 | Dataset train/validation/test | ⚠️ PARTIAL (solo train=1) |
| TR-08 | LBPH definitivo | ⛔ BLOCKED |
| TR-09 | Inferencia independiente | ⛔ BLOCKED |
| TR-10 | Informes y hashes | ⚠️ PARTIAL |

## 2. Procedimientos detallados

### CA-01 / CA-02 — Reconocimiento USB y puerto COM

1. Conectar la ESP32-CAM con su adaptador (sin pulsar botones).
2. Ejecutar:

   ```powershell
   .\scripts\detect_ports.ps1 -Probe
   ```

3. Registrar: puerto nuevo, VID/PID, chip puente, versión de controlador.
4. Comparar con el inventario previo (COM11/FTDI) para detectar el puerto **nuevo**.
5. Confirmar el modelo de placa con las fotos y el silkscreen.
6. **Si hay más de un candidato, detenerse** y pedir confirmación.

**PASS:** el puerto nuevo se asocia inequívocamente a la ESP32-CAM y la placa fue identificada.

### CA-03 — Compilación

1. `.\scripts\run_preflight.ps1` sin `FAIL`.
2. `.\scripts\compile_firmware.ps1 -Target esp32cam`.
3. Verificar código de salida 0 y `.bin` generado.
4. Guardar log completo y versión de core/placa.

**PASS:** compilación sin errores, artefacto y log archivados.

### CA-04 — Carga

1. Confirmar puerto, placa y firmware (el script lo exige).
2. Poner la placa en modo bootloader (IO0 a GND + reset) si el adaptador no tiene auto-reset.
3. `.\scripts\flash_firmware.ps1 -Target esp32cam -Port COMx`.
4. Abrir monitor serial y verificar arranque.

**PASS:** carga completa sin errores y arranque correcto.

### CA-05 / CA-06 — Cámara e imágenes

1. Monitor serial: `camera_status=OK`, sensor detectado.
2. `curl http://<ip>/capture -o evidence/camera/capture.jpg`.
3. Abrir `/stream` en el navegador durante ≥ 30 s.
4. Medir FPS y pérdida de frames.

**PASS:** imagen válida y stream estable.

### CA-07 / CA-08 / CA-09 — Detección y reconocimiento

1. Entrenar con ≥ 20 imágenes por sujeto, condiciones variadas.
2. Evaluar con un conjunto separado (no usado en entrenamiento).
3. Calcular matriz de confusión para umbrales candidatos.
4. Seleccionar el umbral y registrarlo en `config/threshold.json`.
5. Repetir con un rostro no autorizado.

**PASS:** el autorizado se reconoce con distancia ≤ umbral en la mayoría de las muestras y el no autorizado queda como `UNKNOWN` en todas las pruebas realizadas. Documentar la tasa exacta; no generalizar.

### CA-10 / CA-11 — Órdenes y respuesta física

1. Enviar `led=on` desde la UI.
2. Verificar el ACK JSON y la latencia.
3. Observar el LED físicamente (video/foto).
4. Repetir con `led=off`.
5. Si hay servo, verificar posición y alimentación externa.

**PASS:** el ACK coincide con el estado observado. Si no se observa el LED, el criterio es `FAIL`, no `PASS`.

### CA-12 — Interfaz

1. Abrir `http://127.0.0.1:8000`.
2. Verificar: vídeo, recuadro, identidad, confianza, conexión, última orden, ACK, indicadores, log.
3. Provocar un cambio (rostro → sin rostro) y medir la latencia de actualización (< 1 s).

**PASS:** todos los campos se actualizan con datos reales.

### CA-13 — Pérdida de comunicación

1. Ejecutar con un servidor simulado que deja de responder.
2. Verificar transición a `COMM_LOST` en ≤ 5 s.
3. Restaurar y verificar reconexión en ≤ 15 s.
4. Repetir desconectando la ESP32 de la alimentación.

**PASS:** transiciones registradas y UI coherente.

### CA-14 — Evidencia

1. Cada prueba genera un archivo con timestamp y hash.
2. `evidence/README.md` indexa las evidencias por CA.
3. `scripts/` permite reproducir cada prueba.

**PASS:** cualquier evaluador puede reconstruir la prueba desde el repositorio.

## 3. Pruebas automatizadas previstas

| Nivel | Archivo | Cubre |
|---|---|---|
| Unitario | `tests/unit/test_detector.py` | RF-04, CA-07 |
| Unitario | `tests/unit/test_recognizer.py` | RF-05, RF-06, CA-08/09 |
| Unitario | `tests/unit/test_threshold_policy.py` | RF-06, RF-07 |
| Unitario | `tests/unit/test_decision.py` | RF-07, RF-14 |
| Unitario | `tests/unit/test_twin_state.py` | RF-11, RF-13, RF-14 |
| Unitario | `tests/unit/test_watchdog.py` | RF-12, CA-13 |
| Integración | `tests/integration/test_camera_source.py` | RF-02/03, CA-06 |
| Integración | `tests/integration/test_device_client.py` | RF-08, RF-10, CA-10 |
| Integración | `tests/integration/test_api.py` | RF-10, CA-12 |
| Hardware | `tests/hardware/test_esp32cam_smoke.py` | CA-05/06/10/11 (requiere placa) |

## 4. Registro de ejecuciones

| Fecha | Prueba | Resultado | Evidencia | Nota |
|---|---|---|---|---|
| 2026-11-07 | Inventario de entorno | `PASS` | `evidence/environment/*` | Ver auditoría |
| 2026-11-07 | Detección de puertos | `PASS` (1 puerto) | `10_port_detection.*` | COM11 = FTDI |
| 2026-11-07 | Captura de arranque | `PASS` (log obtenido) | `evidence/firmware/COM11_boot_full_*.log` | ESP32 + PSRAM OK |
| 2026-11-07 | Identificación de chip | `PASS` | `esptool_chipid_*.log` | ESP32-D0WD-V3, MAC `20:50:0d:8d:0e:14` |
| 2026-11-07 | Identificación de flash | `PASS` | `esptool_flashid_*.log` | 4 MB, DIO 40 MHz |
| 2026-11-07 | Inicialización de cámara | `FAIL` | `COM11_boot_full_*.log` | `Detected camera not supported` (0x20004) |
| 2026-11-07 | Preflight | `BLOCKED` (2) / `WARN` (3) | `11_preflight.txt` | Falta arduino-cli y sketch |
| 2026-11-07 21:24 | Respaldo de flash 64 KB | `INCOMPLETE` | `evidence/environment/flash_backup/` | 13/64 bloques; dos desconexiones USB |
| 2026-11-07 21:25 | Desconexión del adaptador FTDI | `FAIL` (evento de hardware) | `HARDWARE_INVENTORY` §11 | COM11 desaparece del sistema |
| 2026-11-07 21:32 | Arranque tras reconectar | `PASS` (log obtenido) | `COM11_boot_after_reconnect_*.log` | Detecta OV3660; falla `0x20002` |
| 2026-11-07 21:34 | Segunda desconexión USB (5 s) | `FAIL` (evento de hardware) | `USB_DROPOUT_2026-11-07.md` | Se detiene el respaldo en 13/64 |
| 2026-11-07 21:36 | Tres capturas de arranque | `NOT EXECUTED` | `RECOVERY_REPORT_2026-11-07.md` | `spawn UNKNOWN`; sin archivos |
| 2026-11-07 22:00 | Auditoría pasiva de bloques | `PASS` | `PRE_RESUME_AUDIT_2026-11-07.md` | 13/13 hashes, offsets OK |
| 2026-11-07 22:00 | Auditoría del script | `FAIL` | `PRE_RESUME_AUDIT_2026-11-07.md` §3 | D1–D7; no se modifica |
| 2026-11-07 22:00 | Arduino IDE | `NOT FOUND` | `PRE_RESUME_AUDIT_2026-11-07.md` §6 | Búsqueda inicial; corregido a las 22:10 |
| 2026-11-07 22:10 | Arduino IDE localizada | `PASS` | `ARDUINO_IDE_AUDIT_2026-11-07.md` | Store 1.8.57.0 / IDE 1.8.19 |
| 2026-11-07 22:13 | Configuración IDE | `PASS` | `arduino_ide_compile_success_2026-11-07.png` | 4 MB, DIO, 40 MHz, PSRAM, Huge APP, 115200, COM11 |
| 2026-11-07 22:13 | Compilación IDE | `PASS` | `arduino_ide_build_2026-11-07/` | “Compilado”, 372 749 bytes (11 %) |
| 2026-11-07 22:13 | Upload/Monitor/Erase/Burn | `NOT EXECUTED` | Sin procesos esptool/avrdude | La placa no se tocó |
| 2026-11-07 22:43 | E1 lectura real | `PARTIAL` (30/64) | `FLASH_BACKUP_VERIFICATION.md` | 29 verificados; bloque 30 sin hash; sin final |
| 2026-11-08 | SelfTest script v2 | `PASS` (7/7) | `logs/backup_safe_v2_selftest_*.log` | 64 bloques ficticios |
| 2026-11-08 | DryRun v2 | `PASS` (13/64) | `logs/backup_safe_v2_dryrun_*.log` | 51 faltantes; no ensambla |
| 2026-11-08 | Compilación sketch seguro | `PASS` | `COMPILE_DIAG_SAFE_2026-11-08.md` | 373 121 bytes (11 %) |
| 2026-11-08 | Respaldo 64/64 | `PASS` | `FLASH_BACKUP_VERIFICATION.md` | 4 194 304 bytes; SHA-256 `254D91B5…61ADA` |
| 2026-11-08 | Frame de cámara | `PASS` | `camera_vga_test_2026-11-08_074719.jpg` | 640×480; 13 060 bytes; OpenCV |
| 2026-11-08 | Foto del usuario | `PASS` | `face_capture_2026-11-08_074743.jpg` | 640×480; 13 463 bytes; OpenCV |
