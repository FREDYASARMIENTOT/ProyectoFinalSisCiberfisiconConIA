# CAPTURA — CONCURRENCIA, 10 FRAMES Y ARRANQUE — 2026-11-08

| Campo | Valor |
|---|---|
| Firmware | `esp32cam_capture_recovery` (sin reflash) |
| Puerto | COM11 |
| Inicialización | ✅ `esp_camera_init(VGA) -> ESP_OK` |
| PID | `0x3660` |
| Frames consecutivos válidos | **10/10** |
| Resolución | 640×480 |
| Mutex de instancia | ✅ activo |
| UI de captura | Abrió en F01; cerró por frames corruptos |
| Fotos nuevas aceptadas | **0** al cierre de este informe |
| Decisión de componentes | **Suspendida**: ver `NO COMPRAR / MEDIR` en `RESOURCE_DIAGNOSTIC_REPORT.md` |

---

## 1. Concurrencia Python/COM11

Se implementó `CaptureInstance` en `src/captura_facial.py`:

- Mutex nombrado de Windows: `Local\SisCiberfisicoCaptura_COM11`.
- Si otra instancia intenta abrir, falla con:
  `COM11 ya está siendo utilizado por otra instancia de captura.`
- Log local: `logs/capture_instance.json` con PID, inicio, puerto y estado.

Prueba sin abrir COM11:

```
A acquired
B blocked: COM11 ya está siendo utilizado por otra instancia de captura.
A released
```

En la app se observaron **dos PIDs** (`22776` padre y `8296` hijo), pero el log del mutex muestra **solo al hijo 8296** como dueño. El padre es el lanzador del entorno virtual; **no abre COM11**. No hay dos lectores.

## 2. Parser JPEG

Cambios:

- Lectura exacta de la longitud declarada, sin `readline()` para el binario.
- Consumo explícito de `JPEG_END` después de cada frame.
- Validación de SOI/EOI y decodificación OpenCV.
- Reintento acotado (3 intentos) solo para frame corrupto, **sin reiniciar la placa**.
- Error con bytes declarados/recibidos y SOI/EOI.

## 3. Validación de 10 frames

Una sola sesión, un solo reset, sin reflash:

| # | Bytes | SOI/EOI | OpenCV | 640×480 | Tiempo |
|---|---|---|---|---|---|
| 1 | 14 926 | ✅ | ✅ | ✅ | 1.727 s |
| 2 | 14 855 | ✅ | ✅ | ✅ | 1.614 s |
| 3 | 14 814 | ✅ | ✅ | ✅ | 1.611 s |
| 4 | 15 740 | ✅ | ✅ | ✅ | 1.700 s |
| 5 | 17 058 | ✅ | ✅ | ✅ | 1.805 s |
| 6 | 16 989 | ✅ | ✅ | ✅ | 1.794 s |
| 7 | 16 934 | ✅ | ✅ | ✅ | 1.867 s |
| 8 | 15 667 | ✅ | ✅ | ✅ | 1.690 s |
| 9 | 16 826 | ✅ | ✅ | ✅ | 2.150 s |
| 10 | 16 907 | ✅ | ✅ | ✅ | 1.807 s |

**10/10 válidos.** OpenCV mostró 4 avisos `Corrupt JPEG data: premature end of data segment`, pero todos los frames decodificaron y mantuvieron 640×480. No se ignoró el aviso; no impidió la captura.

JSON: `evidence/firmware/OV3660_10FRAME_VALIDATION_2026-11-08.json`
SHA-256: `B17838215086AAC1E7465F027290B507CB5DAB8593196186EFCF536D5D80E114`

## 4. Interfaz

`scripts/start_capture.cmd` abrió una sola instancia:

- Rostro detectado por YuNet.
- Caja del rostro.
- Calidad 64/100, brillo 100, nitidez 28.
- Pose F01, 0/5 aceptadas.
- Mensaje: `CAPTURA: Pulsa C para capturar`.
- `Posicion correcta: puedes capturar`.

La captura es **manual**; no se enviaron teclas `C` automáticamente.

## 5. Diagnóstico de alimentación

- No se cambiaron cable, FTDI, jumper ni alimentación.
- No se midió 5 V/3V3; no hay multímetro en la sesión.
- La misma alimentación sostuvo **10 frames consecutivos** y la UI.
- No hay evidencia de caída de alimentación en esta sesión.
- Si la captura aborta con `CAMARA NO INICIALIZADA`, la primera prueba debe ser una fuente 5 V regulada, no comprar cámara/placa.

## 5. Intento de captura con UI

La UI abrió en F01 y mostró rostro/calidad, pero durante el preview aparecieron frames anómalos:

- Tamaños de 38 572, 56 335 y 59 115 bytes (muy superiores a los 14–18 KB normales).
- SOI `ffd8` correcto, pero EOI distinto de `ffd9`.
- `[WARN] frame corrupto (1/3)` y `ERROR: JPEG no decodificable`.
- La app terminó y no guardó fotos.

Se filtró el verbose para no imprimir binario y se añadió resincronización, pero la corrupción de frames persistió. **No es solo concurrencia/parser.**

## 6. Decisión de componentes

**Decisión revisada (P2-RESOURCE-04): `NO COMPRAR / MEDIR`.** La compra de fuente 5 V propuesta en este informe queda suspendida: el diagnóstico diferencial descartó host y GUI, pero no midió el framebuffer/heap del ESP32 ni la alimentación.

No comprar todavía:

- cinta FFC,
- módulo OV3660,
- placa ESP32-CAM.

Justificación:

- 10/10 frames válidos sin UI, pero corrupción al mantener preview/UI: el primer sospechoso es **alimentación/transmisión bajo carga**, no el sensor.
- No hay medición de 5 V/3V3; no se puede afirmar que la fuente sea la causa, pero es la prueba más barata y de mayor valor.
- Antes de comprar, si hay una fuente 5 V regulada prestada, probarla; si no, adquirir una.

Especificación mínima:

- Salida **5 V regulados**, **≥ 1 A** (preferible 2 A).
- Baja caída/ruido; terminales dupont o bornera compatibles.
- Usar con **VCC del FTDI desconectado**, GND común, TX/RX iguales; nunca 5 V al pin 3V3.
- No comprar cargadores USB genéricos sin especificación verificable.

Si con fuente estable siguen los frames corruptos: revisar FFC/contacto; solo después valorar OV3660. La placa se reemplaza solo si un módulo conocido falla en ella.

## 7. Estado

- La app se cerró tras los frames corruptos; no quedó proceso de captura.
- No se capturaron fotos en esta fase.
- Dataset final: solo la foto piloto existente.
- LBPH definitivo: no entrenado.
- Modelo piloto preservado.
- Captura de 65: **0/65**.
