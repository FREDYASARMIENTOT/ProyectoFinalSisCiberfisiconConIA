# IMPLEMENTATION PLAN — Plan de implementación incremental

| Campo | Valor |
|---|---|
| Versión | 0.1 |
| Fecha | 2026-11-07 |
| Estado global | Fase 0–1 (diagnóstico) completada · **recuperación Fase 1 NO validada** · Fase 2–4 en curso |
| Estrategia | Incremental, con evidencia por fase y compuerta de seguridad antes de flashear |

---

## 1. Estado de fases

| Fase | Nombre | Estado | Evidencia | Salida |
|---|---|---|---|---|
| 0 | Reconocimiento del entorno | ✅ Completada | `evidence/environment/*` | Auditoría inicial |
| 1 | Inventario hardware/software | ✅ Completada | `INITIAL_ENVIRONMENT_AUDIT.md`, `HARDWARE_INVENTORY.md` | Inventario y brechas |
| 2 | Extracción de requisitos | 🟡 En curso | `REQUIREMENTS.md` | RF/NFR con estado |
| 3 | Especificación funcional/técnica | 🟡 En curso | `PROJECT_BRIEF.md`, `ARCHITECTURE.md`, `DECISIONS.md` | Línea base SDD |
| 4 | Arquitectura y diseño | 🟡 En curso | `ARCHITECTURE.md` (protocolo, estados, twin) | Diseño revisable |
| 5 | Implementación incremental | ⬜ Pendiente | — | Código y firmware |
| 6 | Compilación y pruebas | ⬜ Pendiente | — | Artefactos y tests |
| 7 | Carga controlada | ⬜ Bloqueada | — | Evidencia de flash |
| 8 | Pruebas físicas y validación | ⬜ Bloqueada | — | CA-01…CA-14 |
| 9 | Documentación y entrega | ⬜ Pendiente | — | Informe y sustentación |

Leyenda: ✅ completada · 🟡 en curso · ⬜ pendiente · ⛔ bloqueada.

> **Fase 1 del encargo de recuperación (2026-11-08):** **prioridad cámara**. El respaldo E1 quedó en 30/64 (29 verificados, bloque 30 sin hash) y se **difiere** (ADR D-035). Faltan fotos para confirmar el pinout y un frame VGA real. El sketch mínimo VGA está preparado como plantilla bloqueada.

---

## 2. Plan por fases

### Fase 0 — Reconocimiento del entorno ✅

**Objetivo:** conocer el equipo, la red, las herramientas y los materiales.
**Hecho:** inventario (`scripts/inventory.ps1`), detección de puertos (`detect_ports.ps1`), preflight (`run_preflight.ps1`), auditoría inicial.
**Salida:** `evidence/environment/INITIAL_ENVIRONMENT_AUDIT.md`.

### Fase 1 — Inventario de hardware y software (diagnóstico) ✅

**Objetivo:** identificar dispositivos, puertos, drivers y brechas.
**Hallazgo:** ESP32-CAM en COM11 (FTDI FT232R), identificada como ESP32-D0WD-V3 rev 3.1 (4 MB, PSRAM OK); la cámara falla primero con `0x20004` y, tras reconectar, detecta OV3660 con `0x20002`; drivers CH34x/FTDI presentes; core ESP32 3.3.12 instalado; arduino-cli ausente en PATH.
**Salida:** `spec/HARDWARE_INVENTORY.md`.

### Fase 1 de recuperación (SDD-P1) — ⛔ NO validada

