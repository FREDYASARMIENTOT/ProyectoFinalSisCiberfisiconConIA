# Fase 2 — Captura facial y dataset LBPH

| Campo | Valor |
|---|---|
| Estado | 🟡 **Infraestructura lista; dataset completo pendiente de firmware** |
| Cámara | OV3660, VGA 640×480, JPEG, COM11 |
| Persona | Fredy (`person_id=1`) |
| Detector | YuNet (`models/face_detection_yunet_2023mar.onnx`) |
| Entrenamiento | **Bloqueado** hasta verificar cantidad/calidad |

---

## 1. Estructura

```
Fotografias/
├── Fredy/
│   ├── originales/          # JPEG aceptados, sin recortes
│   ├── rechazadas/          # JPEG rechazados (se conservan)
│   ├── rostro_detectado/    # recortes 200×200
│   └── metadata.csv
├── dataset/
│   ├── train/
│   ├── validation/
│   └── test/
├── capturas_sesion/
└── reportes/
modelos/lbph/
src/
├── detector_rostros.py
├── captura_facial.py
├── preparar_dataset.py
└── entrenar_lbph.py
evidence/facial_dataset/
```

Las fotos y el modelo están **ignorados por Git** (privacidad). Solo se versionan código, documentación y reportes sin imágenes.

## 2. Protocolo actual y cambio propuesto

### Firmware actual (one-shot)

`esp32cam_vga_min_test` envía **un solo frame al arrancar**. Se puede usar con `--legacy-reset`, que reinicia la placa por cada foto. Sirve para el piloto, pero no para una sesión guiada de **65 fotos**.

### Firmware propuesto (captura por comando)

`firmware/esp32cam_capture_ctrl/esp32cam_capture_ctrl.ino`:

```
Host -> ESP32:  P\n (preview)   C\n (captura)   S\n (estado)
ESP32 -> Host:  JPEG_BEGIN <bytes>\n + <bytes> + \nJPEG_END\n
```

- Calienta 4 frames para estabilizar exposición.
- No usa Wi-Fi, SD, servo, LEDs ni reconocimiento.
- Mapa AI-Thinker validado en VGA el 2026-11-08.
- Compilado: **373 232 bytes**, SHA-256 `A949848BC31D6BF8DB1FBF52ED139755779E09700455387A7446376DD5951F9A`.
- **No flasheado**: requiere autorización.

### Por qué el cambio es mínimo

Solo agrega un `loop()` que espera `P`/`C` y reutiliza la captura ya validada. No toca Wi-Fi, particiones ni bootloader. Se cargaría **solo en `0x10000`**; la app original está en `original_app0_2026-11-07.bin`.

### Arduino IDE (2026-11-08 10:18)

- Sketch abierto y **compilado** desde la IDE: 373 269 bytes (11 %), globales 34 100 (10 %).
- Configuración verificada: ESP32 Dev Module, 4 MB, DIO, 40 MHz, Huge APP, **PSRAM Enabled**, Erase Disabled, **COM11**.
- Binario exportado: 373 424 bytes, SHA-256 `B70703E7835A6242B5C6C7E701E2C74690F14C222A23BED43B45DC3514489433`.
- **No se pulsó Subir**: el Upload estándar escribiría bootloader y tabla de particiones. Se usó una operación auxiliar **app-only** sobre `0x10000` con el binario exportado por la IDE.

### Carga app-only y verificación

- Escritura de 373 424 bytes en `0x10000`; hash verificado.
- `READY`, PID `0x3660` y frame de 18 979 bytes por comando `P`.
- La interfaz de captura abrió y mostró imagen/detección.
- **Fallo intermitente posterior:** `I2C hardware timeout`, `SCCB W [568e] fail`, `esp_camera_init 0xffffffff`. El mismo firmware ya había funcionado; no es un fallo de compilación.

### Estabilización física requerida

1. Desconectar USB y esperar 10 s.
2. Reseatar la cinta FFC (sin forzar, con la placa sin energía).
3. Usar cable USB corto en puerto directo; si hay hub alimentado o fuente 5 V ≥ 1 A, probarlo con GND común.
4. No hacer reinicios repetidos; avisar para **una sola** verificación.
5. No borrar flash ni tocar bootloader/particiones.

> **Prueba única 19:43:** el driver reconoce OV3660, pero falla el byte bajo de VTS (`0x380f`) con `I2C bus busy`; `esp_camera_init -> 0x20002`. No hay frame. Se requiere diagnóstico eléctrico/SCCB antes de capturar. Ver `OV3660_ELECTRICAL_DIAGNOSTIC_REPORT.md`.

> **19:58:** recuperación SCCB+PWDN compilada (`967D…B3DE`), pendiente de autorización app-only. Entrenamiento piloto LBPH ejecutado con **1 imagen** (`ACC39B36…EC749`); sin validación independiente. La captura de 65 fotos sigue bloqueada.

> **20:00:** recuperación cargada y verificada. **1.er boot:** `ESP_OK`, PID `0x3660`, JPEG 16 928 B 640×480. **2.º boot:** `CAMARA NO INICIALIZADA`. La UI abrió, pero falló el preview. No se capturaron fotos; no se declara estable.

