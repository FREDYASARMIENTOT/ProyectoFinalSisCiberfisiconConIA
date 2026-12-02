# Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM

Prototipo académico de sistema ciberfísico: **ESP32-CAM → Wi-Fi → Python/OpenCV → decisión → actuación física → gemelo digital en la web**.

| Campo | Valor |
|---|---|
| Asignatura | Sistemas Ciberfísicos — Maestría en Ingeniería, Ciencia y Tecnología, Universidad del Rosario |
| Autor | Fredy Alejandro Sarmiento Torres |
| Repositorio | <https://github.com/FREDYASARMIENTOT/ProyectoFinalSisCiberfisiconConIA> |
| Estado | **Fase 0–1 (diagnóstico)** · recuperación **NO validada** · Fase 2–4 en curso |
| Documento de auditoría | [`evidence/environment/INITIAL_ENVIRONMENT_AUDIT.md`](evidence/environment/INITIAL_ENVIRONMENT_AUDIT.md) |

> 📄 **Documento final de entrega:** [`docs/ENTREGA_FINAL_ESP32CAM_2026-12-02.docx`](docs/ENTREGA_FINAL_ESP32CAM_2026-12-02.docx)
> (versión en pantalla: [`docs/ENTREGA_FINAL_ESP32CAM_2026-12-02.md`](docs/ENTREGA_FINAL_ESP32CAM_2026-12-02.md)).
> Incluye estado real del hardware, correcciones aplicadas, compilación del firmware,
> pruebas ejecutadas y 8 figuras de evidencia.

> ✅ **Estado del hardware (2026-11-08):** la ESP32-CAM está en `COM11` (FTDI FT232R), identificada como **ESP32-D0WD-V3 rev 3.1**, 4 MB flash, PSRAM OK, MAC `20:50:0d:8d:0e:14`. **Fase 1 COMPLETA (VGA):** respaldo **64/64** (4 194 304 bytes, SHA-256 `254D91B5…61ADA`); OV3660 inicializa con `ESP_OK` y entrega frames **640×480**; se capturaron un frame de prueba y una foto del usuario. El firmware original fallaba en **UXGA 1600×1200** (`0x20002`), no en VGA. Se cargó **solo la app de prueba** en `0x10000`; la app original está respaldada. Limitaciones: UXGA no retested y modelo comercial no confirmado. Ver [`evidence/environment/PHASE1_FINAL_REPORT.md`](evidence/environment/PHASE1_FINAL_REPORT.md) y [`evidence/camera/CAMERA_CAPTURE_REPORT.md`](evidence/camera/CAMERA_CAPTURE_REPORT.md).

> 🟢 **Fase 2 (captura facial) — COMPLETA + inferencia en vivo (2026-11-11):** dataset de **86 fotos aceptadas**, 13 poses, split **56/15/15** sin fuga; **LBPH entrenado** (`modelos/lbph/modelo_lbph.yml`, SHA `B043DDEF…68DD0`, 15/15 en test). **Inferencia en vivo funcionando por COM11**: veredicto `conocido`, **21–24 ms** de latencia, 0 errores en 16 frames. El umbral se **recalibró de 75 a 106** con 60 frames reales: el 75 se había fijado solo con el test offline, de las mismas sesiones de entrenamiento, y daba **0/30 en vivo**. Ver [`evidence/facial_dataset/INFERENCIA_LIVE_2026-11-11.md`](evidence/facial_dataset/INFERENCIA_LIVE_2026-11-11.md). ⚠️ **El rechazo de desconocidos NO está medido** (no hay datos de otras personas).

---

## 1. Qué hace el sistema

```
ESP32-CAM ──MJPEG/HTTP──▶ Python (Haar + LBPH) ──decisión──▶ HTTP JSON ──▶ ESP32-CAM
    ▲                                                                        │
    └──────────────────────── telemetría / ACK ◀─────────────────────────────┘
                                    │
                              Gemelo digital + UI web
```