| ID | Criterio | Estado |
|---|---|---|
| P1-01 | Inventario de hardware | ⚠️ PARTIAL (modelo/pinout sin confirmar) |
| P1-02 | Respaldo 64/64 | ⛔ BLOCKED (30/64; **diferido**) |
| P1-03 | Integridad 4 MB + SHA-256 | ⛔ BLOCKED (**diferido**) |
| P1-04 | Recuperabilidad | ⚠️ PARTIAL (procedimiento documentado, no probado) |
| P1-05 | Diagnóstico de cámara | ✅ PASS (OV3660/0x20002) |
| P1-06 | Frame VGA válido | ⏳ NOT TESTED |
| P1-07 | Estabilidad | ⛔ BLOCKED (E1 se detuvo en bloque 30) |
| P1-08 | Trazabilidad | ⚠️ PARTIAL |
| P1-09 | Seguridad | ✅ PASS |

### Criterios de cámara (prioridad)

| ID | Criterio | Estado |
|---|---|---|
| P1-C01 | Identificación/pinout | ⛔ BLOCKED (faltan fotos) |
| P1-C02 | OV3660 inicializa | ⏳ NOT TESTED |
| P1-C03 | Frame VGA 640×480 | ⏳ NOT TESTED |
| P1-C04 | JPEG decodificable | ⏳ NOT TESTED |
| P1-C05 | Imagen guardada y mostrada | ⏳ NOT TESTED |
| P1-C06 | Sin escritura no autorizada | ✅ PASS |
| P1-C07 | Logs/config documentados | ⚠️ PARTIAL |

Evidencias: `evidence/environment/PHASE1_AUDIT_2026-11-08.md`, `BACKUP_READINESS_2026-11-08.md`, `evidence/firmware/CAMERA_HARDWARE_DIAGNOSIS_2026-11-08.md`, `evidence/camera/CAMERA_CAPTURE_REPORT.md`.

### Fase 2 — Requisitos 🟡

**Objetivo:** convertir el enunciado en requisitos verificables y alinearlos con el material del docente.
**Hecho:** RF-01…RF-21, NFR-01…NFR-12; clasificación por fuente (`DOCENTE`/`ENCARGO`/`DERIVADO`); código de referencia transcrito.
**Pendiente:** obtener la rúbrica formal (e-Aulas requiere login) y validar prioridades con el estudiante.

### Fase 3 — Especificación funcional y técnica 🟡

**Objetivo:** brief, alcance, criterios de éxito, glosario.
**Hecho:** `PROJECT_BRIEF.md`, `REQUIREMENTS.md`.
**Pendiente:** revisión del estudiante.

### Fase 4 — Arquitectura y diseño 🟡

**Objetivo:** componentes, interfaces, estados, protocolo, gemelo digital.
**Hecho:** `ARCHITECTURE.md`, `DECISIONS.md`.
**Pendiente:** confirmar placa para fijar pines y configuración de cámara.

### Fase 5 — Implementación incremental ⬜

Orden propuesto (cada paso con prueba):

1. **Infraestructura Python**: `.venv`, `requirements.txt`, paquete base, configuración, logging.
2. **Fuente de frames**: `WebcamSource` (simulación) + `FileSource`; `Esp32CamClient` cuando exista placa.
3. **Visión**: `FaceDetector` Haar + anotación.
4. **Reconocimiento**: dataset, entrenamiento LBPH, inferencia y umbral.
5. **Decisión y gemelo**: `DecisionEngine`, `TwinState`, `EventLog`.
6. **Comunicación**: `DeviceClient` HTTP + watchdog + reintentos.
7. **API/UI**: FastAPI, `/api/twin`, `/api/events`, `/video`, UI estática.
8. **Firmware ESP32-CAM**: cámara, Wi-Fi, `/stream`, `/capture`, `/api/status`, `/api/control`, LED.
9. **Firmware auxiliar** (opcional): solo si aporta a la demo.
10. **Scripts**: compile, flash, monitor con validaciones.

### Fase 6 — Compilación y pruebas ⬜

- Instalar `arduino-cli` portable en `tools/`.
- Compilar `esp32cam` y archivar log + `.bin`.
- Ejecutar `pytest` unitario e integración.
- Cobertura mínima objetivo: 70 % en módulos de decisión/estado.

### Fase 7 — Carga controlada ⛔

