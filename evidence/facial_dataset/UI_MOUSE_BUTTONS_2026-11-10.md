# Botones con ratón en la interfaz de captura — 2026-11-10

| Campo | Valor |
|---|---|
| Archivo | `src/captura_facial.py` |
| Problema | Las teclas no llegaban a la ventana de OpenCV (pérdida de foco) |
| Solución | Botones con **clic de ratón** + auto-foco periódico |
| Prueba | Clic real en `EMPEZAR POSE` → cambió a fase `CAPTURA` |
| Firmware | `capture_recovery` (`967D…B3DE`), sin cambios |

---

## 1. Causa del problema

El usuario reportó que **ENTER y demás teclas no respondían**: la app le mostraba de nuevo otra ventana (la de revisión). El motivo:

- La ventana de OpenCV **pierde el foco** con facilidad (VS Code y otras ventanas lo roban).
- `cv2.waitKey()` solo recibe teclas si la ventana tiene el foco.
- La revisión abría **una segunda ventana** que empeoraba el problema.

Esto no era un fallo de la cámara ni de la captura: era de usabilidad de la interfaz.

## 2. Solución implementada

### 2.1 Botones con ratón

- Nueva clase `UiButton` con `hit(px, py)` para detectar el clic.
- `build_buttons(phase)` crea los botones según la fase.
- `draw_buttons()` los dibuja con hover (se iluminan al pasar el ratón).
- `install_mouse()` registra `cv2.setMouseCallback` y guarda el clic.

### 2.2 Botones por fase

| Fase | Botones |
|---|---|
| `PREPARACION` | EMPEZAR POSE · SALTAR · FINALIZAR · SALIR |
| `CAPTURA` | CAPTURAR · SIGUIENTE POSE · REPETIR · REVISAR · FINALIZAR · SALIR |
| `PAUSA` | Los mismos; el hint indica "En pausa" |
| `COMPLETADA` | SIGUIENTE POSE · REPETIR POSE · REVISAR · SALIR |

El clic funcional va **a la par** que las teclas: ambas rutas siguen operativas.

### 2.3 Ancho calculado con la fuente real

El primer intento cortaba el texto (`CAPTURAR` se salía). Se corrigió midiendo con `cv2.getTextSize` en lugar de estimar por número de caracteres. Los 6 botones de captura caben ahora en una fila (ancho máximo 491 de 632 disponibles).

### 2.4 Ventana controlable y auto-foco

- `WINDOW_NORMAL` + `resizeWindow(640, 586)` en vez de `WINDOW_AUTOSIZE`.
- `focus_window()` trae la ventana al frente **como máximo cada 2 segundos** (no en cada frame, para no impedirte usar otras ventanas).
- Nuevo flag `--no-refocus` para desactivarlo.

### 2.5 Revisión sin dejar atrapado

`review_images()` ya no espera una tecla indefinidamente:

- Avanza sola cada 1,5 s por las imágenes.
- Cualquier tecla o clic la cierra.
- Límite de tiempo total, así **nunca te deja en otra ventana**.
- Se eliminó la ventana secundaria bloqueante.

### 2.6 Lienzo ampliado

`CANVAS_H = 586` para que quepan los botones bajo el frame de 640×480.

## 3. Prueba real

1. App abierta: `F01`, fase `PREPARACION`, calidad 95/100, rostro detectado.
2. **Clic real** en `EMPEZAR POSE` (coordenada calculada sobre la ventana).
3. Resultado: la app pasó a **fase `CAPTURA`** y los botones cambiaron a `CAPTURAR`/`SIGUIENTE POSE`/`REPETIR`/`REVISAR`/`FINALIZAR`/`SALIR`.

`[UI] clic en EMPEZAR POSE` quedó registrado en consola.

## 4. Estado

- Captura por ratón **verificada y funcional**.
- Las teclas siguen funcionando como alternativa.
- Sin cambios de firmware.
- Sesión previa (20 fotos aceptadas) intacta: F03, F05, F06, F08 completas.

## 5. Faltante

**45 fotografías** para las 65:

| Pose | Necesita |
|---|---|
| F01 | 4 más |
| F02, F04, F07, F09, F10, F11, F12, F13 | 5 cada una |