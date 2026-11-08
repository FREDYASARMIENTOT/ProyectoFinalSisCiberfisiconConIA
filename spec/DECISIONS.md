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

**Consecuencias.** Se preserva el estado original (4 MB). La lectura a 460800 falló con error SLIP; a 115200 también falla con “Read more than expected” cuando el bloque supera ~192 KB. Las lecturas de 64 KB son estables (probado). Durante el respaldo del 2026-11-07 el adaptador USB **desapareció dos veces** (21:25 y 21:34); se conservan **13 bloques** (0x000000–0x0CFFFF) y el proceso es reanudable con `-Resume`. No se ha escrito nada en la flash.

---

## D-023 — Sensor OV3660 como hipótesis de trabajo

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA (pendiente de confirmación por PID directo)

**Contexto.** El arranque inicial reportó `0x20004` (sensor no detectado). Tras reconectar, el firmware detectó un **OV3660** (driver `ov3660.c`) e intentó configurar 1600×1200, fallando con `0x20002` por escrituras SCCB fallidas.

**Decisión.** Trabajar con la hipótesis **OV3660** y un firmware que:
- soporte OV3660 (esp32-camera 2.x),
- use VGA/SVGA en lugar de UXGA para la primera prueba,
- no asuma que la placa es AI-Thinker hasta confirmar fotos y pines.

**Consecuencias.** El sketch del docente (OV2640, 1600×1200) no se usará tal cual. El sketch de diagnóstico `firmware/esp32cam_diag/` ya contempla OV3660 y QVGA.

---

## D-024 — Diagnóstico de cámara sin flashear

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** No hay autorización de escritura y el enlace USB es inestable.

**Decisión.** Mientras no haya autorización, el diagnóstico se limita a:
1. capturas de arranque repetidas (3 veces) para ver si la detección del sensor es intermitente,
2. inspección física de la cinta y del módulo,
3. medición de tensiones (5 V, 3.3 V, 2.8 V),
4. revisión del modelo de placa con fotos.

**Consecuencias.** No se modifica el firmware ni la flash. La lectura directa del PID y la prueba de VGA/SVGA quedan para cuando se autorice el flasheo, con respaldo verificado.

---

## D-016 — Mantener los endpoints del docente

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El sketch con cámara del docente expone `GET /mjpeg` y `GET /control?status=1&angle=110`. El proyecto necesita además telemetría y ACK.

**Decisión.** Implementar `/mjpeg` y `/control` tal como los usa el docente, y añadir `/api/status` y `/api/control` (JSON) como extensión. `angle` se acepta y se ignora en v1.

**Consecuencias.** El código de referencia del docente puede seguir usándose; la app del proyecto usa la API extendida. Se documenta en `spec/ARCHITECTURE.md` §5.5.

---

## D-017 — Servomotor fuera de la v1

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA (decisión del propietario)

**Contexto.** El material del docente incluye servo, pero el propietario indicó: “no vamos a hacer lo del servomotor, queda descartado; si llegamos, sería hasta fase 2”.

**Decisión.** No incluir servo en la v1, ni como dependencia, ni en el firmware, ni en el presupuesto. Los GPIO de servo no se reservan.

**Consecuencias.** La actuación física se limita a LEDs. El seguimiento angular se registra como trabajo futuro.

---

## D-018 — LEDs soldados con resistencia y GPIO pendiente

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El propietario tiene LEDs rojos/verdes de 2 patas, no usará protoboard y los soldará con cables. No se conoce aún el modelo exacto de placa ni los pines libres.

**Decisión.** Cada LED llevará resistencia limitadora (220 Ω o 330 Ω) y se documentará en `docs/LED_WIRING.md`. **No se fijan GPIO** hasta confirmar el modelo de placa y los pines ocupados por cámara/SD/flash.

**Consecuencias.** El diseño es seguro y verificable. La asignación final se hará después de la identificación física.

---

## D-019 — No desactivar protecciones eléctricas

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El sketch del docente desactiva el detector de brownout (`WRITE_PERI_REG(RTC_CNTL_BROWNOUT_REG, 0)`).

**Decisión.** El proyecto **no** desactivará brownout ni watchdogs. Si hay caídas de tensión, se mide y se corrige la alimentación.

**Consecuencias.** Se detectan problemas reales en lugar de ocultarlos. Puede requerir fuente de 5 V más estable o cable más corto.

---

## D-020 — Rúbrica no disponible: no inventar requisitos

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** La URL de e-Aulas redirige al login y el texto aportado no contiene la rúbrica con criterios/ponderaciones.

**Decisión.** Trabajar con lo que sí está documentado (código del docente, enunciado del curso) y marcar como `PENDIENTE DE CONTRASTE` todo lo que dependa de la rúbrica. No presentar requisitos del `ENCARGO` como exigencias del docente.

