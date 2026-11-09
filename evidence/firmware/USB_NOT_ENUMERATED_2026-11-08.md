# USB / FTDI no enumerado — 2026-11-08

| Campo | Valor |
|---|---|
| Puerto esperado | COM11 (o el que asigne Windows) |
| Puertos serie presentes | **Ninguno** |
| FTDI `VID_0403` | **No aparece** |
| Cámara | No probada en esta sesión |
| Escritura/flash | Ninguna |

## 1. Comprobaciones

- `[System.IO.Ports.SerialPort]::GetPortNames()` → vacío.
- `Get-PnpDevice -Class Ports` → vacío.
- `Get-PnpDevice` con filtro `VID_0403|VID_10C4|VID_1A86` → vacío.
- `Win32_SerialPort` → vacío.
- Sí hay otros dispositivos USB (hub, teclado, cámara del portátil), pero **no el adaptador FTDI**.

## 2. Interpretación

El enlace USB no está enumerado. Causas probables:

1. Cable **solo de carga** o defectuoso.
2. Adaptador FTDI desconectado del PC (la ESP32-CAM no tiene USB nativo).
3. Puerto USB/hub sin datos o sin alimentación suficiente.
4. Adaptador FTDI sin alimentación o con jumper incorrecto.

**No se concluye un fallo de la cámara.**

## 3. Procedimiento seguro

1. Verifica que el cable esté conectado al **adaptador FTDI**, no solo a la placa.
2. Prueba un cable **de datos** corto y un puerto USB directo del portátil.
3. Revisa el LED de alimentación del FTDI/placa.
4. En Administrador de dispositivos, busca “USB Serial Port” o un dispositivo desconocido.
5. No muevas la cinta FFC con la placa energizada.
6. Cuando aparezca un COM, anota el número y avisa.

## 4. Estado

- No se abrió el puerto.
- No se reinició la placa.
- No se capturaron fotos.
- No se entrenó LBPH.
- La interfaz guiada sigue lista para cuando el COM aparezca.
