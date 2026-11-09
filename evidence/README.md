# Evidence — Índice de evidencias

Regla: **ninguna afirmación `PASS` sin archivo de evidencia**. Cada evidencia incluye fecha, comando ejecutado y resultado.

## Estructura

| Carpeta | Contenido |
|---|---|
| `environment/` | Inventario, puertos, drivers, preflight, auditoría inicial |
| `compilation/` | Logs de compilación y artefactos `.bin` |
| `firmware/` | Logs de carga y arranque serial |
| `camera/` | Capturas JPEG y métricas de streaming |
| `acceptance/` | Evidencias CA-01…CA-14 |

## Índice actual

### Entorno (2026-11-07)

| Archivo | Qué demuestra |
|---|---|
| `environment/INITIAL_ENVIRONMENT_AUDIT.md` | Auditoría completa de la fase 0–1 |
| `environment/00_system.txt` | SO, CPU, RAM, PowerShell |
| `environment/01_tools.txt` | Herramientas CLI disponibles/faltantes |
| `environment/02_serial_ports.txt` | Puertos serie y PnP |
| `environment/03_usb_devices.txt` | Dispositivos USB presentes |
| `environment/04_serial_drivers.txt` | Drivers USB-UART instalados |
| `environment/05_arduino_toolchain.txt` | Arduino15 y core ESP32 3.3.12 |
| `environment/06_python_env.txt` | Paquetes Python |
| `environment/07_network.txt` | Red e IPv4 |
| `environment/08_disks.txt` | Espacio en disco |
| `environment/09_summary.txt` / `.json` | Resumen legible por máquina |
| `environment/10_port_detection.txt` / `.json` | Detección de COM11 (FTDI) |
| `environment/11_preflight.txt` | Preflight (PASS/WARN/BLOCKED) |
| `environment/USB_DROPOUT_2026-11-07.md` | Dos desconexiones USB y estado del respaldo (13/64) |
| `environment/RECOVERY_REPORT_2026-11-07.md` | Auditoría de recuperación tras el cierre de DSH |
| `environment/PRE_RESUME_AUDIT_2026-11-07.md` | Auditoría pasiva de bloques, script, COM11 y herramientas (22:00) |
| `environment/ARDUINO_IDE_AUDIT_2026-11-07.md` | Auditoría de Arduino IDE 1.8.19 y sesión de compilación supervisada |
| `environment/OFFLINE_AUDIT_2026-11-08.md` | Auditoría offline, estado del respaldo y trazabilidad |
| `environment/BACKUP_SCRIPT_AUDIT_2026-11-08.md` | Defectos D1–D7 y correcciones del script v2 + SelfTest |
| `environment/PHASE1_AUDIT_2026-11-08.md` | Auditoría SDD de cierre de Fase 1 y contradicciones corregidas |
| `environment/BACKUP_READINESS_2026-11-08.md` | Checklist del script v2 y procedimiento E1 |
| `environment/FLASH_BACKUP_VERIFICATION.md` | Respaldo completo: 64/64, 4 MB, SHA-256 y salvedad NVS |
| `environment/PHASE1_FINAL_REPORT.md` | Informe final: Fase 1 COMPLETA (VGA) |
| `environment/backup_real_2026-11-08_complete.log` | Log de la sesión que completó 64/64 |
| `environment/backup_real_2026-11-07_partial.log` | Log real de E1 detenido en bloque 30 |
| `environment/backup_real_2026-11-08_partial2.log` | Log del intento detenido en bloque 63 |
| `environment/backup_real_2026-11-08_partial3.log` | Log del intento detenido en bloque 64 |
| `environment/hermes/HERMES_GATEWAY_DISABLE_2026-11-08.md` | Desactivación del gateway Hermes |
| `environment/backup_selftest_2026-11-08_run2.log` | SelfTest 7/7 más reciente |
| `environment/backup_dryrun_2026-11-08_run2.log` | DryRun 13/64 más reciente |
| `environment/flash_backup/` | Bloques de 64 KB, manifiesto, sesión y (cuando complete) el binario de 4 MB |
| `environment/pdf_pages/` | Render del PDF de Tao et al. para inspección |

### Firmware / hardware (2026-11-07)

