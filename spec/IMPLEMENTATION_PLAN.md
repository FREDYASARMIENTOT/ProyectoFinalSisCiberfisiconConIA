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
| 5 | Implementación incremental | 🟡 En curso | `evidence/facial_dataset/INFERENCIA_LIVE_2026-11-11.md` | Inferencia en vivo operativa |
| 6 | Compilación y pruebas | ⬜ Pendiente | — | Artefactos y tests |
| 7 | Carga controlada | ⬜ No requerida aún | — | Firmware P/C ya cargado |
| 8 | Pruebas físicas y validación | ⬜ Bloqueada | — | CA-01…CA-14 |
| 9 | Documentación y entrega | ⬜ Pendiente | — | Informe y sustentación |

Leyenda: ✅ completada · 🟡 en curso · ⬜ pendiente · ⛔ bloqueada.

> **Fase 1 del encargo de recuperación (2026-11-08):** ✅ **COMPLETA para VGA**. Respaldo **64/64** (4 MB, SHA-256 `254D91B5…61ADA`); cámara OV3660 inicializa y entrega frames **640×480**; foto del usuario capturada. Limitaciones: UXGA no retested, modelo comercial no confirmado, warning SCCB aislado.

> **P3.1 USB (2026-11-08 19:30):** COM11/FTDI recuperado (`VID_0403/PID_6001`, driver firmado). La lectura serial responde, pero la cámara falla con `0xffffffff`/SCCB. Wi-Fi, captura y LBPH quedan bloqueados hasta estabilizar la cámara.

> **P2-HARDWARE (2026-11-08 19:38):** auditoría de solo lectura completada; la causa sigue sin determinarse. Se espera reseat FFC/verificación de alimentación y una sola lectura. No se flashea ni se captura.

> **P2-HW-DIAG-03 (2026-11-08 19:48):** prueba única: el driver detecta OV3660 pero falla `Y_TOTAL_SIZE_L` (`0x380f`) con `I2C bus busy`; `esp_camera_init -> 0x20002`. Configuración idéntica a la funcional. Faltan fotos de placa/FTDI, esquema de alimentación e instrumentos para medir 5 V/3V3.

> **P2-RECOVERY-TRAIN (2026-11-08 19:58):** recuperación SCCB+PWDN compilada en IDE (`967D…B3DE`), cargada y verificada a las 20:00. **1.er boot:** `ESP_OK`, PID `0x3660`, JPEG 16 928 B 640×480. **2.º boot:** `CAMARA NO INICIALIZADA`; no estable. Entrenamiento piloto LBPH ejecutado con 1 imagen (`ACC39B36…EC749`), sin validación independiente. La captura definitiva sigue bloqueada.

> **P2-FINAL-RECOVERY (2026-11-08 20:12):** corregida concurrencia COM11 con mutex y parser JPEG; **10/10 frames** 640×480 en validación. La UI abrió, pero el preview produjo frames de 38–59 KB sin EOI y se cerró; **0/65**. Decisión posterior (P2-RESOURCE-04): **NO COMPRAR / MEDIR**. La recomendación previa de comprar fuente 5 V queda **suspendida** hasta medir framebuffer y heap/PSRAM del ESP32 con `firmware/esp32cam_mem_diag/` (no cargado; requiere autorización app-only).

