# TRACEABILITY MATRIX — Matriz de trazabilidad

| Campo | Valor |
|---|---|
| Versión | 0.1 |
| Fecha | 2026-11-07 |
| Regla | Toda fila debe poder recorrerse en ambos sentidos: requisito → prueba → evidencia |

---

## 1. Requisitos funcionales → criterio de aceptación

| Requisito | Descripción breve | CA asociado | Componente | Prueba prevista | Evidencia | Estado |
|---|---|---|---|---|---|---|
| RF-01 | Inicialización de cámara | CA-05 | Firmware `esp32cam` | Log de arranque + `/api/status` | `evidence/firmware/boot_*.log` | **FAIL** (`0x20004`; luego OV3660/`0x20002`) |
| RF-02 | Visualización de imágenes | CA-06 | Firmware `/stream`, `/capture` | `curl` + navegador | `evidence/camera/*.jpg` | BLOCKED |
| RF-03 | Recepción/procesamiento Python | CA-06, CA-07 | `python/camera`, `python/vision` | `test_camera_source.py` | `evidence/acceptance/CA-06_*` | NOT TESTED |
| RF-04 | Detección de rostros | CA-07 | `python/vision/detector.py` | `test_detector.py` | Imagen anotada + log | NOT TESTED |
| RF-05 | Entrenamiento del modelo | CA-08 | `python/recognition/trainer.py` | `test_trainer.py` | `models/` + reporte | NOT TESTED |
| RF-06 | Umbral autorizado/no reconocido | CA-08, CA-09 | `python/recognition/recognizer.py` | `test_threshold_policy.py` | Matriz de confusión | NOT TESTED |
| RF-07 | Decisión interpretable | CA-07, CA-12 | `python/twin/decision.py` | `test_decision.py` | Log con `reason` | NOT TESTED |
| RF-08 | Recepción de comandos Wi-Fi | CA-10 | Firmware `/api/control` | `test_device_client.py` | JSON de ACK | BLOCKED |
| RF-09 | Indicadores físicos | CA-11 | Firmware LED/servo | Prueba física | Video/foto | BLOCKED |
| RF-10 | Interfaz web de estado | CA-12 | `python/app/` | `test_api.py` + revisión | Captura UI | NOT TESTED |
| RF-11 | Estado de conexión | CA-13 | `python/twin/state.py` | `test_twin_state.py` | Snapshot JSON | NOT TESTED |
| RF-12 | Pérdida de comunicación | CA-13 | `python/communication` + watchdog | `test_watchdog.py` | Log de transición | NOT TESTED |
| RF-13 | Registro de eventos | CA-14 | `python/twin/event_log.py` | `test_event_log.py` | JSONL | NOT TESTED |
| RF-14 | Sincronización digital ↔ físico | CA-11, CA-12 | `python/twin/state.py` | `test_twin_state.py` | Snapshot con ACK | NOT TESTED |
| RF-15 | Telemetría `/api/status` | CA-10, CA-12 | Firmware | `curl` | JSON | BLOCKED |
| RF-16 | Configurabilidad | CA-03, CA-12 | `config/` + firmware | Inspección | Diff de config | NOT TESTED |
| RF-17 | Modo simulación | CA-07, CA-12 | `python/camera` | `test_simulation.py` | Snapshot `mode=simulation` | NOT TESTED |
| RF-18 | `device_id` y versión | CA-10 | Firmware | `curl` | JSON | BLOCKED |
| RF-19 | LEDs con resistencia y diagrama | CA-11 | Firmware + `docs/LED_WIRING.md` | Inspección + prueba física | Foto + diagrama | NOT TESTED |
| RF-20 | Identificación de placa y sensor | CA-02, CA-05 | Diagnóstico | `esptool` + PID | `HARDWARE_INVENTORY` | PARTIAL |
| RF-21 | Compatibilidad `/mjpeg` y `/control` | CA-06, CA-10 | Firmware | `curl` | Texto/JSON | BLOCKED |