**Consecuencias.** La entrega puede requerir ajustes cuando se obtenga la rúbrica. Se solicita al estudiante el PDF o captura.

---

## D-021 — La ESP32-CAM es la fuente de vídeo del reconocimiento

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El código del docente entrena y reconoce con la webcam del PC (`cv2.VideoCapture(0)`) y usa la ESP32 solo como actuador (UDP) o stream (HTTP). El título y el encargo del proyecto piden la ESP32-CAM como sensor.

**Decisión.** El pipeline del proyecto capturará frames de la ESP32-CAM (`/mjpeg` o `/capture`), manteniendo Haar + LBPH y el umbral del docente. La webcam queda como modo simulación (`mode=webcam`), no como fuente principal.

**Consecuencias.** Se cumple el objeto del proyecto y se conserva la lógica del docente. Si el stream de la ESP32 no está disponible, se puede demostrar el pipeline con la webcam, marcado como simulación.

---

## D-022 — Respaldo obligatorio, verificable y reanudable

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El respaldo de 4 MB falla en lecturas largas; además, el adaptador USB se desconectó durante el proceso.

**Decisión.** El respaldo se hace en bloques de 64 KB con `-Resume`, verificando tamaño por bloque, concatenación ordenada, SHA-256, cabecera ESP, tabla de particiones y relectura de 3 bloques. Sin respaldo verificado no se solicita autorización de flasheo.

**Consecuencias.** El proceso puede durar varias sesiones si el USB se desconecta. Los bloques ya leídos se conservan.

---

## D-025 — Respaldo primero; pruebas de arranque solo con autorización

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** La prueba de tres arranques coincidió con el cierre inesperado de DSH y no llegó a ejecutarse. Cada captura de arranque reinicia la placa.

**Decisión.** No se repiten pruebas de arranque ni reinicios sin autorización expresa. La prioridad es completar el respaldo verificado. Cuando se autorice, las capturas serán de solo lectura serial y se guardarán por separado.

**Consecuencias.** Menos riesgo de interrumpir el respaldo o de mover el cable. La prueba de cámara espera.

---

## D-026 — `spawn UNKNOWN` no es un fallo de hardware

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El error `spawn UNKNOWN` ocurrió al intentar lanzar Python desde DSH; no se crearon archivos y la placa no se reinició por esa prueba. Python y COM11 funcionan ahora.

**Decisión.** Tratarlo como un fallo del arnés de procesos (DSH/Node), no del hardware. No reinstalar ni modificar DSH; usar comandos más cortos y con salida a archivo.

**Consecuencias.** Se evita una reinstalación innecesaria. Si se repite, se documenta con hora y comando exacto.

---

## D-027 — No reanudar con el script actual hasta corregir sus garantías

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** La auditoría pasiva del 22:00 encontró que `backup_flash.ps1`:
- reanuda bloques solo por tamaño, sin verificar su SHA-256,
- no verifica la MAC del chip antes de leer,
- borra el archivo final si ya existe,
- puede sobrescribir bloques si se omite `-Resume`,
- regenera el manifiesto desde los chunks actuales.

**Decisión.** El script **no se modifica ni se ejecuta** en esta fase. Se propone corregirlo (D1–D7) y añadir un modo `-VerifyOnly` que valide los 13 bloques contra un manifiesto inmutable sin abrir COM11. Cualquier cambio requiere autorización.

**Consecuencias.** El respaldo queda pausado en 13/64. No se declara “respaldo verificado” hasta completar los 64 bloques y verificar tamaño, SHA-256, cabecera, particiones y relectura.

---

## D-028 — Configuración de Arduino IDE para compilar (sin subir)

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** La IDE 1.8.19 está instalada (paquete Store 1.8.57.0). Su `preferences.txt` guardaba `board=nano` y `serial.port=COM9`; se corrigió con respaldo.

**Decisión.** Para compilar el sketch de diagnóstico se usa:
- Placa **ESP32 Dev Module** (`esp32:esp32:esp32`), no `esp32cam` hasta confirmar el modelo.
- Flash Size **4MB (32Mb)**, Flash Mode **DIO**, Flash Frequency **40MHz**.
- PSRAM **Enabled**, Partition Scheme **Huge APP (3MB No OTA/1MB SPIFFS)**.
- Upload Speed **115200**, CPU **240MHz**, Core Debug **None**, Erase Flash **Disabled**.
- Puerto **COM11**.
- Solo **Verify/Compile**; **no Upload**, **no Monitor Serie**, **no Erase**, **no Burn Bootloader**.

**Consecuencias.** La compilación del 22:13 fue exitosa (372 749 bytes, 11 %). El binario quedó en `evidence/compilation/arduino_ide_build_2026-11-07/`, sin flashear. Cualquier carga sigue prohibida hasta autorización y respaldo 64/64.