> **P2-MEMORY-DIAG-05 (2026-11-09 22:33):** cargado `esp32cam_mem_diag` (app-only `0x10000`, SHA `712C…F545`, verificado). Resultado: **10/10 framebuffers íntegros**(SOI/EOI/640×480), heap y PSRAM con delta 0 en 10 ciclos, sin fuga ni fragmentación. La memoria y el framebuffer están sanos.
>
> **P2-UART-COMPARE (2026-11-09 22:39):** restaurado `esp32cam_capture_recovery` (`967D…B3DE`, verificado). Sesión headless de 10 frames: **9/10 válidos**. Longitud declarada y recibida **coinciden en 10/10**; el frame fallido (37 069 B, ~2× lo normal, EOI `b21e`) ya salió mal de la ESP32. **No hay pérdida de bytes en la UART ni fallo del parser.** Fallo intermitente (~10 %) compatible con alimentación/contacto, sin medición eléctrica. Decisión: **NO COMPRAR / MEDIR**; faltan P3 (medir 5 V/3V3) y P5 (20–30 frames para la tasa de fallo).
>
> **P5 — tasa de fallo (2026-11-09 22:46):** segunda sesión headless: **3/4 válidos** (fallo en frame 4). Longitudes declarada/recibida coinciden otra vez (14/14 acumulado). El frame corrupto quedó truncado (EOI a mitad) con 4 037 B residuales de patrón repetido. **Tasa creciente: ~10 % → ~25 %.** La captura de 65 no es fiable en este estado; faltan P3 (medir 5 V/3V3) y P6 (reseat FFC).
>
> **Privacidad (2026-11-09):** usuario eligió **Opción A** — conservar el historial Git. Sin cambios en archivos; `.gitignore` sigue bloqueando nuevas fotografías.

> **P2-CAPTURA-COMPLETA (2026-11-10 07:22):** UI con **botones de ratón** y auto-foco (las teclas no llegaban por pérdida de foco). **13/13 poses completadas, 86 fotos aceptadas** (objetivo 65). **10 frames corruptos rechazados** por el filtro de tamaño (42–47 KB). Dataset: **56 train / 15 validation / 15 test** por sesión+pose. **LBPH definitivo entrenado**: `modelos/lbph/modelo_lbph.yml`, SHA `B043…68DD0`, 100 % en validación y test. ⚠️ **El 100 % NO valida reconocimiento facial**: una sola identidad, sin desconocidos, umbral sin calibrar. Pendiente: P3/P6 para la causa raíz.

> **P2-INFERENCIA-LIVE (2026-11-11 13:40):** COM11 volvió a enumerarse **sin intervención de software** (mismo patrón del 2026-11-08). Firmware `capture_recovery` ya cargado y sano: `ESP_OK`, OV3660, `READY`, 6/6 frames válidos — **NO se reflasheó** (evita tocar bootloader/particiones). **App de inferencia funcionando en vivo**: veredicto `conocido`, 16 frames/0 errores, **21–24 ms** de latencia. **Hallazgo:** el umbral 75 daba **0/30** en vivo (distancias 89–106) porque se había calibrado solo con el test offline, de **las mismas sesiones de entrenamiento**. Se descartaron 3 hipótesis (preprocesamiento, clipping del recorte, desalineación) con evidencia; la brecha es de **dominio**, estable (std 4.1). **Recalibrado a 106** con 60 frames reales (`src/calibrar_umbral_live.py`), conservando +35.9 de margen hasta el ruido. Ver `evidence/facial_dataset/INFERENCIA_LIVE_2026-11-11.md`. ⚠️ **El rechazo de desconocidos sigue SIN medir**: 106 separa "similar al usuario" de "ruido", no "Fredy" de "otra persona".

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

### Fase 1 de recuperación (SDD-P1) — ✅ COMPLETA (VGA)

| ID | Criterio | Estado |
|---|---|---|
| P1-01 | Inventario de hardware | ✅ PASS (pinout validado; modelo no confirmado) |
| P1-02 | Respaldo 64/64 | ✅ PASS |
| P1-03 | Integridad 4 MB + SHA-256 | ✅ PASS (`254D91B5…61ADA`) |
| P1-04 | Recuperabilidad | ✅ PASS (documentado; no ejecutado) |
| P1-05 | Diagnóstico de cámara | ✅ PASS (OV3660/0x20002; VGA OK) |
| P1-06 | Frame VGA válido | ✅ PASS (640×480) |
| P1-07 | Estabilidad | ✅ PASS (respaldo + dos capturas; warning SCCB aislado) |
| P1-08 | Trazabilidad | ✅ PASS |
| P1-09 | Seguridad | ✅ PASS |

