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

## 4. Prueba P5 — tasa de fallo con 30 frames (2026-11-09 22:46)

Segunda sesión headless, buscando la frecuencia real del fallo.

**Resultado: 3/4 válidos antes del primer fallo.**

| # | Declarado | Recibido | EOI | OpenCV | Lecturas | Tiempo |
|---|---|---|---|---|---|---|
| 1 | 18 022 | 18 022 | `ffd9` ✅ | ✅ | 4 | 1.988 s |
| 2 | 18 236 | 18 236 | `ffd9` ✅ | ✅ | 4 | 1.872 s |
| 3 | 18 587 | 18 587 | `ffd9` ✅ | ✅ | 4 | 2.044 s |
| 4 | 18 656 | 18 656 | **`005f`** ❌ | ❌ | 4 | 2.283 s |

### 4.1 Observaciones del frame corrupto

- Longitud declarada = recibida (**18 656 B**): la UART no pierde bytes.
- **4 037 bytes residuales** en el búfer del puerto tras el frame.
- El residuo contiene un patrón **repetido** (`QDmL&m%+-$%%0x5 0q7qI1M8![jd%` aparece varias veces): datos JPEG reenviados o desbordados, **no ruido aleatorio**.
- Memoria del host estable: handles 303→303, private +0.8 MB, RAM del sistema sin presión.

### 4.2 Tasas observadas

| Sesión | Frames | Válidos | Tasa de fallo |
|---|---|---|---|
| Comparación UART | 10 | 9 | ~10 % |
| P5 | 4 | 3 | ~25 % |

El fallo aparece **entre el 3.º y el 10.º frame** en las dos sesiones. La tasa no es fija y empeora con la sesión.

## 6. Hechos vs. hipótesis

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

### Hechos (actualizados con P5)
- Framebuffer íntegro en 10/10 ciclos aislados (sin transmisión).
- Heap/PSRAM estables, sin fugas ni fragmentación.
- UART: longitudes declarada y recibida **siempre coinciden** (14/14 frames entre las dos sesiones).
- Fallo intermitente **y creciente**: 1/10 en la primera sesión, 1/4 en la segunda.
- El frame corrupto de P5 quedó **truncado internamente** (EOI a mitad) y dejó 4 037 B residuales con un patrón **repetido**, no aleatorio.

### Hipótesis descartadas
- ❌ Corrupción dentro del framebuffer en los ciclos medidos aislados.
- ❌ Fuga/agotamiento/fragmentación de heap o PSRAM.
- ❌ Framebuffer no liberado o doble liberación.
- ❌ Pérdida de bytes en la UART o parser desincronizado.
- ❌ Fuga de memoria en Python/OpenCV/GUI (P2-RESOURCE-04).
- ❌ Memoria del host como causa (handles 303→303, private +0.8 MB).

### Hipótesis vigentes
- ⏳ **Alimentación inestable durante captura/transmisión** (la más probable sin medición).
- ⏳ **Contacto FFC marginal** que se degrada con el uso continuado en la misma sesión.
- ⏳ Degradación térmica o eléctrica progresiva: la tasa empeora con los ciclos.
- ⏳ Fallo del driver/sensor al reencodar JPEG de forma intermitente.

### Resultados negativos
- No se midió 5 V ni 3V3.
- El diagnóstico de memoria (sin transmisión) **no reprodujo** ningún frame corrupto: no se pudo comparar el mismo frame en ambos lados.
- No se conservan los frames corruptos (privacidad), así que no hay inspección byte a byte del JPEG completo.
- La placa no se reinició entre sesiones, así que no se distingue degradación por sesión de degradación por arranque.

## 7. Qué falta

| Prueba | Variable única | Qué demostraría | Estado |
|---|---|---|---|
| P3 | Medir 5 V/3V3 durante la captura | Si hay caída de tensión al fallar | ⛔ Requiere multímetro |
| P4 | Fuente 5 V regulada (prestada primero) | Aislar alimentación sin comprar | ⏳ Pendiente |
| P5 | 20–30 frames para la tasa de fallo | Frecuencia real | ✅ Ejecutada (falló en frame 4) |
| P6 | Reseatar FFC y repetir P5 | Si es contacto | ⏳ Pendiente |
| P7 | Repetir P5 tras un arranque en frío | Degradación por sesión vs por arranque | ⏳ Pendiente |

**Una variable por prueba.** No cambiar baud rate, cable, parser y fuente a la vez.

## 8. Estado del firmware instalado

✅ La placa tiene de nuevo **`esp32cam_capture_recovery`** (`967D…B3DE`), restaurado y verificado. La captura con `P`/`C` vuelve a estar disponible.

## 9. Decisión de compra

**`NO COMPRAR / MEDIR`.**

El framebuffer y la memoria están sanos, y la UART no pierde bytes: el frame corrupto **ya sale mal de la ESP32**. El fallo es intermitente y creciente (10 % → 25 %), compatible con alimentación o contacto, pero **no hay medición eléctrica** que lo confirme.

**La captura de 65 fotografías no es fiable en este estado**: con tasas de fallo del 10–25 % se perderían capturas de forma impredecible. Antes de capturar hay que medir tensión (P3) y/o reseatar la FFC (P6).

## 10. Evidencia

- `evidence/firmware/ESP32_MEMORY_DIAGNOSTIC_SERIAL.log` — salida completa del diagnóstico (10 ciclos íntegros).
- `evidence/firmware/ESP32_MEMORY_DIAGNOSTIC_METRICS.json` — métricas de heap/PSRAM y framebuffer.
- `evidence/firmware/MEM_DIAG_FLASH_2026-11-09.log` — escritura del diagnóstico, verificada.
- `evidence/firmware/RESTORE_CAPTURE_FLASH_2026-11-09.log` — restauración del firmware de captura.
- `evidence/firmware/UART_COMPARE_HEADLESS_2026-11-09.json` — 10 frames (9 válidos).
- `evidence/firmware/P5_FAILURE_RATE_30FRAMES_2026-11-09.json` — P5: 3/4 válidos.
- `evidence/compilation/COMPILE_MEM_DIAG_IDE_2026-11-09.md` — compilación y hashes.

## 11. Limitaciones

- Dos sesiones headless; el fallo apareció en el frame 4 y en el 10 respectivamente.
- Sin medición eléctrica: la causa sigue sin confirmar.
- No se conservan imágenes por política de privacidad, así que no hay inspección byte a byte.
- P5 se detiene en el primer frame inválido, por lo que no mide la tasa en sesiones largas.
- El diagnóstico de memoria no reprodujo ningún frame corrupto, así que la comparación "framebuffer vs transmitido" en el **mismo** frame corrupto no se pudo hacer; se infiere de que la longitud declarada coincide.