**Bloqueada hasta:** completar el respaldo verificado de 4 MB (64/64 bloques; hoy 30/64, 29 verificados y bloque 30 sin hash), confirmar el modelo físico de la placa y resolver el fallo de cámara (`0x20002` con OV3660 detectado) con al menos un frame válido.
**Pasos:** preflight → `detect_ports -RequireSingle` → verificar firmware → flash → monitor serial.

### Fase 8 — Pruebas físicas ⛔

- CA-01…CA-06, CA-10, CA-11 con hardware.
- CA-07…CA-09, CA-12…CA-13 con simulación y luego hardware.
- Evidencias en `evidence/acceptance/`.

### Fase 9 — Documentación y entrega ⬜

- `docs/INSTALLATION.md`, `docs/USER_GUIDE.md`, `docs/TROUBLESHOOTING.md`, `docs/FINAL_PRESENTATION.md`.
- Guion de 5 minutos.
- Informe de limitaciones y trabajo futuro.
- `TRACEABILITY_MATRIX.md` completo.

---

## 3. Hitos

| Hito | Criterio | Fecha objetivo |
|---|---|---|
| M0 — Línea base | Auditoría + specs v0.1 | 2026-11-07 ✅ |
| M1 — Pipeline simulado | Detección + reconocimiento + UI con webcam | Semana 1 |
| M2 — Firmware compilado | `.bin` + log | Semana 2 |
| M3 — Hardware validado | CA-01…CA-06 | Semana 2–3 |
| M4 — Control bidireccional | CA-10, CA-11, CA-14 | Semana 3 |
| M5 — Validación facial | CA-08, CA-09 con métricas | Semana 3–4 |
| M6 — Entrega | Documentación + sustentación | Semana 4 |

> Las fechas son relativas; se ajustan al calendario académico real cuando el estudiante lo confirme.

---

## 4. Dependencias y bloqueos

| Dependencia | Necesaria para | Estado |
|---|---|---|
| ESP32-CAM conectada e identificada | Fases 6–8 | ⚠️ Identificada; COM11 no abierto en la auditoría offline |
| Cámara funcional | CA-05/06, demo | ⛔ fallo `0x20002`; pinout no confirmado; sin frame |
| Respaldo de flash verificado | Fase 7 | ⏸️ **diferido**: 30/64 (29 verificados, bloque 30 sin hash) |
| Fotografías de las placas | Identificación del modelo/pinout | ⛔ **bloqueante para la cámara** |
| Rúbrica del docente | Requisitos definitivos | ⛔ e-Aulas requiere login |
| `arduino-cli` portable | Compilación/carga | ✅ 1.5.1 en `tools/arduino-cli/` |
| Script `backup_flash_safe_v2.ps1` | Respaldo verificable | ✅ SelfTest 7/7; E1 real detenido en bloque 30 |
| Sketch `esp32cam_diag_safe` | Diagnóstico de cámara | ✅ Compilado (373 121 bytes); no flasheado |
| Dependencias Python | Pipeline/UI | ✅ instaladas en `.venv` |
| Red Wi-Fi operativa | Streaming | ⚠️ Wi-Fi del PC sin conexión; Ethernet OK |

---

## 5. Próximos comandos recomendados

```powershell
# 1. Revisar el estado actual
Get-Content .\evidence\environment\INITIAL_ENVIRONMENT_AUDIT.md

# 2. Reconectar la ESP32-CAM y volver a detectar
.\scripts\detect_ports.ps1 -Probe

# 3. Preflight
.\scripts\run_preflight.ps1

# 4. (Tras aprobar el diagnóstico) crear venv e instalar dependencias
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 6. Criterio de avance

No se avanza de fase si:

- hay un `FAIL` abierto en el preflight,
- falta evidencia de la fase anterior,
- la identidad del dispositivo a flashear es ambigua,
- un requisito `MUST` no tiene criterio de verificación.
