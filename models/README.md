# Modelos

Esta carpeta contiene el modelo de reconocimiento y sus metadatos.

| Elemento | Versionado | Nota |
|---|---|---|
| `lbph_model.yml` | ❌ (`.gitignore`) | Plantilla biométrica derivada; se regenera con `python/recognition/trainer.py` |
| `labels.json` | ✅ | Mapa de etiquetas → nombre visible (sin datos sensibles) |
| `training_report.json` | ✅ | Sujetos, muestras, parámetros y métricas |
| `datasets/` | ❌ | Imágenes crudas; datos personales, solo locales |

## Detector de rostros (Fase 2)

`face_detection_yunet_2023mar.onnx` — YuNet de OpenCV Zoo, 232 589 bytes, SHA-256 `8F2383E4DD3CFBB4553EA8718107FC0423210DC964F9F4280604804ED2552FA4`. Se usa desde `src/detector_rostros.py`; no se envía a Internet.

## Entrenamiento

```powershell
.\.venv\Scripts\python.exe src\preparar_dataset.py
.\.venv\Scripts\python.exe src\entrenar_lbph.py --confirm
```

El modelo LBPH se guarda en `modelos/lbph/modelo_lbph.yml` y está ignorado por Git.

## Privacidad

- Solo se usan imágenes de personas que autorizaron su uso para la demo.
- El dataset no se sube al repositorio ni a Internet.
- Al terminar la asignatura, el dataset se elimina o se anonimiza.
- El modelo LBPH no es un sistema de seguridad: puede fallar con iluminación, pose u oclusión.
