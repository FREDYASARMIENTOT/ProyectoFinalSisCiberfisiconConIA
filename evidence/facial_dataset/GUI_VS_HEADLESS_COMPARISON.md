# GUI vs HEADLESS — comparación de recursos — 2026-11-08

Sin fotografías ni datos biométricos. Mismo firmware (`esp32cam_capture_recovery`, SHA `967D…B3DE`), mismo puerto COM11, misma lógica de lectura (`SerialCamera.read_frame`), una sola sesión por modo.

| Indicador | Headless | GUI + YuNet |
|---|---|---|
| Frames solicitados | 10 | 10 |
| Frames válidos | **0** | **0** |
| Fallo en frame | 1 | 1 |
| Error | `Frame JPEG inválido: 34998/34998, EOI=888f` | `Timeout leyendo JPEG: 16668/16904` |
| Bytes declarados | 34 998 | 16 904 |
| Bytes recibidos | 34 998 | 16 668 |
| Bytes remanentes (`in_waiting`) | 32 | 0 |
| Lecturas seriales | 4 | 22 |
| Tiempo del frame | 2.95 s | 20.57 s |
| RSS inicial → final | 44 707 840 → 44 826 624 B | 53 628 928 → 53 669 888 B |
| Peak working set | 44 826 624 B | 53 669 888 B |
| Private Bytes | 569 937 920 B (sin cambio) | 572 092 416 B (sin cambio) |
| Handles | 303 → 303 | 385 → 385 |
| Threads Python | 1 | 1 |
| `tracemalloc` pico | 93 140 B | 50 769 B |
| RAM disponible Windows | 4.66 → 4.46 GB | 4.21 → 4.17 GB |
| Carga de memoria Windows | 86 % | 87 % |
| CPU del proceso (frame) | No registrada en frame fallido | No registrada en frame fallido |
| Red | No usada | No usada |

## Lectura

- **Ninguno de los dos modos produjo un frame válido.** El fallo aparece antes de que la GUI procese nada, así que no es un efecto de la interfaz.
- Los dos fallos son distintos: headless recibe la longitud exacta pero con cierre JPEG incorrecto; GUI recibe menos bytes de los declarados y agota el timeout. Ambos ocurren en el primer frame.
- El crecimiento de memoria del proceso es despreciable (+0.04 a +0.12 MB) y no se repite; no hay acumulación por iteración que explique el fallo.
- La CPU no se registró en el frame fallido: el harness solo la guardaba en frames válidos. Se documenta como dato no medido, no como cero.

## Limitación

Una sola muestra por modo. No demuestra estabilidad ni descarta fallos intermitentes. La memoria del ESP32 (heap/PSRAM) no se midió: el firmware instalado no expone esa telemetría.
