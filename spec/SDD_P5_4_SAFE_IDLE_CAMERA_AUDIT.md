# SDD-P5.4 — Arranque en estado seguro, control del LED y bitácora persistente

| Campo | Valor |
|---|---|
| ID | SDD-P5.4-SAFE-IDLE |
| Versión | 1.0 |
| Fecha | 2026-11-14 |
| Proyecto | ProyectoFinalSisCiberfisiconConIA |
| Estado | Implementado y probado en software (32/32 PASS) |
| Hardware | **Placa desconectada durante toda la misión** |

---

## 1. Problema

Al conectar la ESP32-CAM por USB, el autostart abría la web y **el sistema
ya estaba en inferencia facial activa**: modo seleccionado, cámara
capturando, video en vivo y frames contándose, sin que el usuario pidiera
nada. Además el flash blanco se encendía y calentaba.

La observación física del usuario tiene prioridad sobre cualquier indicador
lógico: **`led=false` en el JSON no demuestra que el LED esté apagado.**

---

## 2. Causa exacta del arranque automático

Se encontraron **cinco** puntos que iniciaban actividad sin intervención.
Frontend, backend y firmware se auditaron por separado.

| # | Archivo | Línea (antes) | Código | Efecto |
|---|---|---|---|---|
| 1 | `src/web/app.py` | **1809** | `_pipeline.start()` | **Causa principal.** Arrancaba el hilo de inferencia al iniciar el servidor |
| 2 | `src/web/app.py` | 269 | `<img id="video" src="/video">` | El navegador pedía el stream MJPEG al cargar el HTML |
| 3 | `src/web/app.py` | 719 | `let _videoOn = true;` | El toggle de video nacía encendido |
| 4 | `src/web/app.py` | 904 | `let _modoActivo = 'INFERENCIA_FACIAL'` | Modo facial preseleccionado |
| 5 | `src/web/app.py` | 1157 | listener `error` → `img.src='/video'` | Reintentaba `/video` cada 1.5 s **aunque el video estuviera en OFF** |

### Diagrama del flujo anterior

```
Windows detecta USB
   └─> usb_autostart.ps1
        └─> servir.py
             └─> python -m src.web.app
                  └─> main():  _pipeline.start()      <-- (1) INFERENCIA YA CORRIENDO
                       │            └─ hilo "_run" abre la camara y captura
                       └─> uvicorn
                            └─> navegador abre http://127.0.0.1:8000
                                 └─> INDEX_HTML
                                      ├─ <img src="/video">   <-- (2) STREAM YA PEDIDO
                                      └─ <script>
                                           ├─ _videoOn = true   <-- (3)
                                           ├─ _modoActivo = INFERENCIA_FACIAL  <-- (4)
                                           └─ listener error -> reintenta /video  <-- (5)
```

**Nada de esto lo causaba el firmware.**

---

## 3. Máquina de estados implementada

```
        ┌──────────┐
        │   IDLE   │  <-- estado inicial obligatorio
        └────┬─────┘
             │ POST /api/resume   (o pulsar un modo / el boton de video)
             ▼
        ┌──────────┐
        │ RUNNING  │
        └────┬─────┘
      pausa  │  │  detener
             ▼  ▼
      ┌────────┐ ┌──────────┐
      │PAUSED  │ │ STOPPING │
      └───┬────┘ └────┬─────┘
          │resume     │
          ▼           ▼
       RUNNING      IDLE
```

| Estado | Cómo se comprueba |
|---|---|
| `IDLE` | `arrancado=False`, `running=False`, `frames_ok` no crece |
| `RUNNING` | `arrancado=True`, `pausado=False` |
| `PAUSED` | `arrancado=True`, `pausado=True` |
| `STOPPING` | transitorio en `POST /api/stop` |

`GET /api/status` expone `arrancado` y `estado` además de los campos previos.
Mientras `arrancado=False`, el modo reportado es `NINGUNO`.

---

## 4. Arquitectura de iluminación

### Propietario único de GPIO4

| Escritor | Archivo:línea | Cuándo | Valor |
|---|---|---|---|
| `ledWrite()` | `esp32cam_dual.ino:562` | única función | LOW=ON / HIGH=OFF |
| `ledWrite(false)` | `:586` (`ledGuard`) | protección térmica 5 min | **solo apaga** |
| `digitalWrite(HIGH)` | `:605` | `setup()` lo primero | apagado |
| `digitalWrite(HIGH)` | `:628` | reafirmación tras delays | apagado |
| `ledWrite(atoi)` | `:398` (`/api/control`) | orden HTTP autenticada | explícita |
| `ledWrite(atoi)` | `:433` (`/control`) | orden HTTP sin token | explícita |

