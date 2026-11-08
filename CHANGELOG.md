# Changelog

Todas las fechas en America/Bogota (UTC−05:00). Formato basado en [Keep a Changelog](https://keepachangelog.com/es/1.1.0/) y versionado semántico.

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
- El firmware instalado (ESP-IDF v4.1) arranca, detecta PSRAM y **falla al inicializar la cámara**: `camera_probe(): Detected camera not supported` (`0x20004`).
- `arduino-cli` no está en `PATH`, pero el núcleo ESP32 **3.3.12** sí está instalado en Arduino15.
- Python 3.14 con OpenCV contrib 5.0.0.93 (`cv2.face` disponible) y dependencias de visión.
- Wi-Fi del PC sin conexión; Ethernet en `192.168.1.36/24`.
- Guía docente y fotografías de los dispositivos **no localizadas**.
- Respaldo de la flash original iniciado (lectura de 4 MB) antes de cualquier escritura.

### Pendiente

- Aprobación del diagnóstico e información faltante (guía, fotos, estado de la cinta de cámara).
- Diagnóstico físico de la cámara (`0x20004`): reseatar la cinta FFC y, si persiste, leer el PID del sensor.
- Respaldo completo de la flash por bloques de 64 KB (las lecturas mayores fallan).
- Instalación de `arduino-cli` portátil y de las dependencias Python en `.venv`.
- Implementación de firmware, pipeline Python, UI y pruebas.
