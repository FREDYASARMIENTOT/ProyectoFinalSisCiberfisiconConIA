# Entrenamiento LBPH definitivo — 2026-11-10

| Campo | Valor |
|---|---|
| Dataset | 86 fotos aceptadas, 13 poses |
| Split | train=56 / validation=15 / test=15 |
| Grupos | 18 (separados por sesión+pose, sin fuga) |
| Modelo | `modelos/lbph/modelo_lbph.yml` |
| SHA-256 | `B043DDEF6C2AC828CD1CAFC20B6BB0183F30041D36E45CB69B9F33E52DB68DD0` |
| Tamaño | 7 459 436 B |
| Parámetros | radius=1, neighbors=8, grid_x=8, grid_y=8 |
| Precisión validación | **100 %** (15/15) |
| Precisión test | **100 %** (15/15) |
| Confianza media | validación 54.56 · test 58.18 |

---

## 1. Captura completada

Sesión del 2026-11-10 (07:04): **todas las 13 poses completadas**.

| Pose | Aceptadas | Necesarias |
|---|---|---|
| F01 frontal | 6 | 5 |
| F02 15° izq | 5 | 5 |
| F03 15° der | 10 | 5 |
| F04 30° izq | 5 | 5 |
| F05 30° der | 10 | 5 |
| F06 45° izq | 10 | 5 |
| F07 45° der | 5 | 5 |
| F08 arriba | 10 | 5 |
| F09 abajo | 5 | 5 |
| F10 sonrisa | 5 | 5 |
| F11 neutra | 5 | 5 |
| F12 luz lateral | 5 | 5 |
| F13 luz normal | 5 | 5 |
| **Total** | **86** | 65 |

Superávit de 21 fotos sobre el objetivo.

## 2. Integridad verificada

| Comprobación | Resultado |
|---|---|
| Fotos aceptadas | 86 |
| Decodifican con OpenCV | **86/86** |
| Dimensiones | **640×480 en 86/86** |
| Foto aceptada más grande | 23 067 B |
| Foto aceptada más pequeña | 14 816 B |
| Fotos rechazadas | 10 |

**Ninguna foto aceptada supera 23 KB**, mientras las 10 rechazadas pesan **42 714–46 895 B**. El filtro de tamaño anómalo funcionó: **atrapó las 10** y el dataset quedó limpio.

## 3. Interpretación honesta del 100 %

⚠️ **El 100 % no significa que el reconocimiento facial esté validado.**

Motivos:

1. **Hay una sola identidad** (`labels: [1]`). Con una clase, cualquier imagen se predice como esa clase; la probabilidad de acertar por azar es del 100 %.
2. **La matriz de confusión solo tiene `1->1`**: no hay ninguna clase con la que confundir.
3. **No hay personas desconocidas** en el test: no se puede medir el rechazo de desconocidos.
4. La confianza LBPH es una **distancia**, no una probabilidad: 54–58 indica similitud relativa, no certeza de identidad.

**Lo que sí demuestra este resultado:**

- El pipeline completo funciona: captura → YuNet → recorte 200×200 → ecualización → LBPH.
- El modelo se entrena y predice sin errores.
- La separación train/validation/test **no tiene fuga de datos** (grupos por sesión+pose).
- Las imágenes del conjunto de test (F08, F09) nunca se usaron para entrenar.

**Lo que falta para hablar de reconocimiento validado:**

- Datos autorizados de **otras personas** para medir discriminación multiclase.
- **Desconocidos** para calibrar el umbral de rechazo.
- El umbral (`threshold`) sigue en `null`: **no está calibrado**.

## 4. Sin fuga de datos

Grupos separados (verificado en `dataset_distribution.json`):

- **Validación**: `20261110_070445|F01`, `…|F03`, `…|F05`
- **Test**: `20261110_063138|F08`, `20261110_070445|F08`, `…|F09`

Las fotos de una misma sesión y pose **no se reparten** entre entrenamiento y evaluación, así que las casi-duplicadas no contaminan la métrica.

## 5. Fotos rechazadas (no entraron al dataset)

Las 10 tienen motivo `tamano_anomalo` y están en `Fotografias/Fredy/rechazadas/`:

```
F06_03  44459 B    F05_01  44449 B
F02_01  44840 B    F10_02  42714 B
F03_03  44671 B    F11_01  42976 B
F03_05  46895 B    F11_04  42670 B
F03_06  46595 B    F11_05  42698 B
```

Todas ~2× el tamaño normal: el patrón de frame corrupto documentado. **Se conservan**, no se borraron.

## 6. Estado del problema de cámara

- La captura fue **viable**: 86 aceptadas en una sesión.
- El problema **persiste**: 10 frames anómalos (~10 %).
- El dataset **no se contaminó** gracias al filtro.
- Siguen pendientes las pruebas de causa: P3 (medir 5 V/3V3) y P6 (reseat FFC).

## 7. Reproducibilidad

```powershell
.\.venv\Scripts\python.exe src\preparar_dataset.py
.\.venv\Scripts\python.exe src\entrenar_lbph.py --confirm
```

## 8. Limitaciones

- Una sola identidad: sin validación multiclase.
- Umbral sin calibrar.
- Sin métricas de rechazo de desconocidos.
- Sin medición de tiempo de inferencia en esta sesión.
- El modelo definitivo y las fotos **permanecen fuera de Git**.