**Resultado de la auditoría: el firmware NO contiene ningún `ledWrite(true)`.**
No hay temporizador, blink, heartbeat ni PWM que encienda el flash.

`ledGuard()` **no lee el pin** (`g_led` es la única fuente de verdad), así que
no puede reencenderlo por una lectura espuria.

### Polaridad verificada en el código vigente

```cpp
digitalWrite(LED_GPIO_NUM, on ? LOW : HIGH);   // LOW = encendido
```
Activo en LOW, confirmado en el fuente actual (no por suposición).

### Estados que muestra la web

Se distinguen tres planos que **no se pueden confundir**:

| Plano | Origen | Ejemplo |
|---|---|---|
| Orden | el endpoint que se llamó | `ORDEN OFF` |
| Lógico | lo que el firmware reporta | `led=false` |
| Físico | observación de una persona | **`NO VERIFICADO`** |

La web muestra siempre `Flash físico: NO VERIFICADO`. **Nunca** se presenta
`led=false` como prueba de que el LED esté apagado.

---

## 5. Diagnóstico del parpadeo

| Hipótesis | Veredicto | Evidencia |
|---|---|---|
| Rutina de temporizador en firmware | **DESCARTADA** | no hay `Ticker` ni `ledWrite(true)` |
| Watchdog o recuperación que lo encienda | **DESCARTADA** | `ledGuard` solo apaga |
| Comando del backend | **DESCARTADA** | `/api/led` solo se llama desde un clic |
| Inferencia o video encendiendo el flash | **DESCARTADA** | el pipeline solo **lee** `state.led` |
| PWM / `ledcWrite` | **DESCARTADA** | no existe en el firmware |
| **Bootloader en cada reinicio** | **COMPATIBLE con la evidencia** | comentario en `:600-602`; en sesiones previas se midieron reinicios |

### Limitación honesta

El parpadeo **no se puede demostrar** mientras la placa permanezca
desconectada. Lo que **sí está demostrado** por inspección de código:

- el sketch no enciende el flash;
- el único encendido posible por firmware es una orden HTTP explícita;
- el bootloader enciende el flash brevemente en cada arranque, y eso **no lo
  controla el sketch**.

Si el LED siguiera parpadeando con el firmware actual, el origen estaría en
reinicios de la placa o en el propio circuito de la placa, no en el software.

---

## 6. Identificación del LED rojo

**Resultado: `NOT IDENTIFIED`.**

No se pudo determinar con evidencia disponible en el proyecto:

- No hay fotografías de la placa en el repositorio que permitan leer la
  serigrafía y contar los indicadores.
- El firmware solo controla `LED_GPIO_NUM = 4` (flash). No hay ninguna
  referencia a un segundo LED.
- La variante exacta está documentada como **AI-Thinker ESP32-CAM** por el
  pinout del firmware, pero las revisiones y clones cambian la disposición.

**No se probó ningún GPIO desconocido.** No se inventó un mecanismo para
encenderlo ni para apagarlo.

Para resolverlo hace falta evidencia física: una foto de la placa con buena
luz, o la serigrafía de la cara inferior.

### Sobre el LED blanco observado

El usuario describe un LED blanco que **se enciende, parpadea y calienta
bastante**. El calentamiento es característico del **flash** (GPIO4), no de un
LED indicador de alimentación. Pero como el firmware no lo enciende, las
causas compatibles son:

1. Encendido por el **bootloader** durante reinicios.
2. Estado **flotante** del pin antes de que `setup()` lo fuerce a HIGH.
3. Un **LED de alimentación** de la propia placa, no controlable por software.

No se puede discriminar sin observación física dirigida.

---

## 7. Bitácora persistente

### Ubicación

```
D:\Proyectos\ProyectoFinalSisCiberfisiconConIA\logs\camera\camera_activity.jsonl
```

**Solo en el PC.** La ESP32-CAM no usa SPIFFS, LittleFS, NVS ni SD para esto.
Verificado por diseño: el módulo `src/web/bitacora.py` escribe con `open(...)`
sobre una ruta local de Windows y no existe ningún código que envíe logs a la
placa.

### Formato

JSON Lines UTF-8, un objeto por línea, append-only.

Campos implementados (solo si se conocen; el resto `null` o `NOT_AVAILABLE`):

```
schema_version, event_id, timestamp_local, timestamp_utc, session_id,
correlation_id, component, event, level, source, mode, process_state,
camera_state, video_state, flash_command_state, flash_logical_state,
flash_physical_state, device_connection, com_port, frame_count_ok,
frame_count_error, jpeg_size_bytes, jpeg_soi_valid, jpeg_eoi_valid,
capture_latency_ms, inference_latency_ms, duration_ms, fps, error_message
```

### Ejemplo real generado por el sistema

