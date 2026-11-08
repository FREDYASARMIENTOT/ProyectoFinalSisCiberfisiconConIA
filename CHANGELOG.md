# Changelog

Todas las fechas en America/Bogota (UTC−05:00). Formato basado en [Keep a Changelog](https://keepachangelog.com/es/1.1.0/) y versionado semántico.

## [0.5.0] — 2026-11-08

### Arduino IDE

- `esp32cam_capture_ctrl` compilado desde la IDE: 373 269 bytes (11 %), globales 34 100 (10 %).
- Configuración verificada: PSRAM Enabled, 4 MB, DIO, 40 MHz, Huge APP, Erase Disabled, COM11.
- Binario exportado: 373 424 bytes, SHA `B707…9433`.
- **Upload no ejecutado**: la IDE escribiría bootloader/particiones; se requiere escritura app-only auxiliar.

### Calidad de captura

- 5 fotos aceptadas por pose (65 objetivo).
- Carpeta `rechazadas/`; split `train/validation/test`.
- Métricas nuevas: exposición (pixeles oscuros/saturados), centrado, landmarks ojos/nariz/boca.
- Mensajes de corrección (“Acércate”, “Centra el rostro”, “Desenfocada”, etc.).
- Teclas `p` pausa, `v` revisión, `f` finalizar; originales intactos.
- Metadata migrada a 19 columnas (`pose_angle`, `quality_details`, `landmarks_visible`).

### Pendiente

- Autorizar la escritura app-only del firmware P/C.
- Sesión completa de 13 poses × 5 y dataset definitivo.
- LBPH **no entrenado**.

---

## [0.4.0] — 2026-11-08

### Añadido

- `src/captura_facial.py`: captura guiada, 13 poses, previsualización y metadatos.
- `src/detector_rostros.py`: YuNet + calidad (luz, nitidez, tamaño, duplicados).
- `src/preparar_dataset.py`: recorte, gris, 200×200 y split por sesión+pose.
- `src/entrenar_lbph.py`: LBPH protegido por `--confirm` (no ejecutado).
- `firmware/esp32cam_capture_ctrl/`: comandos `P`/`C`/`S`, compilado y **no flasheado**.
- Estructura `Fotografias/`, `modelos/lbph/` y reglas de privacidad en `.gitignore`.

### Verificado

- Piloto F01: 1 foto real aceptada, 14 816 bytes, 640×480; recorte 200×200 y fila CSV.
- Detector YuNet sobre la foto real: 1 rostro.
- Preparación piloto: 1 imagen 200×200.
- LBPH bloqueado sin `--confirm`.

### Pendiente

- Autorizar flasheo de `esp32cam_capture_ctrl` (SHA `A949…1F9A`).
- Sesión completa de 13 poses y 40–60 fotos.
- Dataset definitivo y, solo después, entrenamiento LBPH.

---

## [0.3.0] — 2026-11-08

### Logrado

- **Respaldo completo:** 64/64 bloques, 4 194 304 bytes, SHA-256 `254D91B54D4777A8147B4E1D94DD83B6A319C954AC34587B7998CC711EB61ADA`.
- **Cámara VGA validada:** OV3660 inicializa (`ESP_OK`, PID `0x3660`) y entrega frames **640×480**.
- **Evidencia real:** `camera_vga_test_2026-11-08_074719.jpg` y `face_capture_2026-11-08_074743.jpg`, ambas verificadas con OpenCV.
- **Fase 1 COMPLETA (VGA)** con limitaciones documentadas (UXGA no retested; modelo comercial no confirmado).

### Cambiado

- Se cargó **solo la app de prueba** en `0x10000`; bootloader/particiones sin cambios.
- App original preservada en `original_app0_2026-11-07.bin`.
- `capture_serial_jpeg.py` admite `--reset`.

### Sistema

- Gateway Hermes detenido; lanzador de inicio neutralizado. La tarea `Hermes_Gateway` sigue registrada por falta de permisos de administrador, pero ya no arranca el gateway.

---

## [0.2.2] — 2026-11-08

### Cambiado

- **ADR D-035:** la validación funcional de la cámara es la prioridad de la Fase 1; el respaldo parcial de flash queda **preservado y diferido**.
- E1 no se continúa; 30 bloques preservados, 29 verificados y el bloque 30 sin hash.

### Añadido

- `firmware/esp32cam_vga_min/esp32cam_vga_min.ino` — plantilla VGA (640×480), sin Wi-Fi/SD/servo/LED, con `PIN_MAP_CONFIRMED=0` y `#error` hasta confirmar pinout.
- `scripts/capture_serial_jpeg.py` — capturador Serial del protocolo `JPEG_BEGIN`/`JPEG_END`, con verificación OpenCV.
- `evidence/firmware/CAMERA_HARDWARE_DIAGNOSIS_2026-11-08.md`.
- Prueba offline del capturador con JPEG sintético 640×480 (no es evidencia de cámara).

### Pendiente

- Fotos de la placa para confirmar pinout.
- Compilar/cargar el firmware mínimo y obtener un frame VGA real.
- Foto del usuario, solo después de un frame válido.

---

## [0.2.1] — 2026-11-08

### Ejecutado

- E1 de lectura de flash autorizada con `backup_flash_safe_v2.ps1 -Resume -DoubleRead`.
- MAC `20:50:0D:8D:0E:14` confirmada.
- Bloques 1–13 reutilizados; bloques 14–29 leídos con doble lectura.
- **E1 detenido en el bloque 30 (`0x1D0000`)** por fallo de la segunda lectura.

### Estado

- 30/64 archivos (1 966 080 bytes); **29 verificados**; bloque 30 **sin hash**.
- 34 bloques faltantes (0x1E0000–0x3FFFFF).
- Sin archivo final de 4 MB ni SHA-256 final.
- **Ninguna escritura en flash.**
- E2/cámara **no ejecutado**: sin 64/64 ni pinout confirmado; **no se capturó fotografía**.

---

## [0.2.0] — 2026-11-08

### Añadido

- `scripts/backup_flash_safe_v2.ps1` con `-DryRun`, `-Resume`, `-SelfTest`, `-DoubleRead`, SHA-256 por bloque, comprobación de MAC, protección de archivos y ensamblado condicionado a 64/64.
- SelfTest con 64 bloques ficticios: **7/7 PASS**.
- DryRun real: **13/64** bloques, 51 faltantes, sin ensamblar (exit 2).
- `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino` (sin Wi-Fi/SD/LEDs/servo; VGA → SVGA → UXGA; PID si init OK).
- Compilación del sketch seguro: **373 121 bytes (11 %)**, no flasheado.
- Evidencias: `OFFLINE_AUDIT_2026-11-08.md`, `BACKUP_SCRIPT_AUDIT_2026-11-08.md`, `CAMERA_DIAGNOSTIC_PLAN_2026-11-08.md`.

### Cambiado

- Documentación de respaldo/cámara/IDE actualizada.
- Configuración de Arduino IDE registrada: ESP32 Dev Module, 4 MB, DIO, 40 MHz, PSRAM, Huge APP, 115200, COM11.

### Pendiente

- Respaldo 64/64 y SHA-256 final.
- Un frame válido de cámara (VGA/SVGA/UXGA).
- Autorización para ejecutar el respaldo real y/o flashear el sketch de diagnóstico.

---

## [0.1.0] — 2026-11-07

### Añadido

- Estructura completa del repositorio (`spec/`, `firmware/`, `python/`, `tests/`, `scripts/`, `evidence/`, `docs/`, `references/`, `config/`, `tools/`).
- Auditoría inicial del entorno: `evidence/environment/INITIAL_ENVIRONMENT_AUDIT.md`.
- Scripts PowerShell reproducibles:
  - `scripts/inventory.ps1` — inventario de sistema, herramientas, USB, COM, drivers, Python y red.
  - `scripts/detect_ports.ps1` — detección y clasificación de puertos COM/puentes USB-UART, con `-Probe` y `-RequireSingle`.
  - `scripts/run_preflight.ps1` — verificación previa con estados PASS/WARN/FAIL/BLOCKED.
- Especificaciones SDD v0.1: brief, requisitos, arquitectura, inventario de hardware, criterios de aceptación, decisiones, plan, matriz de trazabilidad y riesgos.
- `README.md`, `CHANGELOG.md`, `.gitignore`, `requirements.txt`, `requirements-tools.txt`.
- Materiales aportados preservados en `references/` sin alteración.

### Hallazgos

- **ESP32-CAM detectada** en `COM11` (FTDI FT232R con auto-reset): **ESP32-D0WD-V3 rev 3.1**, 4 MB flash, PSRAM OK, MAC `20:50:0d:8d:0e:14`.
- El firmware instalado (ESP-IDF v4.1) arranca y **detecta un sensor OV3660**; falla al configurar 1600×1200 con `0x20002` por escrituras SCCB (`0x5825`, `0x3802`). Antes de reconectar reportaba `0x20004` (sensor no detectado).
- **Respaldo de flash en 13/64 bloques** (0x000000–0x0CFFFF, 832 KB). Dos desconexiones USB (21:25 y 21:34); se detuvo y se documentó. No se ha escrito en la flash.
- **Arduino CLI 1.5.1** instalado de forma portátil en `tools/arduino-cli/`; core ESP32 3.3.12 reconocido.
- **Entorno Python** creado en `.venv` con `opencv-contrib-python` 5.0.0.93, numpy, pyserial, fastapi, uvicorn, requests y pytest.
- **Sketch de diagnóstico** `firmware/esp32cam_diag/` compilado (372 525 bytes, 11 %); **no flasheado**.
- **Código del docente** transcrito en `references/teacher_code/` (2 sketches Arduino + 2 scripts Python) y analizado.
- Guía/rúbrica docente: la página de e-Aulas requiere login; no se dispone de la rúbrica. Fotos de la placa no accesibles para el agente.
- Wi-Fi del PC sin conexión; Ethernet en `192.168.1.36/24` (verificar antes de usar).

### Pendiente

- Aprobación del diagnóstico e información faltante (guía, fotos, estado de la cinta de cámara).
- Diagnóstico físico de la cámara (`0x20004`): reseatar la cinta FFC y, si persiste, leer el PID del sensor.
- Respaldo completo de la flash por bloques de 64 KB (las lecturas mayores fallan).
- Instalación de `arduino-cli` portátil y de las dependencias Python en `.venv`.
- Implementación de firmware, pipeline Python, UI y pruebas.
