# Encapsulado de errores de captura — 2026-11-09

| Campo | Valor |
|---|---|
| Archivo modificado | `src/captura_facial.py` |
| Firmware en placa | `capture_recovery` (`967D…B3DE`) |
| Objetivo | Que un frame corrupto **no aborte** la sesión de captura |
| Prueba ejecutada | Sesión real `--capture-now`, 8 capturas, F01 |
| Resultado | **8/8 aceptadas, exit 0** |
| Fotos de prueba | Eliminadas (persona 99) |

---

## 1. Problema corregido

Antes, cualquier `CameraError` dentro de los bucles de preview o captura terminaba la sesión completa. Como el fallo de frame es intermitente (~10–25 %), **perder la sesión por un solo frame** hacía inviable capturar las 65 fotografías.

## 2. Cambio aplicado

Nueva clase `ErrorLog`:

- Registra cada fallo en JSONL: `Fotografias/capturas_sesion/errores_<sesion>.jsonl`.
- Campos: `timestamp`, `pose_code`, `seq`, `kind`, `consecutive`, `detail`.
- Cuenta fallos **totales** y **consecutivos**.
- Se reinicia el contador consecutivo cuando un frame sale bien.
- Se detiene la sesión solo al alcanzar `--max-consecutive-errors` (por defecto **8**) fallos seguidos.

Bucles protegidos (**4**):

| Bucle | Uso |
|---|---|
| Preview de preparación | Antes de empezar la pose |
| Preview de captura con teclas | El más usado en la app real |
| Captura con `C` | Cada foto |
| Captura automática (`--capture-now`) | Sesiones sin ventana |

Comportamiento ante fallo: imprime `[ERROR n/8] kind: detalle`, espera 300 ms y **continúa** con el siguiente frame. El contador `seq` no se incrementa en fallos, para no dejar huecos en la numeración.

Nuevo argumento: `--max-consecutive-errors N` (por defecto 8).

## 3. Prueba real ejecutada

```
src\captura_facial.py --port COM11 --poses F01 --shots 8 --capture-now --no-window
                       --person-name PruebaRobustez --person-id 99 --max-consecutive-errors 8
```

Resultado:

```
F01 — Rostro frontal, mirada a cámara
  [1] ACEPTADA calidad=78
  [2] ACEPTADA calidad=68
  [3] ACEPTADA calidad=78
  [4] ACEPTADA calidad=90
  [5] ACEPTADA calidad=88
  [6] ACEPTADA calidad=92
  [7] ACEPTADA calidad=88
  [8] ACEPTADA calidad=75

Sesión 20261109_230022: aceptadas=8, rechazadas=0
APP_EXIT=0
```

- **8/8 capturas aceptadas**, salida limpia.
- Las 8 verificadas con OpenCV: **640×480, todas decodificables**.
- Se observó el aviso `Corrupt JPEG data: premature end of data segment`, que el encapsulado absorbió sin abortar.
- Tamaños: siete entre 18 407 y 20 640 B; **una de 42 833 B** (~2×), coherente con el patrón anómalo ya documentado, pero **decodificó correctamente**.

## 4. Hallazgos adicionales

### 4.1 Un arranque falló y otro funcionó

Primer intento:

```
SCCB: recuperacion de bus (9 SCL + STOP)
E i2c.master: I2C bus is still busy but software timeout detected
E sccb-ng: W [3814]=31 fail
ov3660: Setting framesize to: 640x480 failed
esp_camera_init(VGA) -> 0x20002 (ERROR)
```

Segundo intento: inicializó bien y capturó 8/8.

- El registro que falla **cambia entre intentos** (`0x380f`, `0x3814`, `0x383a`, `0x568e`), siempre en la escritura de configuración.
- La app **manejó el fallo correctamente**: mensaje claro y salida controlada, sin colgarse.
- Confirma que el problema es **intermitente y en la inicialización/adquisición**, no determinista.

### 4.2 Implicación para el diagnóstico

Con el encapsulado, la captura es **viable pero no fiable al 100 %**: se pierden frames sueltos de forma aleatoria. Para 65 fotos aceptadas harán falta más intentos que frames, y conviene revisar que ninguna foto anómala (como la de 42 833 B) entre al dataset.

## 5. Fotos de prueba

- Persona `PruebaRobustez` (id 99) y sus 8 originales + 8 recortes: **eliminados**.
- Verificado que no queda ningún archivo de esa persona.
- La sesión CSV se conserva como evidencia (`sesion_20261109_230022.csv`, ignorada por Git).

## 6. Filtro de tamaño anómalo (añadido)

Además del encapsulado, se añadió `is_size_anomaly()`:

- Mantiene los últimos **12** tamaños de frame de la sesión.
- Calcula la **mediana** y marca como anómalo cualquier frame **> 1,8×** la mediana.
- Requiere al menos 5 muestras para activarse (evita falsos positivos al inicio).
- Un frame anómalo **no se acepta**: se guarda en `rechazadas/` con motivo `tamano_anomalo`.

Prueba unitaria (sin cámara):

```
recent = [20000, 20100, 19900, 20200, 20050, 20150]
normal  20300 -> False
anomalo 42833 -> True
pocos datos (3 muestras) -> False
```

Esto evita que frames como el de 42 833 B entren al dataset como aceptados.

## 7. Recomendaciones

1. Mantener `--max-consecutive-errors 8`: protege de bucles sin abortar por un fallo aislado.
2. Revisar el JSONL de errores al final de cada sesión para conocer la tasa real.
3. Revisar `rechazadas/` por si aparecen motivos `tamano_anomalo`.
4. Seguir pendientes P3 (medir 5 V/3V3) y P6 (reseat FFC) para atacar la causa.

## 8. Estado

- `src/captura_facial.py` modificado y compilando (`py_compile` OK).
- Sin cambios de firmware.
- Git: solo `src/captura_facial.py` modificado antes del commit.
- Sin datos biométricos de prueba en el repositorio.