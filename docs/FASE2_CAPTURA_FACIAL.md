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
│   ├── originales/          # JPEG originales
│   ├── rostro_detectado/    # recortes 200×200
│   └── metadata.csv
├── dataset/
│   ├── train/
│   └── validation/
└── capturas_sesion/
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

`esp32cam_vga_min_test` envía **un solo frame al arrancar**. Se puede usar con `--legacy-reset`, que reinicia la placa por cada foto. Sirve para el piloto, pero no para una sesión guiada de 40–60 fotos.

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
| F10 | Frontal neutra | neutral | normal |
| F11 | Frontal sonriendo | sonriente | normal |
| F12 | Frontal con luz lateral | neutral | lateral |
| F13 | Frontal con luz normal | neutral | normal |

Objetivo inicial: **3–5 fotos aceptadas por pose**, 40–60 en total. No forzar posturas.

## 4. Calidad

`detector_rostros.py` usa YuNet y calcula:

| Métrica | Umbral por defecto | Rechazo |
|---|---|---|
| Rostro detectado | — | `sin_rostro` |
| Ancho del rostro | ≥ 100 px | `rostro_pequeno` |
| Brillo medio | 35–225 | `muy_oscuro` / `muy_claro` |
| Nitidez (Laplaciano) | ≥ 20 | `borroso` |
| Duplicado (aHash) | distancia > 4 | `duplicado` |

El JPEG original **nunca se altera**. El recorte se guarda aparte en `rostro_detectado/`. Las rechazadas no se borran: quedan con `accepted=false` y motivo en `metadata.csv`.

## 5. Uso

```powershell
# Ver poses
.\.venv\Scripts\python.exe src\captura_facial.py --list-poses

# Verificar COM11 y detector (sin capturar)
.\.venv\Scripts\python.exe src\captura_facial.py --check --port COM11

# Sesión interactiva con firmware por comando
.\.venv\Scripts\python.exe src\captura_facial.py --port COM11 --shots 3

# Piloto con firmware one-shot actual (una foto)
.\.venv\Scripts\python.exe src\captura_facial.py --port COM11 --poses F01 --shots 1 --capture-now --legacy-reset --no-window

# Preparar dataset (sin entrenar)
.\.venv\Scripts\python.exe src\preparar_dataset.py

# Entrenar SOLO después de verificar (protegido)
.\.venv\Scripts\python.exe src\entrenar_lbph.py --confirm
```

Teclas en la ventana: `c` capturar, `n` siguiente pose, `r` repetir, `s` saltar, `q` salir.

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
