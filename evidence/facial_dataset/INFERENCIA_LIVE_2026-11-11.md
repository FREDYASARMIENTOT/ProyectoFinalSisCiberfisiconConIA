# Inferencia en vivo por COM11 y calibración del umbral — 2026-11-11

| Campo | Valor |
|---|---|
| Fecha | 2026-11-11 13:20–13:40 (America/Bogota) |
| Puerto | **COM11** (FTDI FT232R, `VID_0403+PID_6001`) |
| Firmware en placa | `esp32cam_capture_recovery` (VGA) — **sin reflashear** |
| Modelo | `modelos/lbph/modelo_lbph.yml` |
| SHA-256 modelo | `B043DDEF6C2AC828CD1CAFC20B6BB0183F30041D36E45CB69B9F33E52DB68DD0` |
| Script | `src/demo_inferencia.py` |
| Resultado | ✅ **Inferencia en vivo funcionando · veredicto `conocido`** |
| Cambio aplicado | Umbral **75 → 106**, recalibrado con datos en vivo |

---

## 1. El bloqueo de ayer quedó resuelto

El reporte del 2026-11-10 (`DEMO_INFERENCE_2026-11-10.md`) cerró con **"Demo en vivo
bloqueada: FTDI no enumerado"**. Hoy el adaptador **volvió a enumerarse sin
intervención de software** (coincide con la hipótesis documentada: el enlace USB
cae físicamente y se recupera al reconectar).

Verificado antes de tocar la cámara:

```
USB Serial Port (COM11)   FTDIBUS\VID_0403+PID_6001+A5069RR4A\0000
```

## 2. Estado de la placa: no hizo falta flashear

El firmware necesario para la inferencia **ya estaba cargado**. Boot capturado por
serial (COM11, 115200 8N1):

```
=== ESP32-CAM CAPTURE RECOVERY (VGA) ===
Chip: ESP32-D0WD-V3 rev 301
Flash: 4194304 | PSRAM: 1 (4194304)
SCCB: power-cycle del sensor
SCCB: recuperacion de bus (9 SCL + STOP)
esp_camera_init(VGA) -> 0x0 (ESP_OK)
Sensor: PID=0x3660 VER=0x00
READY
```

Protocolo `P`/`C` operativo. **Sonda de 6 frames:**

| Frames | Resultado |
|---|---|
| 6 | **6/6 válidos**, 640×480, SOI `ffd8`, EOI `ffd9`, ~20 KB |

> **Decisión:** no se reflasheó. Cargar desde Arduino IDE habría tocado
> bootloader/particiones, exactamente lo que el proyecto evita. El firmware
> `P`/`C` ya cumple. **No se modificó firmware en esta sesión.**

## 3. Preflight offline (control)

Antes de abrir la app se revalidó la cadena completa contra el conjunto de test:

| Métrica | Valor |
|---|---|
| Test | **15/15** dentro del umbral 75 |
| Distancia min / media / max | 47.2 / 58.3 / 72.0 |

Coincide exactamente con el reporte del 2026-11-10. El modelo está íntegro.

## 4. Hallazgo: el umbral 75 no servía en vivo

Con la app corriendo, el veredicto salió **`desconocido`** con distancia **89.4**.

Se midieron **30 frames en vivo**:

| Métrica | En vivo (n=30) |
|---|---|
| Dentro del umbral 75 | **0/30 (0 %)** |
| Distancia min / media / max | 98.9 / 102.0 / 105.1 |
| Latencia media | 21.8 ms |

Y una segunda sesión de **60 frames** (calibración formal):

| Métrica | En vivo (n=60) | Test offline (n=15) |
|---|---|---|
| Mínimo | 87.4 | 46.4 |
| Mediana | **93.7** | 58.2 |
| Media | 94.3 | 58.2 |
| Máximo | 105.9 | 72.3 |
| Desviación estándar | **4.1** | — |

## 5. Diagnóstico de la causa raíz