```json
{"schema_version":1,"event_id":"d4c1…","timestamp_local":"2026-11-14T00:59:19.412-05:00","timestamp_utc":"2026-11-14T05:59:19.412Z","session_id":"S20261114_005919_2b7f5c","correlation_id":"9a3f…","component":"servidor","event":"web_started","level":"INFO","source":"arranque","mode":"NINGUNO","process_state":"IDLE","camera_state":"INACTIVA","video_state":"OFF","device_connection":"NO_VALIDADO","flash_physical_state":"NOT_VERIFIED","flash_command_state":"NOT_AVAILABLE","flash_logical_state":"NOT_AVAILABLE"}
```

```json
{"schema_version":1,"timestamp_local":"…","component":"iluminacion","event":"flash_off_requested","level":"INFO","flash_command_state":"OFF","flash_logical_state":"OFF","flash_physical_state":"NOT_VERIFIED"}
```

```json
{"schema_version":1,"timestamp_local":"…","component":"iluminacion","event":"led_state_mismatch","level":"WARN","flash_logical_state":"OFF","flash_physical_state":"ON_OBSERVADO","error_message":"el usuario vio el LED encendido"}
```

### Política de memoria y almacenamiento

| Parámetro | Valor |
|---|---|
| Rotación | al superar **10 MB** |
| Históricos | máximo **10** (`camera_activity.1..10.jsonl`) |
| Retención | **30 días** (los más viejos se borran) |
| Codificación | UTF-8 |
| Timestamps | local con zona + UTC |
| Nivel crítico | `WARN`/`ERROR`/`CRITICAL` → **flush + fsync inmediato** |
| Métricas | por lotes; no una línea por frame |
| Concurrencia | `threading.RLock` + append por línea |
| Fallos de escritura | se ignoran silenciosamente: **la observabilidad nunca tumba la app** |

Rotación verificada con umbral de 4 KB: activo 3840 B, 3 históricos, sin
pérdida de eventos.

### Privacidad

Se descartan explícitamente (`_PROHIBIDAS` en `bitacora.py`):

```
image, imagen, jpeg, foto, photo, base64, face_crop, embedding,
encoding, landmarks, bbox, identity, nombre_persona, name,
password, contrasena, token, device_token, wifi_password, secret, api_key
```

Prueba automática **E7** verifica que la bitácora real no contiene ninguno de
esos patrones. Verificado también que un intento de registrar
`identity='Fredy'` e `image=b'…'` **no se escribe**.

En entrenamiento emocional solo se registran **contadores** por categoría
(`alegre`, `triste`, `sorprendido`), nunca el contenido de las fotos.

---

## 8. Telemetría de bajo impacto

| Regla | Implementación |
|---|---|
| No sondear la placa en IDLE | `refreshResources` solo si `window.__arrancado` |
| Muestras de recursos | máximo **1 cada 30 s** (antes 10 s) |
| No pedir frames para el log | el log usa agregados del pipeline |
| Frames agregados | cada lote del pipeline, nunca uno por frame |
| Sin polling agresivo | `refreshNet` 20 s, `refreshIdle` 2 s (en memoria) |
| Sin reinicios para liberar memoria | no implementado, no permitido |

---

## 9. Interfaz en espera

Panel nuevo `#idlePanel` sobre los controles. Al abrir la página:

```
Estado general: EN ESPERA
Servidor web    : DISPONIBLE
Conexión USB    : NO VALIDADA
Cámara          : INACTIVA
Vista previa    : OFF
Inferencia facial / Entrenamiento facial / Inferencia emocional /
Entrenamiento emocional : INACTIVOS los cuatro
Flash blanco    : ORDEN OFF
Flash físico    : NO VERIFICADO
LED rojo        : NO IDENTIFICADO
Refresco cámara : OFF
Bitácora local  : ACTIVA (n KB, m hist.)
```

El panel solo **lee** estado (`/api/status`, `/api/bitacora`). No inicia nada.
El diseño visual existente no se alteró: se añadió el panel y se ajustó el
estado inicial de los toggles.

---

## 10. Archivos

### Creados

| Archivo | Función |
|---|---|
| `src/web/bitacora.py` | Bitácora JSONL con rotación y filtro de privacidad |
| `scripts/show_camera_log.ps1` | Consulta del log (solo lectura) |
| `scripts/test_idle_state.py` | 32 pruebas de arranque seguro y bitácora |
| `spec/SDD_P5_4_SAFE_IDLE_CAMERA_AUDIT.md` | Este documento |

### Modificados

| Archivo | Cambio |
|---|---|
| `src/web/app.py` | 5 puntos de arranque automático eliminados; `/api/stop`; `/api/bitacora`; panel IDLE; registros de bitácora; telemetría condicionada |

**El firmware NO se modificó.** Su auditoría confirmó que ya era correcto.

---