## 2. Requisitos no funcionales → verificación

| Requisito | Métrica | Prueba | Evidencia | Estado |
|---|---|---|---|---|
| NFR-01 | Latencia p95 ≤ 1000 ms | `test_latency.py` (ACK) | `evidence/acceptance/latency_*.json` | NOT TESTED |
| NFR-02 | ≥ 5 FPS a 640×480 | Benchmark | `evidence/acceptance/fps_*.json` | NOT TESTED |
| NFR-03 | Reconexión ≤ 15 s | Simulación de caída | `evidence/acceptance/reconnect_*.log` | NOT TESTED |
| NFR-04 | RAM ≤ 1 GB | `psutil` / monitor | `evidence/acceptance/mem_*.json` | NOT TESTED |
| NFR-05 | Reproducibilidad | `pip freeze` + preflight | `requirements.txt`, `11_preflight.txt` | PARTIAL |
| NFR-06 | Privacidad | Revisión de `.gitignore` y dataset | Inspección | PARTIAL |
| NFR-07 | Modularidad | Revisión de estructura | `README.md` | PARTIAL |
| NFR-08 | Portabilidad | Prueba en venv limpio | Log de instalación | NOT TESTED |
| NFR-09 | Seguridad de endpoints | Prueba sin token / fuera de LAN | Log de rechazo 401 | NOT TESTED |
| NFR-10 | Trazabilidad de eventos | Revisión de JSONL | `logs/events_*.jsonl` | NOT TESTED |

## 3. Criterios de aceptación → evidencia

| CA | Evidencia mínima | Archivo esperado | Estado |
|---|---|---|---|
| CA-01 | Captura de dispositivo + PnP | `evidence/environment/03_usb_devices.txt` | **PASS** |
| CA-02 | JSON de puertos + placa | `evidence/environment/10_port_detection.json` | **PARTIAL** (modelo pendiente) |
| CA-03 | Log de compilación + `.bin` | `evidence/compilation/compile_esp32cam.log` | BLOCKED |
| CA-04 | Log de flash + arranque | `evidence/firmware/flash_esp32cam.log` | BLOCKED |
| CA-05 | Log de cámara | `evidence/firmware/boot_*.log` | ⚠️ **PARTIAL** — `0x20004` histórico; VGA `ESP_OK` validado (`PHASE1_FINAL_REPORT.md`); init intermitente (~10–25 %) sin causa raíz (P3/P6 pendientes) |
| CA-06 | JPEG + métricas | `evidence/camera/capture_*.jpg` | ✅ PASS (VGA 640×480; vivo 6/6 y 30/30 válidos) |
| CA-07 | Test + imagen anotada | `evidence/facial_dataset/INFERENCIA_LIVE_2026-11-11.md` | ✅ PASS |
| CA-08 | Matriz de confusión | `evidence/acceptance/CA-08_confusion.json` | ⚠️ NOT TESTED (una sola identidad: no hay matriz posible) |
| CA-09 | Matriz + umbral | `evidence/facial_dataset/threshold_calibration_live.json` | ⚠️ PARTIAL — umbral calibrado en vivo (106); **rechazo de desconocidos sin medir** |
| CA-10 | JSON de ACK | `evidence/acceptance/CA-10_ack.json` | BLOCKED |
| CA-11 | Video/foto del LED | `evidence/acceptance/CA-11_led.mp4` | BLOCKED |
| CA-12 | Captura de UI | `evidence/acceptance/CA-12_ui.png` | NOT TESTED |
| CA-13 | Log de transición | `evidence/acceptance/CA-13_watchdog.log` | NOT TESTED |
| CA-14 | Índice + hashes | `evidence/README.md` | PARTIAL |

## 4. Documentos → fase

