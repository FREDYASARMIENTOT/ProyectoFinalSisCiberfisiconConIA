# OV3660 ELECTRICAL DIAGNOSTIC REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | 🟢 **Sesión estable 10/10; sin mediciones; NO COMPRAR por ahora** |
| Git | `7f46ba9` + evidencia 20:12 |
| Placa | Modelo **no confirmado** |
| FTDI | FT232R genérico; modelo físico **no confirmado** |
| Alimentación | Esquema **no documentado** |
| Multímetro/fuente | **No confirmado** si el usuario dispone |
| Cámara | OV3660: 10/10 frames 640×480 en sesión |
| Acciones eléctricas | **Ninguna** |

> **Actualización 20:12:** tras corregir concurrencia COM11 y parser, **10/10 frames válidos** 640×480 y UI en captura F01. No hay evidencia de fuente insuficiente ni de componente defectuoso; decisión **NO COMPRAR**. Si la captura falla, la primera prueba es una fuente 5 V regulada, no comprar cámara/placa.

---

## 1. Hechos observados

### 1.1 Última prueba única

```
I2C bus is still busy / software timeout
sccb-ng: W [380f]=0f fail
ov3660: Setting framesize to: 640x480 failed
esp_camera_init(VGA) -> 0x20002
CAMARA NO INICIALIZADA
```

- El driver **sí selecciona OV3660** (no es “sensor no detectado”).
- La escritura falla en `0x380f`.
- No se envió `P`; no hay frame nuevo.
- El mismo binario ya había inicializado y entregado un frame VGA de 18 979 bytes.

### 1.2 Qué es `0x380f`

Según `ov3660_regs.h` del driver `esp32-camera`:

| Registro | Nombre | Función |
|---|---|---|
| `0x380c`/`0x380d` | `X_TOTAL_SIZE_H/L` | Total horizontal |
| `0x380e` | `Y_TOTAL_SIZE_H` | Total vertical, byte alto |
| `0x380f` | `Y_TOTAL_SIZE_L` | **Total vertical, byte bajo** |

`set_framesize()` escribe, en orden:

1. `X_ADDR_ST`, `X_ADDR_END`
2. `X_OUTPUT_SIZE`
3. `X_TOTAL_SIZE` (`0x380c–0x380d`)
4. `Y_TOTAL_SIZE` (`0x380e–0x380f`)
5. Opciones de imagen y PLL.

El fallo reportado es el **segundo byte** de `Y_TOTAL_SIZE`. El primer byte (`0x380e`) pudo haberse escrito; el bus se bloqueó antes de completar `0x380f`.

`0x380f` **no es un registro inexistente ni una función no soportada**: es parte de la temporización vertical.

### 1.3 Comparación de firmware

| Elemento | `esp32cam_vga_min` (build que funcionó) | `esp32cam_capture_ctrl` | Diferencia |
|---|---|---|---|
| XCLK | GPIO 0, 20 MHz | GPIO 0, 20 MHz | Ninguna |
| SCCB SDA/SCL | GPIO 26 / 27 | GPIO 26 / 27 | Ninguna |
| PCLK/VSYNC/HREF | 22 / 25 / 23 | 22 / 25 / 23 | Ninguna |
| D0–D7 | 5,18,19,21,36,39,34,35 | Igual | Ninguna |
| PWDN/RESET | 32 / -1 | 32 / -1 | Ninguna |
| Resolución | VGA 640×480 | VGA 640×480 | Ninguna |
| Formato | JPEG, quality 12 | JPEG, quality 12 | Ninguna |
| PSRAM | `psramFound()` | `psramFound()` | Ninguna |
| `fb_count` / `grab_mode` | 1 / `WHEN_EMPTY` | 1 / `WHEN_EMPTY` | Ninguna |
| Cambio funcional | one-shot | comandos P/C + `WARMUP_FRAMES=4` | No afecta `esp_camera_init` |

**La configuración de cámara es la misma.** El cambio de firmware es el bucle de comandos, no los pines, XCLK, resolución ni sensor.

> La fuente histórica `vga_min` conserva `PIN_MAP_CONFIRMED=0`; el build de prueba se compiló con 1. El pinout no se cambió.

### 1.4 Intervención física reciente

- El usuario reseató la cinta FFC y cambió el cable USB por uno más corto.
- No hay fotografías del montaje ni del adaptador en el repositorio.
- No se ha documentado el modelo de placa, el modelo del FTDI ni el jumper de tensión.
- No se ha medido 5 V ni 3V3.