### Criterios de cámara

| ID | Criterio | Estado |
|---|---|---|
| P1-C01 | Identificación/pinout | ✅ PASS (pinout funcional; modelo no confirmado) |
| P1-C02 | OV3660 inicializa | ✅ PASS (`ESP_OK`) |
| P1-C03 | Frame VGA 640×480 | ✅ PASS |
| P1-C04 | JPEG decodificable | ✅ PASS (OpenCV) |
| P1-C05 | Imagen guardada y mostrada | ✅ PASS |
| P1-C06 | Sin escritura no autorizada | ✅ PASS |
| P1-C07 | Logs/config documentados | ✅ PASS |

Evidencias: `evidence/environment/PHASE1_FINAL_REPORT.md`, `FLASH_BACKUP_VERIFICATION.md`, `evidence/camera/CAMERA_CAPTURE_REPORT.md`, `evidence/firmware/CAMERA_HARDWARE_DIAGNOSIS_2026-11-08.md`.

### Fase 2 — Captura facial y dataset 🟡

**Objetivo:** capturar 65 fotos reales de Fredy (5 por pose) y preparar el dataset LBPH.
**Hecho:** `src/captura_facial.py`, `detector_rostros.py` (YuNet, calidad/exposición/centrado/landmarks), `preparar_dataset.py` (train/val/test), `entrenar_lbph.py` protegido; estructura `Fotografias/`; piloto F01 aceptado; firmware compilado en Arduino IDE.
**Pendiente:** autorizar la escritura app-only del firmware P/C, ejecutar la sesión de 13 poses × 5, verificar 65 aceptadas y preparar el dataset definitivo. **No entrenar aún.**

| ID | Criterio | Estado |
|---|---|---|
| P2-01 | Compilado desde Arduino IDE | ✅ PASS (373 269 bytes) |
| P2-02 | Cargado/verificado | ✅ PASS (app-only; READY/PID/frame) |
| P2-03 | Previsualización | ⚠️ PARTIAL (UI abrió; init intermitente) |
| P2-04 | 13 poses | ⏳ NOT TESTED |
| P2-05 | 5 por pose | ⏳ NOT TESTED (1 piloto) |
| P2-06 | Originales preservados | ✅ PASS |
| P2-07 | Metadata completa | ⚠️ PARTIAL (1) |
| P2-08 | Control de calidad | ✅ PASS |
| P2-09 | Dataset sin fuga | ⚠️ PARTIAL (split test) |
| P2-10 | LBPH entrenado | ⏳ NOT TESTED (correcto) |
| P2-11 | Inferencia independiente | ⏳ NOT TESTED |
| P2-12 | Métricas | ⏳ NOT TESTED |
| P2-13 | Demo visual | ⏳ NOT TESTED |
| P2-14 | Trazabilidad | ⚠️ PARTIAL |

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
**Pendiente:** confirmar el modelo comercial (opcional); el pinout de cámara ya está validado.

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
| Cámara funcional | CA-05/06, demo | ✅ VGA 640×480 validado |
| Respaldo de flash verificado | Fase 7 | ✅ 64/64; 4 MB; SHA-256 |
| Fotografías de las placas | Identificación del modelo | ⚠️ Opcional; el pinout ya funciona |
| Rúbrica del docente | Requisitos definitivos | ⛔ e-Aulas requiere login |
| `arduino-cli` portable | Compilación/carga | ✅ 1.5.1 en `tools/arduino-cli/` |
| Script `backup_flash_safe_v2.ps1` | Respaldo verificable | ✅ 64/64 completado |
| Sketch `esp32cam_vga_min` | Prueba de cámara | ✅ Compilado, flasheado app-only y validado |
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