| Archivo | Qué demuestra |
|---|---|
| `firmware/COM11_boot_full_2026-11-07.log` | Arranque completo: ESP-IDF 4.1, 4 MB, PSRAM OK, particiones |
| `firmware/COM11_boot_after_reconnect_2026-11-07.log` | Arranque tras reconectar: detecta **OV3660**, falla `0x20002` al configurar 1600×1200 |
| `firmware/COM11_boot_2026-11-07.log` / `.raw` | Primeras capturas del log |
| `firmware/esptool_chipid_2026-11-07.log` | ESP32-D0WD-V3 rev 3.1, MAC |
| `firmware/esptool_flashid_2026-11-07.log` | Flash 4 MB, DIO 40 MHz |
| `firmware/esptool_readflash_*.log` | Intentos de respaldo (fallidos por límite de lectura) |
| `firmware/chunk_5A000.bin` | Prueba de lectura estable de 64 KB |
| `firmware/COM11_camera_error.txt` | (por crear) análisis del error `0x20004` |
| `firmware/CAMERA_DIAGNOSTIC_PLAN_2026-11-08.md` | Plan de pruebas PID/VGA/SVGA/UXGA e hipótesis |
| `firmware/CAMERA_DIAG_READINESS_2026-11-08.md` | Checklist del sketch seguro y procedimiento E2 |
| `firmware/CAMERA_HARDWARE_DIAGNOSIS_2026-11-08.md` | Diagnóstico de `0x20002`/SCCB e hipótesis |
| `firmware/esp32cam_vga_min/` | Firmware mínimo VGA (plantilla base; build de prueba en `build/`) |
| `camera/CAMERA_CAPTURE_REPORT.md` | Captura VGA y foto del usuario: PASS |
| `camera/camera_vga_test_2026-11-08_074719.jpg` | Frame VGA real 640×480 (13 060 bytes) |
| `camera/face_capture_2026-11-08_074743.jpg` | Fotografía real del usuario 640×480 (13 463 bytes) |
| `camera/camera_vga_init_2026-11-08.log` | Log limpio de init/PID/frame |
| `camera/camera_vga_boot_2026-11-08.log` | Log crudo del arranque VGA |
| `facial_dataset/PHASE2_READINESS_2026-11-08.md` | Infraestructura Fase 2, piloto y firmware |
| `facial_dataset/pilot_distribution.json` | Distribución del piloto (1 imagen) |
| `firmware/CAMERA_INIT_INTERMITTENT_2026-11-08.md` | Fallo I2C/SCCB intermitente y pasos físicos |
| `firmware/USB_NOT_ENUMERATED_2026-11-08.md` | Sin COM/FTDI: cable/adaptador/puerto |
| `environment/USB_RECOVERY_2026-11-08.md` | USB/FTDI recuperado (COM11); cámara aún falla |
| `firmware/OV3660_HARDWARE_STABILIZATION_REPORT.md` | Auditoría y procedimiento de estabilización OV3660 |
| `firmware/OV3660_ELECTRICAL_DIAGNOSTIC_REPORT.md` | Análisis `0x380f`/VTS, configuración y plan eléctrico |
| `facial_dataset/LBPH_PILOT_REPORT.md` | Entrenamiento piloto LBPH con 1 imagen; sin validación |
| `facial_dataset/lbph_pilot_report.json` | Parámetros, hash y limitaciones del piloto |
| `compilation/COMPILE_RECOVERY_IDE_2026-11-08.md` | Compilación IDE de recuperación SCCB/PWDN |
| `compilation/esp32cam_capture_recovery_2026-11-08.bin` | Binario app-only cargado y verificado |
| `firmware/OV3660_RECOVERY_TEST_2026-11-08.log` | 1.er boot: `ESP_OK`, PID, JPEG 16 928 B |
| `firmware/OV3660_RECOVERY_INTERMITTENT_2026-11-08.md` | Recuperación intermitente; 2.º boot falló |
| `firmware/OV3660_10FRAME_VALIDATION_2026-11-08.json` | 10/10 frames, 640×480, mutex |
| `facial_dataset/CAPTURE_RECOVERY_10FRAME_2026-11-08.md` | Concurrencia, parser, 10 frames y decisión NO COMPRAR |
| `firmware/OV3660_STABILIZATION_TEST_2026-11-08.log` | Prueba única: `0x20002` en VTS |
| `firmware/COM11_capture_ctrl_boot_success_2026-11-08.log` | Arranque con READY/PID/frame |
| `network/WIFI_AUDIT_2026-11-08.md` | Auditoría P3: COM11, red, herramientas y bloqueos |
| `compilation/COMPILE_CAPTURE_CTRL_IDE_2026-11-08.md` | Compilación IDE y limitación de Upload |
| `compilation/arduino_ide_tools_capture_ctrl_2026-11-08.png` | Configuración IDE (PSRAM/COM11/Erase) |
| `compilation/arduino_ide_compile_capture_ctrl_2026-11-08.png` | Resultado “Compilado” |
| `../models/face_detection_yunet_2023mar.onnx` | Detector YuNet local (232 589 bytes) |

### Compilación en Arduino IDE (2026-11-07 22:13)

| Archivo | Qué demuestra |
|---|---|
| `compilation/arduino_ide_build_2026-11-07/` | `.bin`, bootloader, particiones y `build.options.json` de la IDE |
| `compilation/arduino_ide_compile_success_2026-11-07.png` | “Compilado” + barra de configuración de la IDE |
| `compilation/arduino_ide_config_ok_2026-11-07.png` | Configuración antes de compilar |
| `compilation/arduino_ide_tools_menu_2026-11-07.png` | Menú Herramientas de la IDE |
| `compilation/arduino_ide_port_com11b_2026-11-07.png` | Puerto COM11 seleccionado |
| `compilation/COMPILE_DIAG_2026-11-07.md` | Compilación previa con Arduino CLI |
| `compilation/COMPILE_DIAG_SAFE_2026-11-08.md` | Compilación del sketch seguro de cámara |
| `compilation/esp32cam_diag_safe_2026-11-08.bin` | Binario del sketch seguro (no flasheado) |

## Convención de nombres

```
CA-07_deteccion_2026-11-07T2100.png
compile_esp32cam_2026-11-07T2130.log
flash_esp32cam_COM5_2026-11-07T2140.log
```

## Reglas

1. No se editan evidencias; se añaden nuevas con timestamp.
2. Los resultados `BLOCKED` se registran con su causa.
3. No se simulan pruebas físicas.
4. Las capturas con rostros son datos personales: no se publican fuera del repositorio local.

## Integridad

`evidence/MANIFEST.sha256` contiene el SHA-256 de cada evidencia. Verificar con:

```powershell
Get-Content evidence\MANIFEST.sha256 | ForEach-Object {
    $h, $p = $_ -split '  ', 2
    $actual = (Get-FileHash (Join-Path $PWD $p) -Algorithm SHA256).Hash
    "{0}  {1}" -f $(if ($actual -eq $h) { 'OK ' } else { 'BAD' }), $p
}
```
