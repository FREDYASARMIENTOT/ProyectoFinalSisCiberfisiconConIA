# DECISIONS — Registro de decisiones de arquitectura (ADR)

| Campo | Valor |
|---|---|
| Formato | Contexto → Decisión → Consecuencias |
| Estados | `ACEPTADA`, `PROPUESTA`, `SUPERSEDIDA`, `RECHAZADA` |

---

## D-001 — Raíz única del proyecto

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El enunciado propone una carpeta `GemeloDigital_ESP32CAM/`, pero el usuario ya autorizó y abrió `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA`, que estaba vacía salvo dos documentos.

**Decisión.** Usar `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA` como raíz del proyecto, sin anidar una segunda carpeta. Los materiales aportados se movieron a `references/`.

**Consecuencias.** Una sola raíz compartida por DSH, DeepSeek, VS Code y CLI. No se duplica el proyecto. La estructura interna sí sigue el esquema del enunciado.

---

## D-002 — Arduino CLI como toolchain de firmware

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA (sujeta a instalación)

**Contexto.** `arduino-cli` no está en `PATH`, pero el núcleo ESP32 **3.3.12** ya está instalado en `%LOCALAPPDATA%\Arduino15` (evidencia de uso previo). PlatformIO no está instalado.

**Decisión.** Usar `arduino-cli` en modo portable dentro de `tools/arduino-cli/` (sin instalador global), con `--config-file` local. No instalar PlatformIO salvo que aparezca una necesidad concreta.

**Consecuencias.** Reproducible y sin tocar configuraciones globales. Requiere descargar el binario oficial y fijar versión. El núcleo ESP32 ya presente se reutiliza; si se necesita otra versión, se declara en `spec/`.

---

## D-003 — Un solo sketch con `esp_http_server`

**Fecha:** 2026-11-07 · **Estado:** PROPUESTA

**Contexto.** El enunciado exige no bloquear el servidor de control mientras se transmite vídeo.

**Decisión.** Implementar un único sketch que use `esp_http_server` con:
- un handler de streaming MJPEG que corre en su propia tarea,
- handlers independientes para `/api/status`, `/api/control`, `/capture`, `/health`,
- `max_open_sockets` configurado y cierre limpio de conexiones.

**Consecuencias.** El control sigue respondiendo durante el stream. Riesgo: saturación de Wi-Fi; se mitiga con 640×480 y calidad JPEG moderada. Se medirá la latencia del ACK (NFR-01).

---

## D-004 — Detección Haar + reconocimiento LBPH

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** Se prioriza bajo costo, CPU sin GPU y fidelidad a la orientación docente de visión clásica. OpenCV contrib 5.0.0.93 está instalado y expone `cv2.face`.

**Decisión.** Haar Cascade para detección y LBPH para reconocimiento, con umbral explícito y registro del valor aplicado.

**Consecuencias.** Pipeline simple y explicable. Limitación: sensible a iluminación, pose y oclusión; se documenta y se controla en la demo. No se presenta como autenticación biométrica.

---

## D-005 — HTTP/JSON en LAN como transporte

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** Se evaluó MQTT (requiere broker) y WebSocket (más complejo en el firmware).

**Decisión.** HTTP/JSON para control y telemetría; MJPEG para vídeo.

**Consecuencias.** Depurable con `curl`, sin dependencias extra. La reconexión se implementa en el cliente Python. Si se requiere telemetría push, se evalúa SSE/WebSocket solo en el lado PC.

---

## D-006 — FastAPI + frontend estático

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** Se necesita una UI local sin build ni Node.

**Decisión.** FastAPI + Uvicorn + HTML/CSS/JS estático servido por la misma app; actualización por SSE o polling.

**Consecuencias.** Menos dependencias, arranque rápido. No hay framework frontend; se prioriza claridad.

---

## D-007 — Entorno virtual Python local y dependencias fijadas

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El Python global 3.14 tiene paquetes, pero también conflictos potenciales (`opencv-python` 4.13 y `opencv-contrib-python` 5.0.0.93 instalados a la vez).

**Decisión.** Crear `.venv` en la raíz e instalar solo `opencv-contrib-python` (que incluye `cv2.face`), con versiones fijadas en `requirements.txt`.

**Consecuencias.** Reproducibilidad y aislamiento. El primer arranque requiere descarga de wheels; se documenta el procedimiento offline si falla la red.