| Documento | Fase | Estado |
|---|---|---|
| `PROJECT_BRIEF.md` | 3 | v0.1 |
| `REQUIREMENTS.md` | 2–3 | v0.1 |
| `ARCHITECTURE.md` | 4 | v0.1 |
| `HARDWARE_INVENTORY.md` | 1 | v0.1 |
| `ACCEPTANCE_TESTS.md` | 6–8 | v0.1 |
| `DECISIONS.md` | 3–4 | v0.1 |
| `IMPLEMENTATION_PLAN.md` | 0–9 | v0.1 |
| `TRACEABILITY_MATRIX.md` | 9 | v0.1 |
| `RISKS.md` | 0–9 | v0.1 |

## 5. Huecos detectados

1. **CA-01 cerrado** (ESP32 + FTDI reconocidos) y **CA-02 parcial** (puerto/chip identificados; falta confirmar modelo de placa con fotos).
2. **CA-03/04/06/10/11 sin evidencia**: dependen de compilar/cargar firmware y de resolver la cámara (R-17).
3. **CA-05 en FAIL**: primero `0x20004`; tras reconectar, OV3660 detectado y `0x20002` al configurar 1600×1200. No hay frame válido.
4. **CA-08/09 sin métricas**: requieren dataset autorizado y modelo entrenado.
5. **NFR-01/02/03 sin medición**: requieren pipeline implementado.
6. **Guía docente ausente**: puede introducir requisitos no cubiertos (R-01).

Estos huecos se cierran en las fases 5–8; no se declaran cumplidos por anticipado.

## 6. Criterios de cierre de Fase 1 (P1)

| ID | Criterio | Evidencia | Estado |
|---|---|---|---|
| P1-01 | Inventario de hardware | Pinout validado; modelo comercial no confirmado | ✅ PASS (limitación documentada) |
| P1-02 | Respaldo 64/64 | 64/64; 4 MB; SHA-256 | ✅ PASS |
| P1-03 | Integridad del respaldo | `254D91B5…61ADA` | ✅ PASS |
| P1-04 | Recuperabilidad | E1/E2 documentados; restauración no ejecutada | ✅ PASS (documentado) |
| P1-05 | Diagnóstico de cámara | OV3660 y `0x20002` identificados; VGA OK | ✅ PASS |
| P1-06 | Captura VGA | `camera_vga_test_2026-11-08_074719.jpg` | ✅ PASS |
| P1-07 | Estabilidad | Respaldo 64/64 + dos capturas; warning SCCB aislado | ✅ PASS |
| P1-08 | Trazabilidad | `PHASE1_FINAL_REPORT.md` + esta matriz | ✅ PASS |
| P1-09 | Seguridad | Sin erase; solo app0 autorizada | ✅ PASS |

## 7. Criterios de cámara

| ID | Criterio | Evidencia | Estado |
|---|---|---|---|
| P1-C01 | Identificación/pinout | Pinout funcional validado | ✅ PASS (modelo no confirmado) |
| P1-C02 | OV3660 inicializa | `ESP_OK`, PID `0x3660` | ✅ PASS |
| P1-C03 | Frame VGA 640×480 | `camera_vga_test_2026-11-08_074719.jpg` | ✅ PASS |
| P1-C04 | JPEG decodificable | OpenCV 640×480 | ✅ PASS |
| P1-C05 | Imagen guardada y mostrada | `face_capture_2026-11-08_074743.jpg` | ✅ PASS |
| P1-C06 | Sin escritura no autorizada | Historial | ✅ PASS |
| P1-C07 | Logs/config documentados | `CAMERA_HARDWARE_DIAGNOSIS_2026-11-08.md` | ✅ PASS |

## 8. Fase 2 — captura facial y dataset

