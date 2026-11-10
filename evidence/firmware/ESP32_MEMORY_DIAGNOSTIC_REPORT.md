# ESP32 MEMORY DIAGNOSTIC REPORT — 2026-11-09

| Campo | Valor |
|---|---|
| Firmware diagnóstico | `esp32cam_mem_diag` |
| SHA-256 | `712C8F9E21294F706D5D1EF319DA681FB89E583FB94829B35DC00044B9FCF545` |
| Escritura | app-only en `0x10000`, verificada (`Hash of data verified`) |
| Rango escrito | `0x10000–0x6bfff` (solo app) |
| `erase_flash` | ❌ No ejecutado |
| Bootloader / particiones | ❌ No modificados |
| Sesión de medición | Única, 10 ciclos, sin enviar `P` ni `C` |
| Resultado | **10/10 framebuffers válidos; memoria estable** |
| Consecuencia | El JPEG **no** nace corrupto en la mayoría de ciclos |

---

## 1. Respuesta a la pregunta central

**¿El JPEG ya estaba corrupto dentro del framebuffer? En 10/10 ciclos medidos: NO.**

Los 10 framebuffers obtenidos por `esp_camera_fb_get()` tenían:

- SOI `FF D8` → `JPEG_SOI=PASS` en 10/10
- EOI `FF D9` → `JPEG_EOI=PASS` en 10/10
- 640×480 → `DIMS_640x480=PASS` en 10/10
- `FB_VALID=YES` en 10/10
- Longitudes: **13 760 – 18 764 bytes**

`SUMMARY OK_FRAMES=10 BAD_FRAMES=0`

## 2. Memoria: sin fuga, sin fragmentación, sin agotamiento

| Métrica | BOOT | INIT | FINAL |
|---|---|---|---|
| HEAP_FREE | 4 444 168 | 4 339 996 | 4 339 996 |
| HEAP_LARGEST | 4 128 756 | 4 128 756 | 4 128 756 |
| HEAP_MIN | 219 672 | 190 452 | 190 452 |
| PSRAM_FREE | 4 192 124 | 4 130 668 | 4 130 668 |
| PSRAM_LARGEST | 4 128 756 | 4 128 756 | 4 128 756 |
| STACK_FREE | 6 560 | 6 496 | 6 272 |

- `DELTA_HEAP_VS_BEFORE=0` y `DELTA_PSRAM_VS_BEFORE=0` en **los 10 ciclos**.
- `FB_GET=OK` y `FB_RETURN=CALLED` en 10/10; sin `NULL`, sin retención.
- Bloque contiguo mayor constante: **sin fragmentación**.

## 3. Prueba de comparación UART (2026-11-09, tras restaurar captura)

Se restauró `esp32cam_capture_recovery` (`967D…B3DE`) en `0x10000` y se ejecutó una sesión headless de 10 frames.

**Resultado: 9/10 válidos.**

| # | Declarado | Recibido | SOI | EOI | OpenCV | 640×480 | Lecturas | Tiempo |
|---|---|---|---|---|---|---|---|---|
| 1 | 17 812 | 17 812 | ffd8 | ffd9 | ✅ | ✅ | 4 | 2.043 s |
| 2 | 17 711 | 17 711 | ffd8 | ffd9 | ✅ | ✅ | 4 | 1.835 s |
| 3 | 17 856 | 17 856 | ffd8 | ffd9 | ✅ | ✅ | 4 | 1.881 s |
| 4 | 17 327 | 17 327 | ffd8 | ffd9 | ✅ | ✅ | 4 | 1.827 s |
| 5 | 17 918 | 17 918 | ffd8 | ffd9 | ✅ | ✅ | 4 | 1.878 s |
| 6 | 17 285 | 17 285 | ffd8 | ffd9 | ✅ | ✅ | 4 | 1.815 s |
| 7 | 17 540 | 17 540 | ffd8 | ffd9 | ✅ | ✅ | 4 | 1.929 s |
| 8 | 17 790 | 17 790 | ffd8 | ffd9 | ✅ | ✅ | 6 | 1.996 s |
| 9 | 17 678 | 17 678 | ffd8 | ffd9 | ✅ | ✅ | 4 | 2.041 s |
| 10 | **37 069** | **37 069** | ffd8 | **b21e** | ❌ | ❌ | 5 | 3.061 s |

### 3.1 Interpretación del frame 10

