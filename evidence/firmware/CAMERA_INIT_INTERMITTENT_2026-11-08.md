# FALLO INTERMITENTE DE INICIALIZACIÓN — 2026-11-08

| Campo | Valor |
|---|---|
| Firmware | `esp32cam_capture_ctrl` (app-only en 0x10000) |
| Estado | ❌ Falla intermitente de cámara tras varios arranques |
| Código | `esp_camera_init` → `0xffffffff` (`ESP_FAIL`) |
| Evidencia | Consola de captura (10:29) |
| Conclusión | **No es un fallo del firmware**: el mismo binario ya había inicializado y entregado frames |

## 1. Secuencia observada

1. Se cargó la app-only y se verificó: `READY`, PID `0x3660`, frame `18979` bytes 640×480 por comando `P`.
2. Se abrió la interfaz de captura; la ventana mostró imagen y detección.
3. En un arranque posterior, la cámara dejó de inicializar:

```
E (1463) i2c_master: I2C hardware timeout detected
E (1463) sccb-ng: W [568e]=11 fail
E (1463) camera: Camera probe failed with error 0xffffffff(ESP_FAIL)
E (1463) esp_camera_init(): Camera init failed with error 0xffffffff
CAMARA NO INICIALIZADA
```

## 2. Interpretación

- El bus **SCCB/I²C** no responde de forma estable.
- El mismo firmware y la misma placa ya funcionaron; por tanto, **no es un error de compilación ni del protocolo P/C**.
- Las causas probables son **contacto de la cinta FFC, alimentación insuficiente o cable USB marginal**.
- No se concluye que el sensor esté dañado.

## 3. Procedimiento físico recomendado

1. Cerrar la interfaz de captura.
2. **Desconectar el USB** y esperar 10 s.
3. Abrir el conector FFC, sacar la cinta recta y volver a insertarla a fondo; cerrar la pestaña sin forzar.
4. Usar un cable USB **corto de datos**, en un puerto directo (sin hub). Si hay un hub **alimentado** o fuente 5 V ≥ 1 A, probarlo con GND común.
5. Conectar y **no hacer reinicios repetidos**.
6. Avisar para hacer **una sola** verificación de inicialización.

## 4. Qué NO hacer

- No borrar la flash.
- No cambiar bootloader ni particiones.
- No comprar otro módulo todavía.
- No forzar la cinta con la placa energizada.

## 5. Estado

- No se capturaron fotos nuevas; `metadata.csv` sigue con 1 fila piloto.
- La app de captura sigue cargada; no hace falta volver a flashear.