| ID | Evidencia | Estado |
|---|---|---|
| P2-01 | `COMPILE_CAPTURE_CTRL_IDE_2026-11-08.md` | ✅ PASS (373 269 bytes) |
| P2-02 | `READY`, PID, frame | ✅ PASS (app-only) |
| P2-03 | UI abrió; init intermitente | ⚠️ PARTIAL |
| P2-04 | 13 poses | ✅ PASS (`LBPH_FINAL_TRAINING_REPORT.md`) |
| P2-05 | 5 por pose | ✅ PASS (86 aceptadas; objetivo 65) |
| P2-06 | `originales/` + `rechazadas/` | ✅ PASS (10 rechazadas conservadas) |
| P2-07 | `metadata.csv` (19 columnas) | ✅ PASS (86 aceptadas) |
| P2-08 | `src/detector_rostros.py` | ✅ PASS |
| P2-09 | `preparar_dataset.py` train/val/test | ✅ PASS (56/15/15, grupos sin fuga) |
| P2-10 | `entrenar_lbph.py --confirm` | ✅ PASS (`B043DDEF…68DD0`) |
| P2-11 | Inferencia independiente | ✅ PASS (`INFERENCIA_LIVE_2026-11-11.md`) |
| P2-12 | Métricas | ✅ PASS (15/15 test; vivo n=60 med=93.7; latencia 21–24 ms) |
| P2-13 | Demo visual | ✅ PASS (`ui_inferencia_calibrada_2026-11-11.png`) |
| P2-14 | `PHASE2_READINESS_2026-11-08.md` | ⚠️ PARTIAL (rechazo de desconocidos sin medir) |

## 9. USB/FTDI (P3.1)

| ID | Evidencia | Estado |
|---|---|---|
| USB-01 | `USB_RECOVERY_2026-11-08.md` | ✅ PASS |
| USB-02 | VID_0403/PID_6001 | ✅ PASS |
| USB-03 | Driver FTDI firmado | ✅ PASS |
| USB-04 | COM11 | ✅ PASS |
| USB-05 | Arduino IDE COM11 | ✅ PASS |
| USB-06 | COM11 | ✅ PASS |
| USB-07 | Lectura serial | ✅ USB; ❌ cámara |
| USB-08 | Sin flasheo | ✅ PASS |
| USB-09 | Sin tocar FFC | ✅ PASS |
| USB-10 | Informe | ✅ PASS |

## 10. Estabilización OV3660 (P2-HARDWARE)

| ID | Evidencia | Estado |
|---|---|---|
| HW-01 | `USB_RECOVERY_2026-11-08.md` | ✅ PASS |
| HW-02 | Medición 5 V | ⏳ PENDING |
| HW-03 | Medición 3V3 | ⏳ PENDING |
| HW-04 | Inspección FFC | ⏳ PENDING |
| HW-05 | `esp_camera_init` | ⚠️ PARTIAL (intermitente) |
| HW-06 | PID | ✅ PASS (1.er boot) |
| HW-07 | Frame | ✅ PASS (16 928 B) |
| HW-08 | 640×480 | ✅ PASS |
| HW-09 | SCCB | ⚠️ PARTIAL (no estable) |
| HW-10 | `OV3660_HARDWARE_STABILIZATION_REPORT.md` | ⚠️ PARTIAL |

## 11. Diagnóstico eléctrico/SCCB OV3660 (P2-HW-DIAG-03)

| ID | Evidencia | Estado |
|---|---|---|
| EDIAG-01 | `OV3660_ELECTRICAL_DIAGNOSTIC_REPORT.md` | ⛔ PENDING |
| EDIAG-02 | FT232R; modelo físico | ⚠️ PARTIAL |
| EDIAG-03 | Esquema de alimentación | ⛔ PENDING |
| EDIAG-04 | Puntos de medición | ⛔ PENDING |
| EDIAG-05 | 5 V | ⛔ NOT TESTED |
| EDIAG-06 | 3V3 | ⛔ NOT TESTED |
| EDIAG-07 | Config idéntica | ✅ PASS |
| EDIAG-08 | Causa | ⛔ PENDING |
| EDIAG-09 | Prueba correctiva | ⛔ PENDING |
| EDIAG-10 | Init VGA | ❌ FAIL |