## 11. Comandos de consulta del log

```powershell
# Ultimos 20 eventos
.\scripts\show_camera_log.ps1

# Solo errores y avisos
.\scripts\show_camera_log.ps1 -Level WARN,ERROR

# Eventos de iluminacion
.\scripts\show_camera_log.ps1 -Event flash_on_requested,flash_off_requested

# Por fecha y modo
.\scripts\show_camera_log.ps1 -Since "2026-11-14 00:00" -Mode INFERENCIA_FACIAL

# Resumen: sesiones, frames, mismatch de LED
.\scripts\show_camera_log.ps1 -Resumen

# Solo discrepancias del LED
.\scripts\show_camera_log.ps1 -Mismatch
```

El script **nunca** modifica, mueve ni borra los archivos.

---

## 12. Pruebas — 32/32 PASS

| Grupo | Casos | Cubre |
|---|---|---|
| A — Arranque | A1–A6 | IDLE, `arrancado=False`, 0 frames, modo `NINGUNO` |
| B — Nada se inicia solo | B1–B7 | recarga, HTML sin `src`, `_videoOn=false`, 4 botones off, listener condicionado |
| C — Backend | C1–C3 | una sola llamada a `start()`, `main()` no arranca, `/api/stop` |
| D — Iluminación | D1–D4 | frontend sin auto-encendido, firmware sin `ledWrite(true)`, GPIO4 solo HIGH, `ledGuard` sin `digitalRead` |
| E — Bitácora | E1–E9 | ruta local, JSON válido, campos, privacidad, `NOT_VERIFIED`, rotación |
| F — Integridad | F1–F3 | LBPH intacto, umbral 106, firmware sin cambios |

Origen: **`SOFTWARE_ONLY`**. No acredita el estado físico del LED ni de la cámara.

### Falso positivo corregido

**D4** fallaba porque buscaba `digitalRead(LED_GPIO_NUM)` en el texto completo
del `.ino`, y aparece en el **comentario** que documenta el bug ya corregido.
Se corrigió analizando el **código efectivo sin comentarios**.

---

## 13. Limitaciones y riesgos abiertos

| ID | Riesgo | Estado |
|---|---|---|
| R1 | `LED_STATE_MISMATCH` sin resolver | **ABIERTO.** Requiere observación física del LED |
| R2 | LED rojo | **NOT IDENTIFIED.** Falta evidencia física |
| R3 | Parpadeo del flash | Atribuible a bootloader o a la placa; **no demostrable sin placa** |
| R4 | Fallo de inicialización de cámara ~50 % | Ajeno a esta misión. Pendiente P3/P6 |
| R5 | `/capture` HTTP devuelve 503 cuando la cámara no inicializó | Correcto y honesto; la captura por serie funciona |
| R6 | La bitácora no registra agregados de frames todavía desde el pipeline | El módulo está listo (`log_agregado_frames`); falta el enganche en `_run` |

### Lo que la web **no** puede afirmar

- Que el LED físico esté apagado.
- Que la cámara haya inicializado solo porque el servidor responde HTTP 200.
- Que la placa esté "validada" solo porque el FTDI esté en COM11.

---

## 14. Criterios de aceptación

| Criterio | Resultado | Evidencia |
|---|---|---|
| Web arranca en IDLE | **PASS** | A2, A3, A4 |
| Modo facial no se inicia solo | **PASS** | A6, B5 |
| Entrenamiento facial no se inicia solo | **PASS** | B6 |
| Inferencia emocional no se inicia sola | **PASS** | B6 |
| Entrenamiento emocional no se inicia solo | **PASS** | B6 |
| Video permanece OFF | **PASS** | B3, B4 |
| Cámara no se inicializa al cargar | **PASS** | A5 (0 frames) |
| Sin procesos huérfanos de cámara | **PASS** | auditoría Fase G |
| GPIO4 con propietario único | **PASS** | D3 |
| Sin activación automática de GPIO4 | **PASS** | D1, D2, D4 |
| Origen del parpadeo identificado | **NOT TESTED** | requiere placa |
| LED rojo identificado con evidencia | **FAIL** (NOT IDENTIFIED) | falta evidencia física |
| Log persistente en el PC | **PASS** | E2, E3, E4 |
| Log JSONL válido | **PASS** | E5, E6 |
| Rotación de log | **PASS** | prueba con umbral 4 KB |
| Sin imágenes en logs | **PASS** | E7 |
| Nada guardado en la ESP32-CAM | **PASS** | E3 (`solo_en_pc`) |
| Pruebas de regresión | **PASS** | 32/32 |
| Firmware no flasheado | **PASS** | sin escrituras |
| Placa no reiniciada | **PASS** | desconectada toda la misión |
| Flash de la placa no escrito | **PASS** | sin escrituras |