---

## D-029 — El sketch de Arduino Nano es un proyecto distinto

**Fecha:** 2026-11-07 · **Estado:** ACEPTADA

**Contexto.** El sketchbook contiene `monitoreo_temperatura_sleep_nano` (Arduino Nano) y la IDE lo tenía como último sketch abierto.

**Decisión.** No abrir, compilar ni subir el sketch de Nano en esta fase. El único sketch de trabajo es `firmware/esp32cam_diag/esp32cam_diag.ino`.

**Consecuencias.** Se evita confundir placas y puertos. El sketch de Nano queda intacto. El primer `Ctrl+R` compiló por error una ventana vacía `sketch_nov07a`; se detectó y se repitió sobre el sketch correcto.

---

## D-030 — Usar `backup_flash_safe_v2.ps1` para el respaldo definitivo

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA (no ejecutado aún)

**Contexto.** El script original tiene defectos D1–D7 (reanudación por tamaño, sin hash/MAC, borra el final, regenera manifiesto).

**Decisión.** Conservar `backup_flash.ps1` sin modificar y usar la versión nueva `backup_flash_safe_v2.ps1`, que añade `-DryRun`, `-Resume`, `-SelfTest`, `-DoubleRead`, SHA-256 por bloque, comprobación de MAC, protección contra sobrescritura y ensamblado condicionado a 64/64.

**Consecuencias.** El SelfTest pasó 7/7 y el DryRun real reporta 13/64 con 51 faltantes. **No se ejecutó contra la placa.** El respaldo sigue pendiente y la Fase 1 no se declara validada.

---

## D-031 — Sketch seguro de cámara con mapa candidato

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** El sensor se detecta como OV3660, pero falla al configurar 1600×1200 (`0x20002`) con escrituras SCCB fallidas. El modelo de placa no está confirmado.

**Decisión.** Crear `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino` que:
- no use Wi-Fi, SD, LEDs ni servo;
- no desactive brownout;
- use un mapa AI-Thinker **candidato** y lo declare como hipótesis;
- pruebe VGA → SVGA → UXGA, deteniéndose en el primer fallo;
- imprima PID/VER/MIDH/MIDL si `esp_camera_init` funciona.

**Consecuencias.** Compiló (373 121 bytes, 11 %) y **no se flasheó**. La prueba física queda pendiente de autorización y de respaldo 64/64.

---

## D-032 — Criterio de cierre de la Fase 1

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** El proyecto necesita una copia verificable del firmware original y una captura válida antes de intervenir.

**Decisión.** La Fase 1 solo se declara validada cuando existan:
1. 64/64 bloques verificados;
2. archivo final de exactamente 4 194 304 bytes;
3. SHA-256 final calculado y registrado;
4. al menos un frame válido de cámara;
5. evidencia reproducible de las pruebas.

**Consecuencias.** No se flashea, no se borra y no se declara “completado” hasta cumplir los cinco puntos.

---

## D-033 — Cierre SDD-P1 con criterios y autorizaciones separadas

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** La documentación mezclaba “Fase 0–1 completada” con la recuperación pendiente. Además, el respaldo y el flasheo tienen riesgos distintos.

**Decisión.** El cierre de la Fase 1 se evalúa con los criterios P1-01…P1-09, usando solo los estados PASS / PARTIAL / BLOCKED / FAIL / NOT TESTED. Las autorizaciones son separadas:
- **E1:** leer la flash (reinicia, no escribe).
- **E2:** flashear el diagnóstico (escribe app0, requiere E1 completo).
- **Restauración:** escribir la flash completa (solo si es necesario y autorizado).

**Consecuencias.** La Fase 1 permanece **NO validada** (13/64 en ese momento; E1 luego avanzó a 30/64 y se detuvo en el bloque 30, ver D-034). No se rebajan criterios para declarar éxito. La autorización de E1 no autoriza E2 ni el borrado.

---

## D-034 — E1 detenido en el bloque 30; cuarentena antes de reanudar

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** E1 leyó correctamente los bloques 14–29. En el bloque 30 (`0x1D0000`) la primera lectura se completó, pero la **segunda lectura falló**. El script se detuvo; quedaron 30 archivos, 29 verificados y el bloque 30 sin hash.

**Decisión.**
- No reintentar automáticamente ni adoptar el bloque 30 sin verificación.
- Preservar `chunk_029_001D0000.bin` como `.unverified_2026-11-08` y releerlo con doble lectura.
- Reanudar E1 solo con autorización expresa.
- Mantener E2 bloqueado hasta confirmar el pinout con fotos. *(La condición de 64/64 se revisa en D-035: el respaldo se difiere y no bloquea la cámara.)*

