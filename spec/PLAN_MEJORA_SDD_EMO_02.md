# PLAN DE MEJORA — SDD-EMO-02

| Campo | Valor |
|---|---|
| Fecha | 2026-11-12 |
| Estado | En ejecución |
| Origen | El usuario no se ve en la web; faltan modos exclusivos |

## Problemas detectados (diagnóstico real)

| # | Problema | Evidencia | Causa raíz |
|---|---|---|---|
| P1 | El video sale negro | `/video` da HTTP 200 y **no entrega ningún frame** (timeout) | El pipeline no produce frames; `_mjpeg()` no envía nada si no hay frame nuevo |
| P2 | "Ejecutando: no" con inferencia marcada activa | `running=False`, `intentos=3/10` | Estado contradictorio: el toggle dice ACTIVA pero el pipeline reintenta |
| P3 | Sin modos excluyentes | No se puede elegir entre entrenar/inferir facial/emocional | No existe el concepto |
| P4 | La captura no indica qué hacer | — | Falta guía visual en el video |

## Plan

### M1 — El video nunca debe quedarse negro
- `_mjpeg()` debe enviar un **frame de espera** generado cuando no hay frame
  real, indicando el estado ("conectando a la cámara…"). Así el usuario ve
  algo y entiende qué pasa.
- Comparar por **contenido** (`!=`), no por identidad (`is not`).

### M2 — Estado coherente
- El toggle de inferencia debe **reflejar el pipeline real**, no un estado
  optimista local.
- Distinguir: `ACTIVA` (frames llegando) / `RECONECTANDO` / `DETENIDA`.

### M3 — Cuatro modos mutuamente excluyentes
`OPERACION` con un solo valor activo:

| Modo | Cámara | Video | Qué hace |
|---|---|---|---|
| `INFERENCIA_FACIAL` | sí | anotado con recuadro e identidad | reconoce el rostro |
| `ENTRENAMIENTO_FACIAL` | sí | con guía de captura | captura fotos faciales |
| `INFERENCIA_EMOCIONAL` | sí | anotado con la emoción | reconoce la emoción |
| `ENTRENAMIENTO_EMOCIONAL` | sí | con guía de emoción | captura fotos de emociones |

Regla: **activar uno desactiva los otros tres**. El video y la cámara quedan
funcionales para la actividad elegida.

### M4 — Guía visual durante la captura
- Sobre el frame: instrucción de la emoción y contador (p. ej. `ALEGRE 7/20`).
- Marco de encuadre para que el rostro quede centrado.

### M5 — Verificación
- Probar los 4 modos y comprobar el modo activo y que el video responde.

## Criterios de aceptación

| ID | Criterio |
|---|---|
| CA-M1 | `/video` entrega siempre un frame decodificable (nunca timeout) |
| CA-M2 | El toggle de facial refleja el estado real |
| CA-M3 | Solo un modo activo a la vez |
| CA-M4 | Al cambiar de modo, el video sigue funcionando |
| CA-M5 | En captura se ve la instrucción y el contador |
| CA-M6 | El modelo facial y su dataset siguen intactos |