- La longitud declarada por el firmware (**37 069 B**) es **idéntica** a la recibida: **no hubo pérdida de bytes en la UART**.
- El tamaño es **~2,1× mayor** que los frames correctos (17 285–17 918 B).
- SOI correcto (`ffd8`) pero EOI incorrecto (`b21e`).
- Quedaron **80 bytes** en el búfer del puerto, con contenido binario de aspecto JPEG (`...JPEG_END` no presente, texto no imprimible).
- Las 5 lecturas seriales indican que el host siguió leyendo más allá del frame normal.

**El frame anómalo ya salió mal de la ESP32**: el firmware declaró esa longitud, así que el problema no es de recepción ni de parser.

## 4. Hechos vs. hipótesis

### Hechos
- Framebuffer íntegro en 10/10 ciclos aislados (sin transmisión).
- Heap/PSRAM estables, sin fugas ni fragmentación.
- UART: longitudes declarada y recibida **siempre coinciden** (10/10), incluido el frame corrupto.
- 1 de 10 frames de captura salió con longitud ~2× y EOI inválido.

### Hipótesis descartadas
- ❌ Corrupción dentro del framebuffer en los ciclos medidos.
- ❌ Fuga/agotamiento/fragmentación de heap o PSRAM.
- ❌ Framebuffer no liberado o doble liberación.
- ❌ Pérdida de bytes en la UART o parser desincronizado.
- ❌ Fuga de memoria en Python/OpenCV/GUI (P2-RESOURCE-04).

### Hipótesis vigentes
- ⏳ **Fallos intermitentes de adquisición/codificación JPEG en la ESP32** (el frame 10 nació mal).
- ⏳ **Alimentación inestable**: el envío por UART y la captura suben el consumo y pueden corromper un frame.
- ⏳ **Contacto FFC marginal** que se degrada con el uso continuado.
- ⏳ Temperatura/ruido eléctrico que empeora tras varios ciclos.

### Resultados negativos
- No se midió 5 V ni 3V3.
- El diagnóstico de memoria usó pocos ciclos y no reprodujo el fallo: no prueba estabilidad a largo plazo.
- No se conservan los frames corruptos (privacidad), así que no hay inspección byte a byte.

## 5. Qué falta

| Prueba | Variable única | Qué demostraría |
|---|---|---|
| P3 | Medir 5 V/3V3 durante captura y transmisión | Si hay caída de tensión al fallar |
| P4 | Fuente 5 V regulada, prestada si es posible | Aislar alimentación sin comprar |
| P5 | Repetir 20–30 frames y contar la tasa de fallo | Frecuencia real del problema |
| P6 | Reseatar FFC y repetir P5 | Si es contacto |

**Una variable por prueba.** No cambiar baud rate, cable, parser y fuente a la vez.

## 6. Estado del firmware instalado

✅ La placa tiene de nuevo **`esp32cam_capture_recovery`** (`967D…B3DE`), restaurado y verificado. La captura con `P`/`C` vuelve a estar disponible.

## 7. Decisión de compra

**`NO COMPRAR / MEDIR`.**

El framebuffer y la memoria están sanos y las longitudes de UART coinciden. El fallo es intermitente (~10 % en esta muestra) y compatible con alimentación/contacto, pero **no hay medición eléctrica** que lo confirme. No se justifica comprar fuente, FFC, módulo ni placa todavía.

## 8. Evidencia

- `evidence/firmware/ESP32_MEMORY_DIAGNOSTIC_SERIAL.log` — salida completa del diagnóstico.
- `evidence/firmware/ESP32_MEMORY_DIAGNOSTIC_METRICS.json` — métricas parseadas.
- `evidence/firmware/MEM_DIAG_FLASH_2026-11-09.log` — escritura del diagnóstico, verificada.
- `evidence/firmware/RESTORE_CAPTURE_FLASH_2026-11-09.log` — restauración del firmware de captura.
- `evidence/firmware/UART_COMPARE_HEADLESS_2026-11-09.json` — 10 frames con longitudes declarada/recibida.
- `evidence/compilation/COMPILE_MEM_DIAG_IDE_2026-11-09.md` — compilación y hashes.

## 9. Limitaciones

- Una sola sesión por firmware; tasa de fallo estimada con 10 frames (1 fallo).
- Sin medición eléctrica.
- El diagnóstico de memoria no reprodujo ningún frame corrupto, así que la comparación "framebuffer vs transmitido" en el **mismo** frame corrupto no se pudo hacer; se infiere de que la longitud declarada coincide.
- No se conservan imágenes por política de privacidad.