> **20:12:** mutex/instancia única y parser corregidos; **10/10 frames** 640×480 en validación. UI abierta en F01, pero el preview produjo frames de 38–59 KB con SOI sin EOI y la app se cerró; **0/65**. Primera acción recomendada: fuente 5 V regulada, no cambiar cámara/placa.

## 3. Poses guiadas

| Código | Posición | Expresión | Luz |
|---|---|---|---|
| F01 | Frontal, mirada a cámara | neutral | normal |
| F02 | 15° izquierda | neutral | normal |
| F03 | 15° derecha | neutral | normal |
| F04 | 30° izquierda | neutral | normal |
| F05 | 30° derecha | neutral | normal |
| F06 | 45° izquierda | neutral | normal |
| F07 | 45° derecha | neutral | normal |
| F08 | Ligeramente arriba | neutral | normal |
| F09 | Ligeramente abajo | neutral | normal |
| F10 | Frontal con sonrisa natural | sonriente | normal |
| F11 | Frontal con expresión neutra | neutral | normal |
| F12 | Frontal con luz lateral | neutral | lateral |
| F13 | Frontal con luz normal | neutral | normal |

Objetivo inicial: **5 fotos aceptadas por pose**, 65 en total. Se pueden repetir las que no superen calidad. No forzar posturas.

## 4. Calidad

`detector_rostros.py` usa YuNet y calcula:

| Métrica | Umbral por defecto | Rechazo |
|---|---|---|
| Rostro detectado | — | `sin_rostro` |
| Ancho del rostro | ≥ 100 px | `rostro_pequeno` |
| Brillo medio | 35–225 | `muy_oscuro` / `muy_claro` |
| Pixeles oscuros | ≤ 50 % | `muy_oscuro` |
| Pixeles saturados | ≤ 30 % | `muy_claro` |
| Nitidez (Laplaciano) | ≥ 20 | `borroso` |
| Centrado | offset ≤ 0.30 | `fuera_de_encuadre` |
| Ojos/nariz/boca | 5 landmarks visibles | `ojos_boca_no_visibles` |
| Duplicado (aHash) | distancia > 4 | `duplicado` |

La interfaz muestra mensajes como “Acércate un poco”, “Centra el rostro”, “La imagen está desenfocada”, “Hay poca iluminación” o “Posición correcta: puedes capturar”.

El JPEG original **nunca se altera**. Los aceptados van a `originales/`; los rechazados a `rechazadas/`. El recorte se guarda aparte en `rostro_detectado/`. Las rechazadas no se borran: quedan con `accepted=false`, motivo y `quality_details` en `metadata.csv`.

## 5. Uso

```powershell
# Ver poses
.\.venv\Scripts\python.exe src\captura_facial.py --list-poses

# Verificar COM11 y detector (sin capturar)
.\.venv\Scripts\python.exe src\captura_facial.py --check --port COM11

# Sesión interactiva con firmware por comando
.\.venv\Scripts\python.exe src\captura_facial.py --port COM11 --shots 5

# Piloto con firmware one-shot actual (una foto)
.\.venv\Scripts\python.exe src\captura_facial.py --port COM11 --poses F01 --shots 1 --capture-now --legacy-reset --no-window

# Preparar dataset (sin entrenar)
.\.venv\Scripts\python.exe src\preparar_dataset.py

# Entrenar SOLO después de verificar (protegido)
.\.venv\Scripts\python.exe src\entrenar_lbph.py --confirm
```

Cada pose se detiene en **PREPARACION**: acomoda rostro/luz y pulsa **Enter**; luego captura con **C**. Al terminar, la app se detiene en **POSE COMPLETADA** y no avanza hasta que pulses **Enter**. Esto permite revisar la instrucción y controlar el ritmo.

Teclas en la ventana: `Enter` empezar/continuar, `c` capturar, `p` pausa/reanudar, `v` revisar, `n` terminar/siguiente, `r` repetir pose, `s` saltar, `f` finalizar, `q` salir.

## 6. Privacidad

- Solo Fredy, con autorización.
- Sin envío a Internet/nube.
- Sin reconocimiento facial ni plantillas en esta fase.
- Fotos y modelo fuera de Git.
- El dataset se puede borrar al terminar la asignatura.

## 7. Estado del piloto

- Se capturó **1 foto F01** con el firmware one-shot: `F2_20261108_080331_F01_01.jpg` (14 816 bytes, 640×480).
- YuNet detectó el rostro; calidad **55.5/100**; aceptada.
- Se guardó recorte 200×200 y una fila en `metadata.csv`.
- Se preparó un dataset piloto de 1 imagen en `Fotografias/capturas_sesion/pilot_dataset/`.
- **No se entrenó LBPH.**

## 8. Próximo paso

Autorizar el flasheo **solo de la app** `esp32cam_capture_ctrl` en `0x10000` para habilitar `P`/`C` y hacer la sesión completa de 13 poses.
