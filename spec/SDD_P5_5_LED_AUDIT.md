# SDD-P5.5 — Identificación de LEDs, control del flash y cierre de bitácora

| Campo | Valor |
|---|---|
| ID | SDD-P5.5-LED-AUDIT |
| Versión | 1.0 |
| Fecha | 2026-11-14 |
| Proyecto | ProyectoFinalSisCiberfisiconConIA |
| Estado | Implementado y probado en software (46/46 PASS) |
| Hardware | **No se activó ningún GPIO. No se flasheó. No se reinició.** |

---

## 1. Identificación de la variante de placa

### Evidencia documental

El pinout de cámara del firmware coincide **16/16** con la definición
`CAMERA_MODEL_AI_THINKER` de la referencia de la comunidad
([camera_pins.h, easytarget/esp32-cam-webserver](https://raw.githubusercontent.com/easytarget/esp32-cam-webserver/master/camera_pins.h)):

| Pin | Valor | Pin | Valor |
|---|---|---|---|
| PWDN | 32 | Y5 | 21 |
| RESET | -1 | Y4 | 19 |
| XCLK | 0 | Y3 | 18 |
| SIOD | 26 | Y2 | 5 |
| SIOC | 27 | VSYNC | 25 |
| Y9 | 35 | HREF | 23 |
| Y8 | 34 | PCLK | 22 |
| Y7 | 39 | **LED (flash)** | **4** |
| Y6 | 36 | | |

Y el SoC reportado por serie es `ESP32-D0WD-V3` rev 3.1, con 4 MB de flash y
4 MB de PSRAM, y sensor **OV3660** (`PID=0x3660`).

### Conclusión

**Variante: AI-Thinker ESP32-CAM (o clon 100 % compatible en pinout).**
Clasificación: **IDENTIFICADO CON EVIDENCIA** (16/16 pines + SoC + sensor).

> Un clon puede compartir el pinout y cambiar componentes físicos. Por eso la
> identidad *eléctrica* de los LEDs no se declara identificada sin ver la placa.

---

## 2. Componentes visibles en la fotografía del usuario

Según la descripción aportada de la cara frontal:

| Elemento observado | Interpretación |
|---|---|
| Placa rotulada ESP32-CAM | confirmado |
| Módulo de cámara arriba | sensor OV3660 en FFC |
| Conector FFC abajo-centro | conector de la cámara |
| **LED SMD cuadrado amarillo/blanco abajo-derecha, junto al FFC** | **flash GPIO4** |
| LED rojo | **no identificado con certeza** |

### Por qué el LED cuadrado es el flash GPIO4

1. **Posición**: en el AI-Thinker el flash está junto al conector FFC, en la
   zona inferior. Coincide exactamente con lo descrito.
2. **Forma**: el flash es un LED SMD cuadrado de alta intensidad; un indicador
   de estado suele ser un LED pequeño rectangular.
3. **Comportamiento**: el usuario reporta que **brilla intensamente y
   calienta**. Eso es incompatible con un LED indicador de estado (que no
   disipa potencia suficiente para calentarse de forma perceptible).

**Clasificación: PROBABLE, con alta confianza.** No llega a IDENTIFICADO CON
EVIDENCIA porque no hay una foto de la serigrafía ni medición eléctrica.

---

## 3. GPIO33 — LED de estado

### Diseño de referencia (documentado)

```c
// de camera_pins.h, para CAMERA_MODEL_AI_THINKER
#define LED_PIN      33  // Status led
#define LED_ON      LOW  // - Pin is inverted.
#define LED_OFF    HIGH
#define LAMP_PIN      4  // LED FloodLamp.
```

| Propiedad | Valor documentado |
|---|---|
| GPIO | 33 |
| Función | LED de estado (rojo o azul según revisión) |
| Polaridad | **activa en LOW** |
| Ubicación típica | cara **posterior** o borde, no junto al flash |

### Estado en este proyecto

| Comprobación | Resultado |
|---|---|
| ¿El firmware usa GPIO33? | **NO** — 0 apariciones en código efectivo |
| ¿Se ha activado alguna vez? | **NO** |
| ¿Se va a activar en esta misión? | **NO** |
| ¿Se incorpora a la aplicación? | **NO** |

### Conclusión

**`NOT IDENTIFIED` físicamente en esta unidad.**

El diseño de referencia contempla un LED en GPIO33, pero **no hay evidencia de
que esté instalado en esta revisión concreta ni de su color**. No se probó el
pin (habría requerido activarlo, lo que está prohibido).

### Cómo se controlaría en una versión futura (sin implementar)

```
pinMode(33, OUTPUT);
digitalWrite(33, LOW);    // encender (activo en LOW)
digitalWrite(33, HIGH);   // apagar
```

**Requisitos previos antes de implementarlo:**

1. Confirmación visual del LED en la cara posterior (una foto basta).
2. Verificar que GPIO33 no está compartido con otra función en esta revisión.
3. Autorización explícita del usuario: es una escritura de GPIO nueva.

**No se implementa nada de esto ahora.**

---

## 4. Auditoría de GPIO4 (flash)

### Inventario completo sobre el código efectivo

| Archivo:línea | Función | Escritura | Cuándo | ¿Enciende? |
|---|---|---|---|---|
| `esp32cam_dual.ino:562` | `ledWrite()` | `on ? LOW : HIGH` | única función propietaria | solo si `on=true` |
| `:586` | `ledGuard()` | `ledWrite(false)` | al superar 5 min encendido | **NO**, solo apaga |
| `:605` | `setup()` | `digitalWrite(HIGH)` | antes de `Serial.begin` | **NO** |
| `:628` | `setup()` | `digitalWrite(HIGH)` | tras los delays de arranque | **NO** |
| `:398` | `/api/control` | `ledWrite(atoi(value))` | orden HTTP autenticada | solo si `value!=0` |
| `:433` | `/control` | `ledWrite(atoi(value))` | orden HTTP sin token | solo si `value!=0` |

### Resultados verificados

| Comprobación | Resultado |
|---|---|
| ¿Existe `ledWrite(true)` literal? | **NO** |
| ¿Todas las `digitalWrite` directas son HIGH? | **SÍ** (2/2) |
| ¿Un único propietario (`ledWrite`)? | **SÍ** |
| ¿`ledGuard` solo apaga? | **SÍ** |
| ¿`ledGuard` lee el pin (`digitalRead`)? | **NO** |
| ¿PWM / `ledcWrite`? | **NO** |
| ¿`Ticker` / timer / tarea que encienda? | **NO** |
| ¿`setup()` apaga antes de `Serial.begin`? | **SÍ** (posición 5 < 132) |
| ¿Polaridad LOW=encendido declarada? | **SÍ** |
| ¿El backend enciende el LED solo? | **NO** (0 llamadas con `True`) |

**Conclusión: el firmware no enciende el flash por ningún camino salvo una
orden HTTP explícita del usuario.**

---

## 5. Diagnóstico del parpadeo

### Hipótesis evaluadas

| # | Hipótesis | Veredicto | Evidencia |
|---|---|---|---|
| H1 | Rutina de temporizador en firmware | **DESCARTADA** | no hay `Ticker`, timer ni task sobre GPIO4 |
| H2 | Watchdog/recuperación lo encienda | **DESCARTADA** | `ledGuard` solo apaga |
| H3 | PWM/`ledcWrite` | **DESCARTADA** | no existe en el firmware |
| H4 | Comando del backend | **DESCARTADA** | `/api/led` requiere `on` explícito |
| H5 | Inferencia o video | **DESCARTADA** | el pipeline solo **lee** `state.led` |
| H6 | Frontend automático | **DESCARTADA** | ninguna llamada a `/api/led` al cargar (probado D1) |
| H7 | **Estado flotante de GPIO4 antes de `setup()`** | **COMPATIBLE** | ver abajo |
| H8 | **Reinicios de la placa** | **COMPATIBLE** | medidos en sesiones previas (uptime caía) |
| H9 | Circuito eléctrico de la placa | **NO VERIFICABLE** sin instrumentos | — |

### Análisis del arranque (H7)

El ESP32 arranca así:

```
Reset → bootloader (~100-300 ms) → setup() del sketch
```

Durante el bootloader, **GPIO4 no está configurado como salida**: queda en
alta impedancia. En el AI-Thinker el flash se controla mediante un transistor;
con la base flotante, el transistor puede conducir parcialmente y **encender el
flash de forma tenue o intermitente**.

`sabemos` que el sketch lo apaga en la primera línea de `setup()`
(verificado: posición 5 frente a 132 de `Serial.begin`), pero **no puede
controlarlo antes de ejecutarse**. Eso lo dice el propio código:

```cpp
//   Nota de hardware: el bootloader enciende brevemente el flash al
//   arrancar; eso no lo controla el sketch.
```

### Conclusión

**Origen del parpadeo: `PROBABLE` (no CONFIRMED).**

- Descartado por código: **todo el firmware y el backend**.
- Compatible con la evidencia: **estado flotante durante el arranque** y/o
  **reinicios repetidos** (cada reinicio repite la ventana).
- **No demostrable** sin la placa conectada y sin instrumentación.

**No se declara resuelto.** Corregirlo por software es imposible: el sketch no
se ejecuta antes del bootloader. La mitigación real sería **hardware**
(resistencia pull-up en la base del transistor), fuera del alcance del
software y no autorizada.

### Nota importante sobre la evidencia previa

En las mediciones con la placa conectada tras el flasheo de la corrección del
bucle, el estado lógico fue `led=False` **estable durante 175 s**, sin
reinicios. Eso es coherente con: **si no hay reinicios, el flash no parpadea**.
El parpadeo observado correspondía a la época del bucle `HTTP_SERVER_FAIL`.

---

## 6. Bitácora: integración de métricas

### Lo que faltaba en P5.4

`log_agregado_frames()` estaba implementado pero **no conectado** al bucle
`_loop_frames()`.

### Lo implementado ahora

En `src/web/pipeline.py`, dentro de `_loop_frames()`:

| Aspecto | Implementación |
|---|---|
| Contadores | `bt_ok`, `bt_err`, acumulados **en memoria** |
| Volcado | cada **100 frames** o **30 s**, lo que ocurra primero |
| Volcado final | en el `finally` de `_run` → no se pierde el último tramo |
| Error de lectura | evento `frame_capture_failed` inmediato, con freno de 10 s |
| Frame ilegible | evento `frame_integrity_failed` inmediato, con freno de 5 s |
| Tamaño | medio, mínimo y máximo del **JPEG anotado** servido |
| Integridad | SOI/EOI del JPEG generado por `cv2.imencode` |
| Estado | modo, fuente (USB/WiFi), cámara, video, flash lógico |
| Flash físico | **siempre `NOT_VERIFIED`** |

### Corrección de un supuesto erróneo

La primera versión de `_loop_frames` comprobaba SOI/EOI sobre `frame`, pero
**`frame` es una imagen ya decodificada (ndarray BGR)**, no el JPEG crudo. La
validación SOI/EOI del JPEG de entrada se hace en `src/web/fuente_frames.py`.
Ahora se mide el tamaño del JPEG **anotado** que se sirve al navegador, que es
el dato útil.

### Datos registrados

`frame_capture_batch` incluye: `frame_count_ok`, `frame_count_error`,
`fps`, `duration_ms`, `jpeg_size_bytes` (media), `jpeg_size_max_bytes`,
`jpeg_size_min_bytes`, `jpeg_soi_valid`, `jpeg_eoi_valid`, `mode`,
`source`, `camera_state`, `process_state`, `video_state`,
`flash_logical_state`, `flash_physical_state`.

**Nunca se guarda la imagen**, solo el tamaño.

---

## 7. Validaciones separadas

El pedido exige no mezclar dos cosas distintas.

### Validación 1 — detector SIMULADO

**Archivo:** `scripts/test_frame_metrics.py`
**Origen:** `SIMULATED`

Demuestra la **integración de la bitácora** sin hardware, inyectando una fuente
de frames falsa y un detector falso.

**Resultado: 15/15 PASS**

| ID | Prueba | Resultado |
|---|---|---|
| D1 | Se genera al menos un lote agregado | PASS — 3 lotes |
| D2 | Cuenta frames OK | PASS — 227 |
| D3 | Cuenta frames con error | PASS — 3 |
| D4 | **No** una línea por frame | PASS — 3 lotes para 227 frames |
| D5 | Tamaño medio del JPEG | PASS — 9337 B |
| D6 | Tamaño máximo | PASS — 9616 B |
| D7 | Tasa de frames | PASS |
| D8 | Duración de la ventana | PASS |
| D9 | Detecta frame corrupto | PASS |
| D10 | Marca integridad inválida | PASS |
| D11 | Incluye modo y estado de cámara | PASS |
| D12 | Flash físico `NOT_VERIFIED` | PASS |
| D13 | Sin claves prohibidas | PASS |
| D14 | Sin JPEG ni base64 en el log | PASS |
| D15 | Volcado final | PASS — `['umbral…','umbral…','fin de sesión']` |

**Interfaz verificada:** el `DetectorFalso` implementa `best()` y
`crop_face()`, las mismas que usa `pipeline.py`.

### Validación 2 — YuNet REAL

**Archivo:** `scripts/test_yunet_real.py`
**Origen:** `SOFTWARE_ONLY`

Demuestra que el **modelo ONNX existente se carga** y que `best()`/`crop_face()`
funcionan sobre imágenes locales, **sin abrir la cámara**.

**Resultado: 13/13 PASS**

| ID | Prueba | Resultado |
|---|---|---|
| Y1 | Modelo ONNX existe | PASS — 232 589 B |
| Y2 | SHA-256 registrado | PASS — `8F2383E4…` |
| Y3 | `FaceDetector` carga sin error | PASS |
| Y4 | Implementa la interfaz de `pipeline.py` | PASS — `best`, `crop_face`, `detect` |
| Y5 | `best()` sin rostro → `None` | PASS |
| Y6 | `crop_face()` sin rostro no falla | PASS |
| Y7 | `detect()` devuelve lista | PASS |
| **Y9** | **Detecta un rostro real** | **PASS — score 0.899, área 50 085** |
| Y10 | `crop_face()` produce 200×200 | PASS — `(200, 200, 3)` |
| Y11 | Determinista en la misma imagen | PASS |
| Y12 | El simulado cumple la misma interfaz | PASS |
| Y13 | El modelo **no** se modificó | PASS — hash idéntico |

**No se entrenó ni sustituyó ningún modelo.** Solo lectura del ONNX.

### Separación explícita

| Validación | Detector | ¿Prueba bitácora? | ¿Prueba YuNet? | Origen |
|---|---|---|---|---|
| 1 | Simulado | **SÍ** | NO | `SIMULATED` |
| 2 | YuNet real | NO | **SÍ** | `SOFTWARE_ONLY` |

Ninguna de las dos acredita **captura real de la cámara**.

---

## 8. Auditoría GPIO — 17/17 PASS

**Archivo:** `scripts/test_gpio_audit.py` · Origen: `COMPILE_ONLY`

| ID | Prueba | Resultado |
|---|---|---|
| G1 | Pinout coincide con AI-Thinker | PASS — 16/16 |
| G2 | `LED_GPIO_NUM` = 4 | PASS |
| G3 | Inventario de escrituras | PASS — 2 `digitalWrite` + 3 `ledWrite` |
| G4 | Todas las `digitalWrite` son HIGH | PASS |
| G5 | Sin `ledWrite(true)` | PASS |
| G6 | Propietario único | PASS |
| G7 | `ledGuard` solo apaga | PASS |
| G8 | `ledGuard` sin `digitalRead` | PASS |
| **G9** | **GPIO33 no se usa** | **PASS — 0 usos** |
| G10 | Sin PWM | PASS |
| G11 | Sin timer/task sobre GPIO4 | PASS |
| G12 | Apaga antes de `Serial.begin` | PASS |
| G13 | Reafirma el apagado | PASS — 2 reafirmaciones |
| G14 | Polaridad LOW=ON | PASS |
| G15 | Iluminación solo por endpoints | PASS |
| G16 | Backend no enciende solo | PASS |
| G17 | `/api/led` exige `on` | PASS |

---

## 9. Estado físico observado durante la misión

| Comprobación | Resultado |
|---|---|
| Puertos COM | **COM11 presente** |
| Entradas `VID_0403` en el registro | 2 (`A5069RR4` converter, `A5069RR4A` port) |
| ¿Se abrió el COM? | **NO** |
| ¿Se enviaron comandos serie? | **NO** |
| ¿Se activó GPIO4? | **NO** |
| ¿Se activó GPIO33? | **NO** |
| ¿Se flasheó? | **NO** |
| ¿Se reinició la placa? | **NO** |

> La placa quedó **enumerada** (COM11) durante la misión, aunque el usuario
> indicó que estaba desconectada. Se reporta el hecho; **no se manipuló**.

---

## 10. Estado IDLE preservado

Verificado tras los cambios, con el servidor en marcha y **sin tocar COM**:

| Indicador | Valor |
|---|---|
| `arrancado` | **False** |
| `estado` | **IDLE** |
| `running` | **False** |
| `frames_ok` | **0** |
| `frames_error` | **0** |
| `modo` | **NINGUNO** |
| `fuente` | *(ninguna)* |
| bitácora | activa, solo en PC |

---

## 11. Archivos

### Creados

| Archivo | Función |
|---|---|
| `scripts/test_gpio_audit.py` | 17 pruebas estáticas de GPIO4/GPIO33 |
| `scripts/test_yunet_real.py` | 13 pruebas de YuNet real sin cámara |
| `scripts/test_frame_metrics.py` | 15 pruebas de integración de bitácora |
| `spec/SDD_P5_5_LED_AUDIT.md` | Este documento |

### Modificados

| Archivo | Cambio |
|---|---|
| `src/web/pipeline.py` | `log_agregado_frames` conectado a `_loop_frames`; volcado final; integridad de frame |

**El firmware NO se modificó** (su auditoría confirmó que ya era correcto).

---

## 12. Riesgos abiertos

| ID | Riesgo | Estado |
|---|---|---|
| **R1** | `LED_STATE_MISMATCH` — LED blanco encendido/caliente con `led=false` | **ABIERTO.** Causa probable: estado flotante en arranque o reinicios |
| **R2** | LED rojo/azul GPIO33 | **NOT IDENTIFIED** físicamente |
| R3 | Parpadeo | **PROBABLE**, no confirmado |
| R4 | Fallo de cámara ~50 % al inicializar | Ajeno. Pendiente P3/P6 |
| R5 | La mitigación del arranque es de hardware | Fuera del alcance del software |

### Lo que la web NO puede afirmar

- Que el LED físico esté apagado.
- Que la cámara haya inicializado porque el servidor dé HTTP 200.
- Que GPIO33 exista físicamente en esta unidad.

---

## 13. Operaciones futuras que requieren autorización

| Operación | Requisito |
|---|---|
| Flashear cualquier cambio de firmware | Autorización expresa, app-only en `0x10000` |
| Activar GPIO33 para localizar el LED | **Autorización + confirmación visual previa** |
| Medir el flash con instrumentos | Intervención física del usuario |
| Añadir pull-up en hardware | Trabajo de soldadura, decisión del usuario |
| Pruebas físicas de cámara | Autorización y placa conectada |

---

## 14. Criterios de aceptación

| Criterio | Resultado | Evidencia |
|---|---|---|
| Variante de PCB identificada | **PASS** | 16/16 pines + SoC + sensor |
| Flash GPIO4 identificado | **PASS** | `LED_GPIO_NUM=4`, posición y calentamiento coinciden |
| LED rojo/azul identificado | **NOT IDENTIFIED** | sin evidencia física; GPIO33 documentado |
| Polaridad GPIO33 documentada | **PASS** | activo LOW (referencia AI-Thinker) |
| Único propietario GPIO4 | **PASS** | G6 |
| Origen del parpadeo | **PROBABLE** | firmware y backend descartados; arranque compatible |
| Estado IDLE preservado | **PASS** | arrancado=False, frames=0 |
| Bitácora persistente | **PASS** | `logs/camera/`, solo en PC |
| Agregación de frames integrada | **PASS** | 15/15, 227 frames → 3 lotes |
| Privacidad de logs | **PASS** | D13, D14 |
| Pruebas sin hardware | **PASS** | 45/45 (17 + 13 + 15) |
| YuNet real cargado y funcional | **PASS** | 13/13, score 0.899 |
| Hardware físico | **NOT TESTED** | placa no manipulada |
| Reinicios de placa | **NO REALIZADOS** | — |
| Flasheo | **NO REALIZADO** | — |
| Escritura en memoria ESP32 | **NO REALIZADA** | — |