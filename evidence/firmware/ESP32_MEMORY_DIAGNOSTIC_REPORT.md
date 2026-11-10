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
| Conclusión principal | **El JPEG NO está corrupto dentro de la ESP32** |

---

## 1. Respuesta a la pregunta central

**¿El JPEG ya estaba corrupto dentro del framebuffer? NO.**

Los 10 framebuffers obtenidos por `esp_camera_fb_get()` tenían:

- SOI `FF D8` → `JPEG_SOI=PASS` en 10/10
- EOI `FF D9` → `JPEG_EOI=PASS` en 10/10
- 640×480 → `DIMS_640x480=PASS` en 10/10
- `FB_VALID=YES` en 10/10
- Longitudes coherentes: **13 760 – 18 764 bytes**

`SUMMARY OK_FRAMES=10 BAD_FRAMES=0`

Por tanto, **la corrupción observada en el host ocurre después del framebuffer**, es decir, en la transmisión UART/FTDI o en su recepción.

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
- El heap mínimo histórico (190 452 B) corresponde al arranque del driver, no a una caída progresiva.
- No hay `FB_GET=NULL` en ningún ciclo: nunca faltó memoria para el framebuffer.
- El bloque contiguo mayor permanece en 4 128 756 B: **sin fragmentación**.
- `STACK_FREE` baja de 6 496 a 6 272 B una sola vez y se estabiliza: uso normal de pila, no crecimiento sostenido.

**No hay evidencia de fuga, retención ni fragmentación de heap/PSRAM.**

## 3. Framebuffer: ciclo de vida correcto

- `FB_GET=OK` en 10/10; `FB_RETURN=CALLED` en 10/10.
- Tras devolver el framebuffer, heap y PSRAM vuelven exactamente al valor previo (`DELTA=0`).
- No se observó doble liberación, ni acceso tras devolver, ni retención.

El firmware diagnóstico no transmite bytes JPEG, así que este resultado **no puede atribuirse a la UART**.

## 4. Separación de capas

| Capa | Estado | Evidencia |
|---|---|---|
| Sensor OV3660 | ✅ Funciona | PID `0x3660`, `CAMERA_INIT=ESP_OK`, 10 frames |
| Framebuffer ESP32 | ✅ Íntegro | SOI/EOI/dims 10/10 |
| Heap / PSRAM | ✅ Estable | delta 0 en 10 ciclos |
| Liberación | ✅ Correcta | sin retención tras `fb_return` |
| **UART / FTDI / recepción host** | ❌ **Sospechosa** | El host recibió frames con EOI inválido o truncados |
| Alimentación | ⏳ **No medida** | Sin multímetro |

## 5. Hechos vs. hipótesis

### Hechos observados
- 10/10 framebuffers válidos, 640×480, con marcadores correctos.
- Heap y PSRAM sin variación entre ciclos; recuperación exacta tras liberar.
- La cámara inicializó al primer intento con `ESP_OK` en esta sesión.
- La escritura app-only se verificó por hash.

### Hipótesis descartadas
- ❌ Corrupción dentro del framebuffer ESP32.
- ❌ Fuga o agotamiento de heap interno.
- ❌ Fuga, agotamiento o fragmentación de PSRAM.
- ❌ Framebuffer no liberado o liberado dos veces.
- ❌ `fb_get` fallando por falta de memoria.
- ❌ Fuga de memoria en Python/OpenCV/GUI (ya descartada en P2-RESOURCE-04).

### Hipótesis vigentes
- ⏳ **Corrupción en la transmisión UART o en el FTDI** (la más probable ahora).
- ⏳ **Alimentación insuficiente durante la transmisión** (subida de consumo al enviar).
- ⏳ Pérdida de bytes por timeout o configuración del puerto en el host.

### Resultados negativos que deben conservarse
- No se midió tensión: 5 V y 3V3 siguen sin verificar.
- No se capturaron los bytes crudos del frame corrupto del host (no se guardan frames por privacidad).
- El diagnóstico no usa la recuperación SCCB/PWDN, así que no prueba que la inicialización sea estable entre reinicios.

## 6. Qué falta para cerrar el diagnóstico

El siguiente paso es **comparar la misma longitud en ambos extremos**:

1. El firmware de captura ya imprime `FRAME <len>` y `JPEG_BEGIN <len>`: esa es la longitud que sale de la ESP32.
2. El host debe registrar la longitud declarada y la recibida (ya implementado en `scripts/diagnostic_camera_resources.py`).
3. Si la longitud declarada coincide con el framebuffer válido y el host recibe bytes distintos o truncados → **UART/FTDI/alimentación**.

Pruebas concretas, una variable a la vez:

| Prueba | Variable única | Qué demostraría |
|---|---|---|
| P1 | Repetir headless 10 frames con el firmware de captura | Frecuencia real del fallo en UART |
| P2 | Comparar `FRAME <len>` con bytes recibidos | Si se pierden bytes o se corrompen |
| P3 | Medir 5 V/3V3 durante la transmisión | Si hay caída al transmitir |
| P4 | Fuente 5 V regulada (prestada primero) | Aislar alimentación sin comprar |

No se recomienda cambiar el baud rate, el cableado ni el parser al mismo tiempo.

## 7. Estado del firmware instalado

⚠️ **La placa tiene ahora `esp32cam_mem_diag`, no el firmware de captura.**

- Para volver a capturar hay que reescribir `evidence/compilation/esp32cam_capture_recovery_2026-11-08.bin` (SHA `967D…B3DE`) en `0x10000`.
- El firmware de diagnóstico **no** implementa `P`/`C`, así que la captura facial no funciona con él.
- El respaldo completo de flash y la app original siguen intactos.

## 8. Evidencia

- `evidence/firmware/ESP32_MEMORY_DIAGNOSTIC_SERIAL.log` (134 líneas, salida completa).
- `evidence/firmware/ESP32_MEMORY_DIAGNOSTIC_METRICS.json` (métricas parseadas).
- `evidence/firmware/MEM_DIAG_FLASH_2026-11-09.log` (escritura verificada).
- `evidence/compilation/COMPILE_MEM_DIAG_IDE_2026-11-09.md` (compilación y hashes).
- `evidence/compilation/esp32cam_mem_diag_2026-11-09.bin` (binario versionado).

## 9. Limitaciones

- Una sola sesión; no demuestra estabilidad entre reinicios.
- No se midió alimentación.
- No se comparó byte a byte el frame recibido por el host contra el framebuffer ESP32 (no se conservan imágenes).
- El diagnóstico no puede descartar que un frame concreto salga corrupto de fábrica de forma intermitente; solo demuestra que 10 consecutivos fueron íntegros.

## 10. Recomendación

1. **No comprar** fuente, FFC, módulo OV3660 ni placa todavía.
2. Volver a cargar el firmware de captura (autorización aparte) y ejecutar P1/P2 para localizar la pérdida en la UART.
3. Medir 5 V/3V3 si hay multímetro disponible (P3).
4. Solo si P1–P3 apuntan a alimentación, probar fuente regulada prestada antes de comprar.