## 12. Recuperación y entrenamiento (P2-RECOVERY-TRAIN)

| ID | Evidencia | Estado |
|---|---|---|
| REC-01 | COM11/UART | ✅ PASS |
| REC-02 | Diff de configuraciones | ✅ PASS |
| REC-03 | `OV3660_ELECTRICAL_DIAGNOSTIC_REPORT.md` | ✅ PASS |
| REC-04 | `COMPILE_RECOVERY_IDE_2026-11-08.md` | ✅ PASS (cargada) |
| REC-05 | Init VGA | ✅ PASS (10/10) |
| REC-06 | JPEG | ✅ PASS (10/10; aviso no bloqueante) |
| REC-07 | Interfaz | ⚠️ PARTIAL (abrió; frames corruptos) |
| RES-01 | `RESOURCE_DIAGNOSTIC_REPORT.md` | ✅ PASS (diagnóstico diferencial) |
| RES-02 | `GUI_VS_HEADLESS_COMPARISON.md` | ✅ PASS (headless y GUI fallan en frame 1) |
| RES-03 | Crecimiento RSS/Private/handles | ✅ PASS (sin crecimiento sostenido) |
| RES-04 | Heap/PSRAM ESP32 | ✅ PASS (medido: delta 0 en 10 ciclos) |
| RES-05 | Red en ruta de captura | ✅ PASS (no usada) |
| MEM-01 | Framebuffer íntegro dentro de la ESP32 | ✅ PASS (10/10 SOI/EOI, 640×480) |
| MEM-02 | Heap/PSRAM sin fuga ni fragmentación | ✅ PASS (delta 0) |
| MEM-03 | Liberación de framebuffer | ✅ PASS (sin retención) |
| MEM-04 | Localización de la corrupción | ✅ PASS (posterior al framebuffer: fallo nace en la ESP32) |
| MEM-05 | Comparación UART declarado vs recibido | ✅ PASS (`UART_COMPARE_HEADLESS_2026-11-09.json`: coinciden 10/10) |
| MEM-06 | Restauración del firmware de captura | ✅ PASS (app-only `967D…B3DE`, verificado) |
| MEM-07 | P5 tasa de fallo (30 frames) | ✅ PASS (`P5_FAILURE_RATE_30FRAMES_2026-11-09.json`: 3/4 válidos) |
| MEM-08 | Medición eléctrica 5 V/3V3 (P3) | ⛔ NOT TESTED (requiere multímetro) |
| MEM-09 | Reseat FFC y repetir P5 (P6) | ⏳ PENDING |
| SEC-01 | Auditoría de privacidad Git | ✅ PASS (`GIT_BIOMETRIC_PRIVACY_AUDIT.md`) |
| SEC-02 | Remediación de fotografías versionadas | ✅ RESUELTO (Opción A: conservar historial; sin cambios en archivos) |
| TR-01 | Metadata 1 foto | ✅ PASS |
| TR-02 | YuNet | ✅ PASS |
| TR-03 | `LBPH_PILOT_REPORT.md` | ✅ PASS |
| TR-04 | Modelo piloto | ✅ PASS |
| TR-05 | Captura 13 poses | ✅ PASS (13/13 completas) |
| TR-06 | 65 fotos | ✅ PASS (86 aceptadas) |
| TR-07 | Split | ✅ PASS (56/15/15 por sesión+pose) |
| TR-08 | LBPH final | ✅ PASS (`modelo_lbph.yml`, SHA `B043…68DD0`) |
| TR-09 | Inferencia | ⚠️ PARTIAL (100 % con 1 sola identidad; sin desconocidos) |
| TR-10 | Informes/hashes | ✅ PASS (`LBPH_FINAL_TRAINING_REPORT.md`) |
| TR-11 | Filtro de tamaño anómalo | ✅ PASS (10 frames corruptos rechazados) |
| TR-12 | UI con botones de ratón | ✅ PASS (clic verificado) |
