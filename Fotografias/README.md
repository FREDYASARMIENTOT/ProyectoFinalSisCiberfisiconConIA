# Fotografías — Fase 2

Esta carpeta contiene **datos biométricos locales**. No se versiona en Git.

```
Fotografias/
├── Fredy/
│   ├── originales/          # JPEG aceptados, sin recortes
│   ├── rechazadas/          # JPEG rechazados (se conservan)
│   ├── rostro_detectado/    # recortes de rostro (derivados)
│   └── metadata.csv         # metadatos de cada captura
├── dataset/
│   ├── train/               # rostros normalizados para entrenamiento
│   ├── validation/          # rostros normalizados para validación
│   └── test/                # rostros normalizados para prueba
├── capturas_sesion/         # CSV por sesión
└── reportes/                # informes de calidad por sesión
```

## Privacidad

- Solo se captura a Fredy, con su autorización.
- Las imágenes no se envían a Internet ni a la nube.
- No se usan imágenes de terceros.
- No se ejecuta reconocimiento facial en esta fase.
- El dataset se puede eliminar al terminar la asignatura.

## Reglas

- No sobrescribir fotos: cada archivo lleva fecha, hora y pose.
- Conservar siempre el JPEG original.
- Las imágenes rechazadas no se borran; se marcan en `metadata.csv`.
- El modelo LBPH se guarda en `modelos/lbph/` y tampoco se versiona.
