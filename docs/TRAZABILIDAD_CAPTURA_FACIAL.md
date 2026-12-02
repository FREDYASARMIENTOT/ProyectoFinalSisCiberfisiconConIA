# Trazabilidad exhaustiva: inferencia facial, vista previa y captura real

**Fecha:** 2026-11-14
**Pregunta que responde:** «Al poner inferencia facial el video sigue con la vista
previa detenida (SDD-P5.4); ¿está funcionando la captura de mi rostro?»
**Método:** solo HTTP (GET/POST). NO se abrió COM11, NO se reinició la placa, NO
se usó DTR/RTS. Todo dato aquí es reproducible con los scripts citados.

---

## 1. Respuesta corta

| Pregunta | Respuesta | Evidencia |
|---|---|---|
| ¿Por qué la vista previa sigue detenida? | **Son dos botones independientes.** «Inferencia facial» arranca la captura; «Fotogramas» enciende la vista previa. Es el diseño SDD-P5.4: nada arranca solo. | T1, T3 |
| ¿Está funcionando la captura de mi rostro? | **No, hoy no.** `frames_ok=0` | T4 |
| ¿Por qué no? | **La placa se reinicia cada pocos segundos** (`uptime` 5-8 s), así que no entrega fotogramas de forma sostenida. | T5 |
| ¿El portal miente diciendo «sin rostro»? | **No.** Con 0 fotogramas muestra `verdict=sin_imagen`, no «sin rostro». | T3 conclusión 3 |

**Conclusión central:** la vista previa detenida **no es un fallo** (es el diseño).
La ausencia de captura **sí es un problema**, y su causa es el **reinicio cíclico
de la placa**, no el software del portal.

---

## 2. Los dos botones, explicados

```
┌─ Botón "Inferencia facial" ──────────────┐
│  POST /api/modo  {modo: INFERENCIA_FACIAL}│
│  selecciona el modo                       │
└───────────────────────────────────────────┘
                    │
                    ▼
┌─ Botón "INICIAR" ────────────────────────┐
│  POST /api/resume                         │
│  ARRANCA el hilo de captura e inferencia  │
└───────────────────────────────────────────┘
                    │
                    ▼
┌─ Botón "Fotogramas" (vista previa) ──────┐
│  carga <img src="/video">                 │
│  INDEPENDIENTE de la inferencia           │
└───────────────────────────────────────────┘
```

Por eso es **posible y normal** ver `Inferencia facial: SELECCIONADO` junto a
`Vista previa: OFF`. Activar la inferencia **no** enciende la vista previa.

**Corrección aplicada (2026-11-14):** antes, si el pipeline no corría, el backend
forzaba el modo a `NINGUNO` — el usuario elegía «Inferencia facial» y el panel
seguía diciendo «Ninguno», como si su clic no hiciera nada (observado en T1). Ahora
se distinguen **tres** estados por modo:

| Estado del panel | Significado |
|---|---|
| `ACTIVA` | modo elegido **y** proceso capturando |
| `SELECCIONADO (sin iniciar)` | modo elegido, proceso parado → falta pulsar INICIAR |
| `INACTIVA` / `INACTIVO` | no es el modo elegido |

Campos nuevos en `/api/status`: `modo.ejecutando` (bool) junto a `modo.activo`.

---

## 3. Trazabilidad paso a paso

Script: `scripts/trazabilidad_captura_facial.py`

| Paso | Acción | Observado | Veredicto |
|---|---|---|---|
| **T0** | Estado inicial | `estado=IDLE running=False modo=NINGUNO frames_ok=0` | ✅ Arranque en IDLE correcto |
| **T1** | Seleccionar INFERENCIA FACIAL | `ok=True modo_activo=INFERENCIA_FACIAL ejecutando=False` | ✅ **Corregido**: antes devolvía `NINGUNO` |
| **T2** | Pulsar INICIAR | `arrancado_ahora=True camara_estado=STARTING` | ✅ El pipeline arranca (esto es la captura) |
| **T3** | Estado de la vista previa | `_videoOn=False → stVideo=OFF` | ✅ Correcto hasta pulsar «Fotogramas» |
| **T4** | Contadores de captura (6 sondeos) | `frames_ok=0 frames_error=0` | ❌ **No hay captura** |
| **T5** | Estado de la placa | `uptime=8s camera.initialized=True/False` (alterna) | ❌ **Placa reiniciándose** |
| **T6** | `GET /video` del portal | `200`, `multipart/x-mixed-replace`, frame presente | ✅ El endpoint responde siempre |

---

## 4. Causa raíz de la falta de captura

Medición del `uptime` en el tiempo (`scripts/detectar_reinicios.py`):

