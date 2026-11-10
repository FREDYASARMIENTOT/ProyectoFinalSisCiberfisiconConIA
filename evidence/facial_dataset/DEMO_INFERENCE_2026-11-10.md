# Demo de inferencia LBPH — 2026-11-10

| Campo | Valor |
|---|---|
| Script | `src/demo_inferencia.py` |
| Modelo | `modelos/lbph/modelo_lbph.yml` |
| SHA-256 modelo | `B043DDEF6C2AC828CD1CAFC20B6BB0183F30041D36E45CB69B9F33E52DB68DD0` |
| Umbral | 75 (calibrado con test) |
| Validación offline | ✅ **15/15** en test, distancias 46.4–72.3 |
| Demo en vivo | ❌ **Bloqueada: FTDI no enumerado** |
| Fecha | 2026-11-10 07:32 |

---

## 1. Qué hace la demo

`src/demo_inferencia.py` reconoce el rostro en vivo desde la ESP32-CAM:

1. Envía `P` al firmware y recibe un JPEG.
2. Detecta el rostro con **YuNet**.
3. Recorta y preprocesa **igual que el entrenamiento**: cuadrado → gris → `equalizeHist` → 200×200.
4. Predice con **LBPH**: etiqueta y distancia.
5. Decide **conocido** si `distancia <= umbral`, **desconocido** si no.
6. Muestra nombre, distancia, veredicto y latencia, con botón `SALIR`.

No guarda imágenes, no entrena, no usa red.

## 2. Validación offline (sin cámara)

Se evaluó con las **15 imágenes de test** (poses F08 y F09, nunca usadas en entrenamiento):

| Métrica | Valor |
|---|---|
| Aciertos | **15/15** |
| Sin rostro | 0 |
| Distancia mínima | 46.4 |
| Distancia media | **58.2** |
| Distancia máxima | 72.3 |

### Calibración del umbral

| Umbral | Conocidos | Desconocidos |
|---|---|---|
| 50 | 5/15 | 10/15 |
| 60 | 8/15 | 7/15 |
| 70 | 13/15 | 2/15 |
| **80** | **15/15** | 0/15 |

Se eligió **75** para la demo: acepta los test reales (máximo 72.3) dejando margen para la variación en vivo, sin ser tan laxo como 80.

⚠️ **El umbral no está validado con desconocidos reales.** Solo indica cuán lejos está un rostro del único conocido; no se ha medido con otras personas.

## 3. Bloqueo en vivo

Al lanzar la demo:

```
Puertos: ninguno
Get-PnpDevice: VID_0403 ausente
```

El adaptador **FTDI desapareció del sistema** — el mismo síntoma del 2026-11-08. No hay `VID_0403`, no hay puerto COM, y no aparece ningún dispositivo con error.

**No es un fallo de software**: el script no llegó a abrir el puerto (el mutex quedó en `closed`). El enlace USB cayó físicamente.

## 4. Qué revisar (placa apagada)

1. Que el cable USB siga conectado **al adaptador FTDI** (no solo a la placa).
2. Que el LED del FTDI/placa encienda.
3. Probar otro **puerto USB directo** del portátil (sin hub).
4. Revisar que el cable no se haya movido durante la sesión de captura.

No se debe reinstalar el controlador: la última vez se resolvió con la reconexión física.

## 5. Estado

- Modelo definitivo **entrenado y validado offline**.
- Script de demo **compilado y probado en la parte offline**.
- Demo en vivo **pendiente** de recuperar el USB.
- Sin cambios de firmware.
- Git limpio antes de este informe.

## 6. Uso (cuando el puerto vuelva)

```powershell
.\.venv\Scripts\python.exe src\demo_inferencia.py --port COM11 --threshold 75
```

Botón `SALIR` o tecla `q` para terminar. Al cerrar escribe un reporte en
`evidence/facial_dataset/demo_inference_report.json` con frames, veredictos,
distancias y latencias.

## 7. Limitaciones

- **Una sola identidad**: el modelo siempre predice esa clase; el umbral solo decide conocido/desconocido.
- Sin datos de otras personas, no hay validación multiclase.
- La distancia LBPH **no es una probabilidad**.
- Sin métricas de rechazo de desconocidos.