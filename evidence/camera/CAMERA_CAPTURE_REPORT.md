# CAMERA CAPTURE REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ⛔ **NO EJECUTADO** |
| Frame VGA | ❌ No obtenido |
| Fotografía del usuario | ❌ No capturada |
| Flash del sketch | ❌ No realizado |
| Motivo | E1 incompleto + pinout no confirmado |
| Imagen simulada | ❌ Ninguna (no se inventa evidencia) |

---

## 1. Por qué no se capturó la fotografía

La captura solicitada exige ejecutar E2, que tiene dos precondiciones obligatorias:

1. **Respaldo 64/64 verificado.** Hoy hay 30/64 archivos, 29 verificados y el bloque 30 sin hash; no existe archivo final de 4 MB.
2. **Pinout confirmado.** El sketch `esp32cam_diag_safe` usa un mapa **AI-Thinker candidato**, no confirmado. No hay fotografías de la placa en el repositorio ni en los adjuntos de la sesión.

Flashear sin esas condiciones violaría las reglas de la misión y podría dejar la placa sin una recuperación verificable. Por eso **no se flasheó, no se abrió el Monitor Serie y no se capturó ninguna imagen**.

## 2. Qué se necesitaría para capturar el rostro

| Paso | Requisito |
|---|---|
| 1 | Completar E1: 64/64 bloques, archivo 4 194 304 bytes, SHA-256 |
| 2 | Fotos nítidas de la placa (frontal/trasera) y confirmar pinout |
| 3 | Autorización **separada** para flashear el sketch seguro |
| 4 | Flashear `esp32cam_diag_safe` (sin borrar toda la flash) |
| 5 | Abrir Monitor Serie 115200 y leer PID/errores |
| 6 | VGA: obtener un frame válido |
| 7 | Guardar JPEG real en `evidence/camera/face_capture_YYYY-MM-DD_HHMMSS.jpg` |
| 8 | Verificar que el JPEG abre y decodifica |
| 9 | Mostrar la imagen al usuario |

## 3. Condiciones de privacidad

- Solo se capturará el rostro del usuario, que se colocará voluntariamente frente a la cámara.
- No se capturarán terceros.
- No se ejecutará reconocimiento facial ni se guardarán plantillas biométricas.
- La imagen no se enviará a servicios externos.

## 4. Evidencia

No hay archivo de imagen porque no hubo captura. **No se creó un archivo falso ni se reutilizó una imagen de otra fuente.**

## 5. Estado del criterio P1-06

**⏳ NOT TESTED.** La detección del sensor OV3660 no sustituye una captura válida.

## 6. Próximo paso

Completar E1 y proporcionar fotos de la placa. Solo entonces se podrá solicitar la autorización de E2 y realizar la captura real.
