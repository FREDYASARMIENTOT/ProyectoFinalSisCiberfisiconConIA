# Modelos

Esta carpeta contiene el modelo de reconocimiento y sus metadatos.

| Elemento | Versionado | Nota |
|---|---|---|
| `lbph_model.yml` | ❌ (`.gitignore`) | Plantilla biométrica derivada; se regenera con `python/recognition/trainer.py` |
| `labels.json` | ✅ | Mapa de etiquetas → nombre visible (sin datos sensibles) |
| `training_report.json` | ✅ | Sujetos, muestras, parámetros y métricas |
| `datasets/` | ❌ | Imágenes crudas; datos personales, solo locales |

## Entrenamiento

```powershell
.\.venv\Scripts\python.exe -m python.recognition.trainer --dataset datasets\autorizado --output models
```

## Privacidad

- Solo se usan imágenes de personas que autorizaron su uso para la demo.
- El dataset no se sube al repositorio ni a Internet.
- Al terminar la asignatura, el dataset se elimina o se anonimiza.
- El modelo LBPH no es un sistema de seguridad: puede fallar con iluminación, pose u oclusión.
