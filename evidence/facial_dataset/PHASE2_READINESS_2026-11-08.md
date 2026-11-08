# PHASE 2 READINESS — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | 🟡 **Infraestructura lista; dataset completo pendiente** |
| Cámara | OV3660 VGA 640×480, COM11 |
| Detector | YuNet ONNX (232 589 bytes) |
| Piloto | 1 foto F01 aceptada |
| LBPH | **No entrenado** (protegido por `--confirm` y mínimo 40) |
| Firmware de captura | Compilado, **no flasheado** |

---

## 1. Componentes implementados

| Archivo | Función | Estado |
|---|---|---|
| `src/detector_rostros.py` | YuNet, calidad, aHash, recorte | ✅ |
| `src/captura_facial.py` | Serial, previsualización, 13 poses, CSV | ✅ |
| `src/preparar_dataset.py` | Recorte, gris, 200×200, split por grupo | ✅ |
| `src/entrenar_lbph.py` | LBPH protegido por `--confirm` | ✅ (no ejecutado) |
| `firmware/esp32cam_capture_ctrl/` | Comandos P/C/S | ✅ compilado |
| `docs/FASE2_CAPTURA_FACIAL.md` | Guía y protocolo | ✅ |

## 2. Pruebas ejecutadas

| Prueba | Resultado |
|---|---|
| YuNet sobre foto real | ✅ 1 rostro, score 0.895 |
| `--check` COM11 | ✅ puerto presente, detector cargado |
| Piloto F01 one-shot | ✅ 1/1 aceptada, 14 816 bytes, 640×480 |
| Recorte de rostro | ✅ 200×200 |
| `metadata.csv` | ✅ cabecera + 1 fila completa |
| Preparación piloto | ✅ 1 imagen 200×200, train=1 |
| Guard LBPH sin `--confirm` | ✅ bloqueado |
| Compilación firmware P/C | ✅ 373 232 bytes, SHA `A949…1F9A` |

## 3. Estado de criterios P2

| ID | Criterio | Estado |
|---|---|---|
| P2-01 | Conexión ESP32 | ✅ PASS (COM11) |
| P2-02 | Captura JPEG | ✅ PASS (piloto 640×480) |
| P2-03 | Captura frontal | ✅ PASS (F01) |
| P2-04 | Ángulos | ⏳ NOT TESTED (solo F01) |
| P2-05 | Almacenamiento | ⚠️ PARTIAL (1 foto; faltan 40–60) |
| P2-06 | Metadatos | ⚠️ PARTIAL (cabecera + 1 fila) |
| P2-07 | Control de calidad | ✅ PASS (métricas y rechazos) |
| P2-08 | Integridad | ✅ PASS (original conservado) |
| P2-09 | Dataset LBPH | ⚠️ PARTIAL (pipeline probado con 1) |
| P2-10 | Trazabilidad | ⚠️ PARTIAL (este informe) |

## 4. Limitaciones

- El firmware actual solo envía un frame al arrancar; no permite previsualización/captura sucesiva.
- La foto del piloto es oscura/amarillenta; conviene mejorar la luz frontal para el dataset.
- Solo hay 1 muestra; **no se entrena LBPH**.
- El modelo YuNet se descargó localmente; no se envía nada a Internet.

## 5. Cambio de firmware solicitado

| Dato | Valor |
|---|---|
| Fuente | `firmware/esp32cam_capture_ctrl/esp32cam_capture_ctrl.ino` |
| Binario | `build/esp32cam_capture_ctrl/esp32cam_capture_ctrl.ino.bin` |
| Tamaño | 373 232 bytes |
| SHA-256 | `A949848BC31D6BF8DB1FBF52ED139755779E09700455387A7446376DD5951F9A` |
| Offset | `0x10000` (solo app) |
| Borrado | No |
| Bootloader/particiones | Sin cambios |
| Recuperación | `original_app0_2026-11-07.bin` |

**Solicitud:** autorizar el flasheo de esta app para habilitar `P`/`C` y ejecutar la sesión completa.

## 6. Próximo paso

1. Autorizar el flasheo de `esp32cam_capture_ctrl`.
2. Ejecutar la sesión guiada de 13 poses (3–5 fotos cada una).
3. Revisar `metadata.csv` y la distribución.
4. Preparar el dataset definitivo.
5. Solo entonces, evaluar si se entrena LBPH.