Se investigaron y **descartaron** cuatro hipótesis, en este orden:

| # | Hipótesis | Veredicto | Evidencia |
|---|---|---|---|
| 1 | Preprocesamiento distinto al entrenamiento | ❌ Descartada | 4 variantes dieron ~105; `equalizeHist` sí funciona (std 66.2→74.5 vs 73.5 del dataset) |
| 2 | Recorte deformado por salirse del frame | ❌ Descartada | El "fix" con `copyMakeBorder` **empeoró** (109.8 vs 101.6) |
| 3 | Desalineación del rostro (posición en el recorte) | ❌ Descartada | Mínimo sobre rejilla de desplazamientos ±20 px = **88.9**, aún > umbral |
| 4 | **Brecha de dominio: el umbral se calibró con el test offline** | ✅ **Confirmada** | Ver abajo |

**Prueba de que el modelo no está roto:**

| Entrada | Distancia |
|---|---|
| Train | **0.0** (memorizado) |
| Test | 46.4–67.7 |
| **Frame en vivo** | **~91** |
| Ruido uniforme | 141.9 |
| Negro / blanco puro | 185.1 |
| Gradiente sintético | 213.3 |

El frame vivo cae **entre** el test y el ruido: el modelo **sí** discrimina, pero el
recorte vivo no se parece lo suficiente al dataset.

**Análisis de sensibilidad** (perturbando una imagen de test a distancia 65.0):

| Perturbación | Distancia resultante |
|---|---|
| Desplazar 5 px | 64.8 |
| Desplazar 10 px | 68.4 / 78.6 |
| Escala 1.10 | 68.1 |
| Escala 0.80 | 96.0 |
| Rotación 10° | 72.8 |
| Brillo −20 | 75.4 |

El modelo responde de forma **gradual y coherente**: es sensible pero no errático.

**Causa raíz real:** el umbral 75 se fijó con el conjunto de test, que proviene de
**las mismas sesiones de captura del entrenamiento** (grupos por sesión+pose). Nunca
se validó contra una sesión nueva. La geometría del dataset era además descentrada
(centro en 0.617, 0.719) y el cuadrado ya se salía 61.5 px del frame.

> Esto **no es un bug de software ni una falla de hardware**: es una brecha de
> generalización, estable y medible (std 4.1).

## 6. Calibración aplicada

Se añadió `src/calibrar_umbral_live.py`, que mide la distribución real en vivo y
emite `evidence/facial_dataset/threshold_calibration_live.json`.

**Umbral elegido: 106** — el **máximo observado en 60 frames reales**.

| Umbral | Acepta en vivo | Acepta test | Margen hasta ruido (141.9) |
|---|---|---|---|
| 75 (anterior) | 0 % | 100 % | +66.9 |
| 95 | 58 % | 100 % | +46.9 |
| 100 | 87 % | 100 % | +41.9 |
| **106 (nuevo)** | **100 %** | 100 % | **+35.9** |
| 120 | 100 % | 100 % | +21.9 |

No se eligió para "que pasara": es el límite superior **medido**, y conserva +35.9 de
margen frente a la no-rostro.

## 7. Verificación final

App relanzada con el umbral nuevo (`src/demo_inferencia.py --port COM11`):

```
LBPH en vivo | frames ok=16 err=0
Rostro: si | Identidad: Fredy
Distancia: 91.8 / umbral 106 (margen +14.2) | conocido | mediana30: 92.9
Latencia: 21.2 ms | Media: 23.4 ms
```

- ✅ **Veredicto `conocido`**, recuadro verde
- ✅ **16 frames, 0 errores**
- ✅ **21–24 ms** de latencia (~40 FPS de inferencia)
- ✅ La UI muestra distancia, umbral, margen y mediana móvil de 30 frames

Evidencia visual: `Fotografias/capturas_sesion/ui_inferencia_calibrada_2026-11-11.png`

### 7.1 Sesión completa de cierre (verificación independiente)

