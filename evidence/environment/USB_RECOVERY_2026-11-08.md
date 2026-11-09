# USB/FTDI recuperado; cámara aún no inicializa — 2026-11-08

| Campo | Valor |
|---|---|
| Estado USB | ✅ **Recuperado** |
| Puerto | **COM11** |
| VID/PID | `VID_0403/PID_6001` |
| Driver | FTDI `2.12.36.20`, firmado, problema 0 |
| USB Serial Converter | ✅ |
| USB Serial Port | ✅ |
| Arduino IDE | ✅ muestra COM11 |
| Cámara | ❌ `esp_camera_init -> 0xffffffff`; SCCB `W [583a]=15 fail` |
| Escritura/flash | Ninguna |

---

## 1. Antes y después

| Comprobación | Antes | Después |
|---|---|---|
| Adaptador conectado | No detectado | ✅ |
| `VID_0403` | ❌ | ✅ |
| `PID_6001` | ❌ | ✅ |
| USB Serial Converter | ❌ | ✅ OK |
| USB Serial Port | ❌ | ✅ COM11 |
| Puerto COM | Ninguno | COM11 |
| Código de error | — | 0 |
| LED/Driver | — | FTDI firmado |

La reconexión física del adaptador produjo la enumeración. **No fue necesario reinstalar controladores.**

## 2. Escenario clasificado

**Escenario 5:** aparece un COM. Se confirmó COM11 en Windows y Arduino IDE.

## 3. Lectura serial única

Se abrió COM11 una vez, sin enviar comandos de captura. La ESP32 arrancó y respondió:

```
=== ESP32-CAM CAPTURE CTRL (VGA) ===
Chip: ESP32-D0WD-V3 rev 301
Flash: 4194304 | PSRAM: 1 (4194304)
E (1453) sccb-ng: W [583a]=15 fail
E (1453) camera: Camera probe failed with error 0xffffffff(ESP_FAIL)
esp_camera_init(VGA) -> 0xffffffff (ESP_FAIL)
CAMARA NO INICIALIZADA
```

**El USB ya no es el bloqueo.** La ESP32 responde; la cámara no inicializa.

## 4. Criterios USB

| ID | Criterio | Estado |
|---|---|---|
| USB-01 | Windows detecta FTDI | ✅ PASS |
| USB-02 | VID/PID real | ✅ PASS (`0403/6001`) |
| USB-03 | Estado del controlador | ✅ PASS (FTDI 2.12.36.20 firmado) |
| USB-04 | Virtual COM Port | ✅ PASS (COM11) |
| USB-05 | Arduino IDE muestra COM | ✅ PASS |
| USB-06 | Número COM exacto | ✅ PASS (COM11) |
| USB-07 | Lectura serial controlada | ✅ Comunicación; ❌ cámara |
| USB-08 | Sin modificar firmware/flash | ✅ PASS |
| USB-09 | Sin tocar FFC energizada | ✅ PASS |
| USB-10 | Resultados documentados | ✅ PASS |

## 5. Hipótesis y siguiente prueba

La cámara falla en SCCB con la ESP32 ya arrancada. Hipótesis:

1. Alimentación insuficiente en 5 V/3,3 V.
2. Contacto de la cinta FFC.
3. Módulo de cámara.

**No** es un problema de controlador USB.

### Próximo paso físico

1. Apagar y desconectar USB.
2. Revisar que el FTDI esté en **5 V** (no 3,3 V) y que la placa reciba 5 V estables.
3. Reseatar la cinta FFC con la placa apagada.
4. Si es posible, alimentar con 5 V ≥ 1 A y GND común.
5. Hacer **una sola** lectura de `READY`/PID.

No se capturan fotos, no se entrena LBPH y no se avanza a Wi-Fi hasta estabilizar la cámara.

## 6. Evidencia local

`evidence/usb_diagnostic/20261108_193041/` (ignorada por Git por contener identificadores del adaptador):

- `usb_before.txt`, `usb_after.txt`, `pnp_devices.txt`, `ports.txt`
- `device_manager_2026-11-08.png`
- `arduino_ide_port_com11_2026-11-08.png`
- `serial_verification.txt`

No se versionan números de serie ni capturas con datos personales.