## 2. Interpretación SCCB

| Escenario | ¿Aplica? | Evidencia |
|---|---|---|
| Sensor no detectado | No | El driver selecciona OV3660 |
| Sensor detectado, escritura SCCB fallida | **Sí** | `W [380f]=0f fail` |
| Bus bloqueado | **Probable** | `I2C bus is still busy / software timeout` |
| Alimentación insuficiente | Posible | No medida |
| Resolución no soportada | Poco probable | VGA es soportada; ya funcionó |

El patrón “detecta el PID, pero se bloquea al escribir timing” es compatible con **contacto/ruido/alimentación en SCCB**, no con un sensor totalmente muerto.

## 3. Identificación física pendiente

No se puede preparar un diagrama de medición seguro sin identificar:

- modelo y serigrafía de la placa;
- modelo del FTDI y función de su selector 3,3 V/5 V;
- entrada de alimentación usada (5 V, GND, TX, RX);
- punto de prueba 3V3 inequívoco;
- orientación de la cinta FFC.

**No inventar puntos de prueba ni pedir mediciones sobre la cinta.**

## 4. Plan de medición (solo tras identificación)

| Medición | Punto | Instrumento | Estado |
|---|---|---|---|
| 5 V de entrada | Por confirmar con foto | Multímetro DC | Pendiente |
| 3V3 | Por confirmar con foto | Multímetro DC | Pendiente |
| GND común | Por confirmar | Continuidad **sin energía** | Pendiente |
| Caída en init | 5 V / 3V3 | Multímetro MIN/MAX | Pendiente |

Precauciones:

- Puntas aisladas; no unir pines.
- No medir la cinta FFC.
- No medir resistencia con la placa energizada.
- No inyectar señales en SDA/SCL.
- No conectar 5 V al pin 3V3.
- No alimentar simultáneamente desde FTDI y fuente externa.

## 5. Hipótesis

| Hipótesis | Evidencia necesaria | Estado |
|---|---|---|
| Alimentación insuficiente | Caída de 5 V/3V3 durante init | Pendiente |
| Cable USB deficiente | Mejora con cable/fuente conocida | Pendiente |
| Contacto FFC | Inspección y reseat; mejora tras intervención | Pendiente |
| Conector FFC dañado | Inspección física | Pendiente |
| SCCB inestable | SDA/SCL con analizador; bus liberado | Pendiente |
| Módulo OV3660 defectuoso | Prueba cruzada con módulo/placa conocidos | Pendiente |
| Firmware/configuración | Configuración idéntica a la funcional | **Poco probable** |

## 6. Criterios EDIAG

| ID | Criterio | Estado |
|---|---|---|
| EDIAG-01 | Modelo de placa identificado | ⛔ PENDING (sin fotos) |
| EDIAG-02 | FTDI identificado | ⚠️ PARTIAL (FT232R; modelo físico no) |
| EDIAG-03 | Esquema de alimentación documentado | ⛔ PENDING |
| EDIAG-04 | Puntos seguros de medición | ⛔ PENDING |
| EDIAG-05 | 5 V medido | ⛔ NOT TESTED |
| EDIAG-06 | 3V3 medido | ⛔ NOT TESTED |
| EDIAG-07 | SCCB comparado con referencia funcional | ✅ PASS (config idéntica) |
| EDIAG-08 | Causa probable sustentada | ⛔ PENDING |
| EDIAG-09 | Prueba correctiva autorizada | ⛔ PENDING |
| EDIAG-10 | Inicialización VGA comprobada | ❌ FAIL (0x20002) |

## 7. Próximo paso

Solicitar al usuario:

1. Fotos nítidas de la placa (frontal/trasera, serigrafía y pines).
2. Fotos del adaptador FTDI (modelo, jumper, serigrafía).
3. Foto del cableado actual (5 V, GND, TX, RX).
4. Confirmar si tiene multímetro, fuente 5 V regulada y/o analizador lógico.
5. Confirmar la fuente de alimentación actual.

Sin esa información no se guían mediciones en vivo.

## 8. Referencias

- `esp32-camera` `ov3660.c` / `ov3660_regs.h` / `ov3660_settings.h` (Espressif, upstream).
- `0x380e/0x380f` = `Y_TOTAL_SIZE_H/L` (VTS).
- Log local: `evidence/firmware/OV3660_STABILIZATION_TEST_2026-11-08.log` (SHA-256 `A33BB980…6818`).