**Consecuencias.** La Fase 1 sigue **NO validada**. No se flashea, no se captura imagen y no se declara respaldo completo. El firmware original permanece intacto.

---

## D-035 — ADR: la cámara es la prioridad; el respaldo se difiere

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** El respaldo E1 quedó en 30/64 (29 verificados y el bloque 30 sin hash) y no existe archivo final de 4 MB. La cámara no ha entregado ningún frame. Mantener el respaldo como bloqueo indefinitely impide diagnosticar la cámara.

**Decisión.** La **validación funcional de la cámara es la prioridad de la Fase 1**. El respaldo parcial de flash queda **preservado y diferido**; no constituye un bloqueo para el diagnóstico de cámara. No se borra, no se sobrescribe y no se continúa E1 en esta misión.

El pinout sigue siendo una condición obligatoria: no se flashea sin confirmarlo con fotos. *(D-036 revisa esta condición: el pinout se validó empíricamente al funcionar VGA con el mapa candidato.)*

**Consecuencias.**
- Los 30 archivos y el manifiesto se conservan; el bloque 30 queda marcado como no verificado.
- Se prepara un firmware mínimo VGA y un capturador Serial, pero **no se cargan** hasta confirmar el pinout y recibir autorización de escritura.
- La restauración completa queda pendiente de un respaldo 4 MB futuro.

---

## D-036 — Cierre de Fase 1: VGA validado y respaldo completo

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** El respaldo se completó (64/64, 4 MB, SHA-256 `254D91B5…61ADA`). Se compiló y cargó solo la app de prueba VGA en `0x10000`, usando el mapa AI-Thinker como hipótesis. El OV3660 inicializó (`ESP_OK`, PID `0x3660`) y entregó frames de **640×480**. Se capturó una foto del usuario.

**Decisión.**
- La **Fase 1 se declara COMPLETA para VGA**.
- El mapa AI-Thinker queda **validado empíricamente** para la cámara; el modelo comercial sigue sin confirmarse por fotos (limitación documentada).
- **UXGA 1600×1200 no se valida**; el fallo original `0x20002` era de esa resolución, no del sensor.
- Se conserva la app original y el respaldo completo para restauración.

**Consecuencias.**
- P1-01…P1-09 y P1-C01…P1-C07 pasan a PASS con las limitaciones indicadas.
- El siguiente trabajo es integrar Wi-Fi/HTTP/MJPEG en el firmware del proyecto.
- Cualquier escritura adicional requiere autorización; la restauración está documentada pero no ejecutada.

---

## D-037 — Fase 2: captura facial guiada, YuNet y dataset LBPH

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** La cámara entrega VGA, pero el firmware one-shot solo envía un frame al arrancar. Se necesita una sesión guiada de 13 poses y 40–60 fotos, con control de calidad y metadatos.

**Decisión.**
- Usar **YuNet** (`models/face_detection_yunet_2023mar.onnx`) para detectar rostros y calcular calidad; no se usan Haar cascades porque OpenCV 5 no las incluye.
- Captura interactiva con `src/captura_facial.py`: previsualización, tecla `c`, 13 poses, metadatos CSV y originales intactos.
- Firmware mínimo `esp32cam_capture_ctrl` con comandos `P`/`C`/`S`; se compila pero **no se flashea sin autorización**.
- Las fotos y el modelo LBPH **no se versionan** (privacidad).
- **No se entrena LBPH** hasta tener 40–60 imágenes aceptadas y revisar la distribución.

**Consecuencias.**
- El piloto F01 se capturó y aceptó; el pipeline queda validado.
- La sesión completa y el dataset definitivo quedan pendientes de autorizar el flasheo de la app P/C.
- Cualquier cambio de firmware o entrenamiento requiere una autorización separada.

---

## D-038 — Arduino IDE compila; la escritura app-only requiere operación auxiliar

**Fecha:** 2026-11-08 · **Estado:** ACEPTADA

**Contexto.** La misión pide usar Arduino IDE como interfaz principal, pero también cargar **solo la app en `0x10000`** sin tocar bootloader ni particiones. El Upload estándar de Arduino IDE para ESP32 escribe bootloader, tabla de particiones, `boot_app0` y app.

**Decisión.**
- Compilar y exportar el binario **desde Arduino IDE** (P2-01).
- No usar el Upload estándar, porque modifica regiones no autorizadas.
- Para la carga app-only, usar una **operación auxiliar `esptool`** sobre el binario exportado por la IDE, escribiendo solo `0x10000`.
- No ejecutar esa escritura sin autorización explícita.

**Consecuencias.**
- P2-01 ✅ PASS; P2-02 ⛔ BLOCKED hasta autorizar la escritura app-only.
- El bootloader y las particiones originales se preservan.
- Si se prefiere el Upload estándar, se requiere una autorización nueva y asumir la modificación de bootloader/particiones.