---

## D-008 — Credenciales y secretos fuera del repositorio

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El firmware necesita SSID/contraseña y el control puede requerir token.

**Decisión.** `config/secrets.h` y `.env` están en `.gitignore`; se versionan `config/secrets.example.h` y `.env.example`. El firmware lee de `secrets.h`.

**Consecuencias.** No se filtran credenciales. El usuario debe copiar el ejemplo y completar los valores localmente.

---

## D-009 — Sin clasificación de emociones en v1

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El enunciado menciona una propuesta de emociones (alegría, tristeza, enojo) y ordena no incorporarla como requisito inicial.

**Decisión.** No implementar emociones en v1. Se reevalúa solo si la guía docente lo exige.

**Consecuencias.** Alcance acotado y defendible. Se registra como trabajo futuro.

---

## D-010 — Compuerta de seguridad para el flasheo

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** Hay un solo puerto COM (FTDI) y ninguna ESP32 identificada; el enunciado prohíbe flashear un objetivo incierto.

**Decisión.** Los scripts de carga exigirán: puerto explícito, placa explícita, archivo de firmware verificado y confirmación de identidad. `detect_ports.ps1 -RequireSingle` devuelve código 2 si hay ambigüedad. No se borra la flash completa sin justificación.

**Consecuencias.** No se puede flashear por accidente. El flujo se bloquea hasta completar `HARDWARE_INVENTORY.md` §7.

---

## D-011 — Modo simulación explícito

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** Sin ESP32 disponible, el pipeline de visión y la UI pueden desarrollarse y probarse con la webcam integrada o videos.

**Decisión.** `FrameSource` con implementaciones `esp32`, `webcam` y `file`. Todo snapshot incluye `mode: real|simulation`; la UI lo muestra.

**Consecuencias.** Se avanza sin hardware y no se confunden datos simulados con reales. CA-05/06/10/11 siguen requiriendo hardware.

---

## D-012 — Guía docente ausente

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA (pendiente de resolución)

**Contexto.** No se encontró la guía oficial del proyecto en el equipo; solo el PDF de Tao et al. y un entregable de otra asignatura.

**Decisión.** Trabajar con los requisitos del enunciado, marcando explícitamente `PENDIENTE DE CONTRASTE`. No inventar requisitos ni bibliografía.

**Consecuencias.** Al disponer de la guía se revisan `REQUIREMENTS.md` y `ACCEPTANCE_TESTS.md`. Riesgo R-01.

---

## D-013 — Evidencia antes que afirmación

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El enunciado prohíbe declarar pruebas físicas no ejecutadas.

**Decisión.** Cada `PASS` enlaza una evidencia con timestamp; los `BLOCKED` se justifican. Los logs se archivan en `evidence/`.

**Consecuencias.** Entrega auditable. Mayor esfuerzo de documentación, compensado por la matriz de trazabilidad.

---

## D-014 — Servo opcional y alimentación externa

**Fecha:** 2026-11-07 · **Estado:** PROPUESTA

**Contexto.** No se ha confirmado la existencia de un servo ni de pines libres en la placa.

**Decisión.** El firmware soportará `servo` solo si el hardware se confirma; la alimentación será externa de 5 V con GND común. Si no hay servo, el requisito RF-09 se limita al LED y se documenta.

**Consecuencias.** No se promete seguimiento motorizado sin hardware. Se evita sobrecargar el regulador de la placa.

---

## D-015 — Respaldar la flash original antes de escribir

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** La placa ya contiene un firmware ESP-IDF funcional (aunque con la cámara fallando). Flashear sin respaldo destruiría el estado original y dificultaría comparar antes/después.

**Decisión.** Antes de cualquier `write-flash` se ejecuta `esptool read-flash 0 0x400000` y se archiva el binario en `evidence/firmware/original_flash_backup_<fecha>.bin` con hash SHA-256 y log. La restauración se documenta con `write-flash 0x0 <backup>`.

**Consecuencias.** Se preserva el estado original (4 MB). La lectura a 460800 falló con error SLIP; a 115200 también falla con “Read more than expected” cuando el bloque supera ~192 KB. Las lecturas de 64 KB son estables (probado en `0x5A000`). El respaldo completo por bloques de 64 KB queda **pendiente** y es requisito para la fase 7; no se ha escrito nada en la flash.
