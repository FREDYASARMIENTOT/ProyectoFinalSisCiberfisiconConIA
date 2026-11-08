# CAMERA CAPTURE REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ⛔ **NO EJECUTADO — bloqueado por pinout no confirmado** |
| Frame VGA | ❌ No obtenido |
| Fotografía del usuario | ❌ No capturada |
| Flash del sketch | ❌ No realizado |
| Motivo | Faltan fotos para confirmar el pinout; respaldo parcial **diferido** |
| Imagen simulada | ❌ Ninguna (no se inventa evidencia) |

---

## 1. Por qué no se capturó la fotografía

La prioridad de esta misión es la cámara. El respaldo parcial **ya no se considera un bloqueo** para el diagnóstico: queda preservado y diferido.

El bloqueo real es la **identificación física**: no hay fotografías de la placa en el repositorio ni en los adjuntos. El sketch `esp32cam_diag_safe` usa un mapa **AI-Thinker candidato**, no confirmado. Flashear sin confirmar el pinout violaría las reglas y podría no inicializar la cámara o dejar la placa sin una recuperación verificable.

Por eso **no se flasheó, no se abrió el Monitor Serie y no se capturó ninguna imagen**.

## 2. Qué se necesitaría para capturar el rostro

| Paso | Requisito |
|---|---|
| 1 | **Fotos nítidas de la placa** (frontal/trasera) y confirmar pinout |
| 2 | Firmware mínimo VGA compilado para ese pinout |
| 3 | Autorización **separada** para flashear |
| 4 | Flashear el firmware mínimo (sin borrar toda la flash) |
| 5 | Abrir Monitor Serie 115200 y leer PID/errores |
| 6 | VGA: obtener un frame válido |
| 7 | Guardar JPEG real en `evidence/camera/camera_vga_test_YYYY-MM-DD_HHMMSS.jpg` |
| 8 | Verificar que el JPEG abre y decodifica |
| 9 | Mostrar la imagen; después, la foto del usuario |

> El respaldo 4 MB queda **diferido**; se retomará después de validar la cámara.

## 3. Condiciones de privacidad

- Solo se capturará el rostro del usuario, que se colocará voluntariamente frente a la cámara.
- No se capturarán terceros.
- No se ejecutará reconocimiento facial ni se guardarán plantillas biométricas.
- La imagen no se enviará a servicios externos.

## 4. Evidencia

No hay archivo de imagen porque no hubo captura. **No se creó un archivo falso ni se reutilizó una imagen de otra fuente.**

## 5. Estado de los criterios de cámara

| ID | Criterio | Estado |
|---|---|---|
| P1-C01 | Identificación/pinout | ⛔ BLOCKED (faltan fotos) |
| P1-C02 | OV3660 inicializa | ⏳ NOT TESTED |
| P1-C03 | Frame VGA 640×480 | ⏳ NOT TESTED |
| P1-C04 | JPEG decodificable | ⏳ NOT TESTED |
| P1-C05 | Imagen guardada y mostrada | ⏳ NOT TESTED |
| P1-C06 | Sin escritura no autorizada | ✅ PASS |
| P1-C07 | Logs/config documentados | ⚠️ PARTIAL |

**⏳ P1-06 NOT TESTED.** La detección del sensor OV3660 no sustituye una captura válida.

## 6. Próximo paso

1. Proporcionar **fotos de la placa** (frontal, trasera, cámara y conector FFC).
2. Confirmar pinout y compilar el firmware mínimo VGA.
3. Autorizar la escritura (separada de la lectura).
4. Capturar un frame VGA real y guardarlo/verificarlo.
5. Después, la foto del usuario.

El respaldo 4 MB queda **diferido**; no bloquea este camino.
