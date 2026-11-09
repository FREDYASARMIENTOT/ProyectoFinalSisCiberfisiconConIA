# PHASE 2 READINESS — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | 🟠 **UI abrió; frames corruptos bajo preview; 0/65 nuevas** |
| Cámara | 10/10 frames sin UI; bajo UI aparecieron frames 38–59 KB sin EOI |
| Detector | YuNet ONNX (232 589 bytes) |
| Piloto | 1 foto F01 aceptada |
| LBPH | ✅ Piloto entrenado con 1 imagen; definitivo **no** |
| Firmware de captura | `esp32cam_capture_recovery` cargado y verificado |

---

## 1. Componentes implementados

| Archivo | Función | Estado |
|---|---|---|
| `src/detector_rostros.py` | YuNet, calidad, exposición, centrado, landmarks, aHash | ✅ |
| `src/captura_facial.py` | Serial, previsualización, 13 poses, pausa/revisión, CSV | ✅ |
| `src/preparar_dataset.py` | Recorte, gris, 200×200, split train/validation/test | ✅ |
| `src/entrenar_lbph.py` | LBPH protegido por `--confirm`, evalúa val+test | ✅ (no ejecutado) |
| `firmware/esp32cam_capture_ctrl/` | Comandos P/C/S | ✅ compilado IDE |
| `docs/FASE2_CAPTURA_FACIAL.md` | Guía y protocolo | ✅ |

## 2. Pruebas ejecutadas

| Prueba | Resultado |
|---|---|
| YuNet sobre foto real | ✅ 1 rostro, score 0.895 |
| `--check` COM11 | ✅ puerto presente, detector cargado |
| Piloto F01 one-shot | ✅ 1/1 aceptada, 14 816 bytes, 640×480 |
| Recorte de rostro | ✅ 200×200 |
| `metadata.csv` | ✅ cabecera + 1 fila; migrada a 19 columnas |
| Preparación piloto | ✅ 1 imagen 200×200, train=1 |
| Split train/validation/test | ✅ implementado por sesión+pose |
| Guard LBPH sin `--confirm` | ✅ bloqueado |
| Compilación Arduino IDE | ✅ recuperación 373 269 bytes; binario 374 016; SHA `967D…B3DE` |
| Escritura app-only | ✅ 374 016 bytes en `0x10000`, hash verificado |
| Verificación `READY`/PID/frame | ✅ histórico 18 979 B; recuperación 16 928 B, 640×480 |
| Recuperación SCCB/PWDN | ⚠️ 1.er boot OK; 2.º boot `CAMARA NO INICIALIZADA` |
| Prueba 19:43 (reseat/cable) | ❌ OV3660 detectado; `W [380f]` (VTS), `I2C busy`, `0x20002` |
| Entrenamiento piloto | ✅ 1 imagen; modelo `ACC39B36…EC749`; sin validación |
| Concurrencia COM11 | ✅ mutex de instancia única + log PID/estado |
| Validación 10 frames | ✅ 10/10, 640×480; aviso OpenCV no bloqueante |
| Captura de 65 fotos | ⛔ 0/65; UI cerró por frames corruptos |
| Upload estándar IDE | ❌ No ejecutado: escribiría bootloader/particiones |

## 3. Estado de criterios P2

| ID | Criterio | Estado |
|---|---|---|
| P2-01 | Firmware compilado desde Arduino IDE | ✅ PASS |
| P2-02 | Firmware cargado y verificado | ✅ PASS (`READY`, PID, frame) |
| P2-03 | Previsualización de cámara | ⚠️ PARTIAL (ventana funcionó; init luego intermitente) |
| P2-04 | 13 poses capturadas | ⏳ NOT TESTED (solo F01 piloto) |
| P2-05 | 5 imágenes válidas por pose | ⏳ NOT TESTED (solo 1) |
| P2-06 | Originales preservados | ✅ PASS |
| P2-07 | Metadata completa | ⚠️ PARTIAL (1 fila) |
| P2-08 | Control de calidad | ✅ PASS (métricas implementadas) |
| P2-09 | Dataset separado sin fuga | ⚠️ PARTIAL (pipeline; split test implementado) |
| P2-10 | LBPH entrenado y guardado | ⏳ NOT TESTED (correcto: no entrenar aún) |
| P2-11 | Inferencia con datos independientes | ⏳ NOT TESTED |
| P2-12 | Métricas de evaluación | ⏳ NOT TESTED |
| P2-13 | Demostración visual | ⏳ NOT TESTED |
| P2-14 | Trazabilidad y documentación | ⚠️ PARTIAL |

## 4. Limitaciones

- El firmware actual solo envía un frame al arrancar; no permite previsualización/captura sucesiva.
- El Upload estándar de Arduino IDE escribiría bootloader/particiones; la app-only requiere operación auxiliar.
- **La cámara falla de forma intermitente** con `I2C hardware timeout`/SCCB; el mismo firmware ya funcionó. Revisar cinta/alimentación/cable antes de continuar.
- La foto del piloto es oscura/amarillenta; conviene mejorar la luz frontal para el dataset.
- Solo hay 1 muestra; **no se entrena LBPH**.
- El modelo YuNet se descargó localmente; no se envía nada a Internet.

## 5. Cambio de firmware solicitado

| Dato | Valor |
|---|---|
| Fuente | `firmware/esp32cam_capture_ctrl/esp32cam_capture_ctrl.ino` |
| Binario IDE | `firmware/esp32cam_capture_ctrl/build/esp32.esp32.esp32/esp32cam_capture_ctrl.ino.bin` |
| Tamaño | 373 424 bytes |
| SHA-256 | `B70703E7835A6242B5C6C7E701E2C74690F14C222A23BED43B45DC3514489433` |
| Offset | `0x10000` (solo app) |
| Borrado | No |
| Bootloader/particiones | Sin cambios con escritura app-only |
| Recuperación | `original_app0_2026-11-07.bin` |

**Solicitud:** autorizar la escritura **app-only** del binario compilado en la IDE para habilitar `P`/`C` y ejecutar la sesión completa.

## 6. Próximo paso

1. **Estabilizar el hardware**: desconectar USB, reseatar la cinta FFC, usar cable corto/puerto directo o hub alimentado.
2. Hacer **una sola** verificación de inicialización (`READY`, PID, frame).
3. Ejecutar la sesión guiada de 13 poses, **5 fotos aceptadas por pose** (65).
4. Revisar `metadata.csv`, rechazadas y distribución.
5. Preparar train/validation/test definitivo.
6. Solo entonces, entrenar LBPH y evaluar.