```
[1] uptime=    7s   ← acaba de arrancar
[2] sin respuesta (0 B, 12 s)
[3] sin respuesta (0 B, 15 s)
[4] sin respuesta (0 B, 15 s)
[5] uptime=    3s   ← REINICIO DETECTADO
[6] uptime=   21s
```

**El `uptime` no crece de forma monótona: la placa se reinicia cada pocos
segundos.** Durante 12-15 s no responde a nada (ni `/api/status`).

### 4.1 Esto explica la luz blanca que observaste

El **bootloader del ESP32 enciende el flash GPIO4 al arrancar** (comportamiento
del chip, no del sketch). Si la placa se reinicia cada pocos segundos, la
secuencia visible es exactamente la que describiste:

> «la luz se mantiene encendida unos segundos, se apaga y vuelve a encenderse»

Eso **no es un GPIO4 dañado**: es el flash del bootloader repitiéndose en cada
reinicio. El firmware apaga el pin en cuanto toma el control (`setup()` L604-606),
pero el siguiente reinicio lo vuelve a encender.

### 4.2 Hipótesis de la causa (no confirmada sin medición)

**Alimentación insuficiente.** La placa se alimenta de los **5 V del FTDI**, que
no sostiene el pico de corriente del Wi-Fi + cámara → caída de tensión
(*brownout*) → reinicio. Es coherente con:
- `heap_free` estable (~208 KB) y `camera.initialized` que alterna True/False.
- Que a veces entregue un fotograma bueno y luego se caiga.
- La reaparición intermitente de COM11 (re-enumeración USB en cada reinicio).

---

## 5. Qué está verificado y qué no

| Afirmación | Estado |
|---|---|
| El firmware apaga el flash: `accepted=true`, `applied.led=false`, `/api/status led=false` | ✅ **Verificado por HTTP** (escenario D) |
| El portal envía `led=0` correctamente con `Connection: close` | ✅ **Verificado** (82 ms) |
| El portal nunca afirma «sin rostro» sin fotograma | ✅ **Verificado**: `verdict=sin_imagen` |
| El portal arranca en IDLE | ✅ **Verificado** (`estado=IDLE`, `modo=NINGUNO`) |
| La vista previa es un botón independiente | ✅ **Verificado** en código (L812-827) |
| **El flash se apaga físicamente al ordenarlo** | ⚠️ **NO verificado** — el pin recibe HIGH pero la placa se reinicia y el bootloader lo reenciende |
| **La captura del rostro funciona** | ❌ **NO** — `frames_ok=0` por los reinicios |

---

## 6. Pruebas creadas

| Script | Qué comprueba |
|---|---|
| `scripts/trazabilidad_captura_facial.py` | Flujo modo → INICIAR → vista previa → captura → placa |
| `scripts/detectar_reinicios.py` | Reinicios por `uptime` no monótono |
| `scripts/auditar_apagado_led.py` | Recorrido APAGAR + escenarios A-E |
| `scripts/test_led_boton.py` | Orden al hardware real, timeout → NO VERIFICADO |
| `scripts/test_led_portal.py` | Flujo completo del botón contra el portal |
| `scripts/test_seguridad_led.py` | Nada enciende el flash ni reinicia la placa |
| `scripts/test_aceptacion_demo.py` | Pruebas A-E de aceptación |

### Resultado de la suite

```
test_aceptacion_demo.py   → TODAS LAS PRUEBAS PASAN
test_seguridad_led.py     → PRUEBA C SUPERADA
test_led_portal.py        → FLUJO COMPLETO DEL BOTON SUPERADO
test_led_boton.py         → PRUEBA B SUPERADA
regresión LBPH/YuNet/dataset → SIN CAMBIOS
```

---

## 7. Cómo demostrarlo frente al profesor

1. **Abre una pestaña**: `http://127.0.0.1:8000/` → verás **EN ESPERA**, sin modo, LED apagado.
2. Selecciona **Inferencia facial** → el panel dirá **`SELECCIONADO (sin iniciar)`** (ya no «Ninguno»).
3. Pulsa **INICIAR**.
4. Pulsa **Fotogramas** (vista previa) → ahora sí verás imagen.
5. Si la placa está en su ciclo de reinicio, verás **«Esperando imagen de camara»**, que es el mensaje honesto.

**Para que la captura funcione de verdad hace falta resolver el reinicio**, y eso
es físico: **alimentar la placa con una fuente de 5 V dedicada** (no desde el
FTDI). No hay corrección de software para un brownout.

---

*Documento de trazabilidad. Ninguna afirmación física se da por buena sin
comprobación.*