- **Captura**: ESP32-CAM con sensor detectado **OV3660** (pendiente de confirmar PID/modelo).
- **Detección**: Haar Cascade en el PC.
- **Reconocimiento**: LBPH con umbral explícito (`AUTHORIZED` / `UNKNOWN`).
- **Actuación**: **LEDs** con ACK físico; **servo descartado en v1**.
- **Gemelo digital**: estado esperado vs. confirmado, latencia, eventos.
- **Tolerancia a fallos**: watchdog, reconexión y registro.

## 2. Estructura

```text
├── spec/            # SDD: brief, requisitos, arquitectura, riesgos, trazabilidad
├── firmware/        # esp32cam/ y esp32_devkit_aux/
├── python/          # camera, vision, recognition, communication, twin, app
├── models/          # modelo LBPH entrenado (datos autorizados)
├── tests/           # unit/, integration/, hardware/
├── scripts/         # inventory, detect_ports, run_preflight, compile, flash, monitor
├── evidence/        # environment/, compilation/, firmware/, camera/, acceptance/
├── references/      # material original del docente/estudiante (sin alterar)
├── docs/            # instalación, guía de usuario, troubleshooting, sustentación
├── config/          # configuración y ejemplos de secretos
└── tools/           # arduino-cli portable (no versionado)
```

## 3. Inicio rápido

```powershell
# 1) Inventario y diagnóstico (ya ejecutados; reproducibles)
.\scripts\inventory.ps1
.\scripts\detect_ports.ps1 -Probe
.\scripts\run_preflight.ps1

# 2) Entorno Python
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3) Firmware (scripts previstos para la fase 5/7; aún no creados)
# .\scripts\compile_firmware.ps1 -Target esp32cam
# .\scripts\flash_firmware.ps1   -Target esp32cam -Port COMx -ConfirmBoard

# 4) Aplicación (fase 5)
# .\.venv\Scripts\python.exe -m python.app.main
```

> `COMx` se sustituye por el puerto **realmente detectado** (`COM11` en la auditoría del 2026-11-07, pero puede cambiar). No hay valor por defecto. Los scripts de compilación/carga se crearán y probarán en las fases 5–7.

## 4. Documentación

| Documento | Contenido |
|---|---|
| [`spec/PROJECT_BRIEF.md`](spec/PROJECT_BRIEF.md) | Problema, objetivos, alcance |
| [`spec/REQUIREMENTS.md`](spec/REQUIREMENTS.md) | RF/NFR verificables |
| [`spec/ARCHITECTURE.md`](spec/ARCHITECTURE.md) | Componentes, protocolo, estados |
| [`spec/HARDWARE_INVENTORY.md`](spec/HARDWARE_INVENTORY.md) | Hardware real y brechas |
| [`spec/ACCEPTANCE_TESTS.md`](spec/ACCEPTANCE_TESTS.md) | CA-01…CA-14 |
| [`spec/DECISIONS.md`](spec/DECISIONS.md) | ADR |
| [`spec/IMPLEMENTATION_PLAN.md`](spec/IMPLEMENTATION_PLAN.md) | Fases 0–9 |
| [`spec/TRACEABILITY_MATRIX.md`](spec/TRACEABILITY_MATRIX.md) | Requisito → prueba → evidencia |
| [`spec/RISKS.md`](spec/RISKS.md) | Registro de riesgos |

## 5. Seguridad y privacidad

- Uso exclusivamente académico; **no** es autenticación biométrica de alta seguridad.
- Sin credenciales en el repositorio (`config/secrets.h` y `.env` están ignorados).
- Sin exposición a Internet: solo LAN local.
- El dataset facial se almacena localmente y no se versiona.
- Un rostro no reconocido produce una respuesta segura (`UNKNOWN`).

## 6. Evidencias

Cada fase deja evidencia verificable en [`evidence/`](evidence/). Ver el índice en [`evidence/README.md`](evidence/README.md).

## 7. Limitaciones conocidas

- LBPH es sensible a iluminación, pose y oclusión.
- La ESP32-CAM clásica no tiene USB nativo: requiere adaptador y modo bootloader.
- El servo no debe alimentarse desde el regulador de 3.3 V.
- La guía docente no está disponible todavía; hay requisitos marcados `PENDIENTE DE CONTRASTE`.