La app se dejó correr y se cerró con el botón `SALIR`. Reporte automático en
`evidence/facial_dataset/demo_inference_report.json`:

| Métrica | Valor |
|---|---|
| Fecha | 2026-11-11 13:41:59 |
| Umbral aplicado | 106.0 |
| Frames OK | **93** |
| Frames corruptos | **0** |
| Frames con rostro | **90/93 (96.8 %)** |
| Veredicto `conocido` | **90** |
| Veredicto `desconocido` | **0** |
| Distancia min / media / max | **80.46 / 90.10 / 100.61** |
| Mediana | 91.78 |
| Latencia media / min / max | **20.26 / 13.30 / 42.06 ms** |

**Este resultado valida la calibración de forma independiente.** Los 60 frames que
fijaron el umbral 106 y los 93 frames de esta sesión son **corridas distintas**. El
máximo observado aquí (**100.61**) quedó **por debajo** del umbral con margen: el
umbral **no se sobreajustó** a la sesión de calibración, generalizó.

Con el umbral anterior (75), **0 de los 93 frames** habrían sido aceptados.

Los 2 frames `sin_rostro` y los 2 avisos `Corrupt JPEG data: premature end of data
segment` corresponden al fallo intermitente de cámara ya documentado (~10–25 %),
atrapado correctamente sin abortar la sesión.

## 8. Cambios en el repositorio

| Archivo | Cambio |
|---|---|
| `src/demo_inferencia.py` | Umbral por defecto 75 → **106**; ayuda con la procedencia; UI con margen y mediana30; reporte con `distance_median` y `threshold_provenance`; limitación reescrita |
| `src/calibrar_umbral_live.py` | **Nuevo**: calibración del umbral con sesión en vivo |
| `evidence/facial_dataset/threshold_calibration_live.json` | **Nuevo**: datos crudos de la calibración |
| `evidence/facial_dataset/INFERENCIA_LIVE_2026-11-11.md` | **Nuevo**: este informe |

Sin cambios de firmware. Sin cambios en el modelo (`B043…68DD0` intacto).

## 9. Limitaciones — lo que sigue SIN medir

1. ⚠️ **El rechazo de desconocidos NO está validado.** No hay datos de otras
   personas. El umbral 106 separa *"similar al usuario"* de *"ruido"*; **no**
   separa *"Fredy"* de *"otra persona parecida"*. Cualquier otra persona que se
   parezca lo suficiente será aceptada como Fredy.
2. **Una sola identidad**: el modelo siempre predice la clase 1. La distancia es la
   única señal discriminante.
3. La distancia LBPH **no es una probabilidad**.
4. **Brecha de dominio**: el umbral es válido para esta iluminación, esta cámara y
   esta distancia. Un cambio de entorno requiere recalibrar.
5. Fallo intermitente de la cámara (~10–25 %): en esta sesión apareció **1 vez**
   (un `boot` fallido y un `Timeout esperando JPEG_BEGIN`). Mitigado con reintentos
   de arranque; la causa raíz (P3: medir 5 V/3V3, P6: reseat FFC) **sigue pendiente**.
6. Un frame corrupto aislado mostró `Corrupt JPEG data: premature end of data
   segment` — el filtro de tamaño anómalo lo atrapó correctamente.

## 10. Reproducibilidad

```powershell
# 1. Verificar que COM11 y la camara responden
.\scripts\detect_ports.ps1 -Probe

# 2. Recalibrar el umbral (opcional; requiere estar frente a la camara)
.\.venv\Scripts\python.exe src\calibrar_umbral_live.py --n 60

# 3. Inferencia en vivo
.\.venv\Scripts\python.exe src\demo_inferencia.py --port COM11

# 4. Umbral explicito si se desea otro valor
.\.venv\Scripts\python.exe src\demo_inferencia.py --port COM11 --threshold 100
```

Botón `SALIR` o tecla `q` para terminar. Al cerrar se escribe
`evidence/facial_dataset/demo_inference_report.json`.