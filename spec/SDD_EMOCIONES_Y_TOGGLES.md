# SDD-EMO-01 — Recuperación de la web, controles toggle y reconocimiento de emociones

| Campo | Valor |
|---|---|
| ID | SDD-EMO-01 |
| Versión | 1.0 |
| Fecha | 2026-11-12 |
| Autor | Fredy Alejandro Sarmiento Torres |
| Estado | **Aprobado** — Fase R en ejecución |
| Antecede a | SDD-WEB-01, SDD-P3-WIFI-01 (vigentes) |

---

## 1. Problema reportado

El usuario reportó, tras una caída del proceso:

- La página **no muestra el video**.
- **Los botones no funcionan**.
- Las **etiquetas no son explícitas**.

### 1.1 Diagnóstico (verificado, no supuesto)

| Comprobación | Resultado |
|---|---|
| Proceso webapp | ❌ **caído** (job *killed before exit*) |
| `http://127.0.0.1:8000/` | ❌ conexión rechazada |
| Código `src/web/*` (7 módulos) | ✅ **compila, intacto** |
| Modelo facial `modelo_lbph.yml` | ✅ **intacto** `B043DDEF…68DD0` |
| Dataset facial | ✅ **86 fotos** |
| ESP32-CAM | ✅ responde (`TCP80`) |
| COM11 | ✅ presente |

**Conclusión:** no hubo pérdida de funcionalidad en el código. El **servidor se
detuvo** y nada lo reinició, así que no había quien sirviera `/video` ni
atendiera los botones.

Esto revela un **requisito que faltaba**: la web debe **auto-recuperarse** y
avisar claramente cuando el backend no está.

## 2. Objetivo

1. **R1 — Recuperar** la web sin pérdida alguna del reconocimiento facial ya logrado.
2. **R2 — Convertir** los controles en **botones de alternancia (toggle)** con
   etiquetas explícitas del estado actual.
3. **R3 — Añadir** captura y **machine learning de 3 emociones**
   (triste, alegre, sorprendido) para **una sola persona**.
4. **R4 — Añadir** un botón independiente de inferencia de emociones
   (gemelo digital de emociones).
5. **R5 — Blindar** el arranque para que una caída no deje la web muerta.

## 3. Restricciones duras

| # | Restricción | Motivo |
|---|---|---|
| C1 | **NO** tocar `modelos/lbph/modelo_lbph.yml` | El reconocimiento facial funciona (15/15) |
| C2 | **NO** tocar `Fotografias/dataset/` ni su manifiesto | Dataset facial validado |
| C3 | **NO** reentrenar el modelo facial | Ya validado |
| C4 | Mantener el umbral facial **106** | Calibrado en vivo |
| C5 | Las emociones usan **otro modelo y otro dataset** | Separación total del facial |
| C6 | Emociones: **una sola persona** | Decisión del usuario |
| C7 | No exponer secretos | Política vigente |
| C8 | Cambios aditivos: si algo falla, el facial sigue | Tolerancia a fallos |

Los datos faciales son **intocables**: el pipeline de emociones vive en rutas
nuevas y no sustituye nada.

## 4. Arquitectura

```
                ┌───────────── ESP32-CAM ─────────────┐
                │  USB (COM11) o Wi-Fi (MJPEG)        │
                └──────────────┬──────────────────────┘
                               │ frames
                ┌──────────────▼──────────────────────┐
                │  InferencePipeline (1 hilo, 1 dueño) │
                └──────┬───────────────────────┬───────┘
                       │                       │
        ┌──────────────▼─────────┐  ┌──────────▼──────────────┐
        │ RECONOCIMIENTO FACIAL  │  │ EMOCIONES (nuevo)        │
        │ YuNet + LBPH           │  │ YuNet + LBPH emociones   │
        │ modelo_lbph.yml        │  │ modelo_emociones.yml     │
        │ umbral 106             │  │ dataset_emociones/       │
        │ (INTOCABLE)            │  │ (3 clases, 1 persona)    │
        └──────────────┬─────────┘  └──────────┬──────────────┘
                       │                       │
                       └───────────┬───────────┘
                                   ▼
                    Gemelo digital (facial + emocional)
                                   ▼
                    Web: toggles + video + paneles
```

**Regla:** los dos reconocedores **comparten el frame** pero **no el modelo**.
Si el de emociones no existe, el facial sigue funcionando igual.

## 5. Requisitos funcionales

### 5.1 Recuperación y robustez

| ID | Requisito | Prioridad |
|---|---|---|
| RF-R01 | Etiqueta del video con `onerror` → reconexión automática | MUST |
| RF-R02 | El arranque comprueba dependencias antes de servir | MUST |
| RF-R03 | Si el backend cae, la UI lo dice y ofrece reintentar | MUST |
| RF-R04 | Script de arranque que **verifica** que quedó vivo | MUST |
| RF-R05 | Registro de arranques para diagnosticar caídas | SHOULD |

### 5.2 Controles toggle

| ID | Requisito | Prioridad |
|---|---|---|
| RF-T01 | Cada botón es **toggle** con estado visible | MUST |
| RF-T02 | Etiqueta explícita del estado actual | MUST |
| RF-T03 | `aria-pressed` para accesibilidad | SHOULD |

Controles toggle requeridos:

| Control | Estado A | Estado B |
|---|---|---|
| Inferencia facial | `Inferencia facial: ACTIVA` | `Inferencia facial: PAUSADA` |
| Inferencia de emociones | `Emociones: ACTIVA` | `Emociones: PAUSADA` |
| Captura de fotogramas | `Fotogramas: EN VIVO` | `Fotogramas: DETENIDOS` |
| Conexión | `Conexión: USB` | `Conexión: Wi-Fi` |
| LED | `LED: ENCENDIDO` | `LED: APAGADO` |
| Refresco web | `Refresco: 1 min` / `3 min` / `OFF` | — |

### 5.3 Emociones

| ID | Requisito | Prioridad |
|---|---|---|
| RF-E01 | Capturar fotos de 3 emociones: triste, alegre, sorprendido | MUST |
| RF-E02 | Guardar en `Fotografias/emociones/<emocion>/` (ruta nueva) | MUST |
| RF-E03 | Entrenar LBPH de emociones → `modelos/lbph/emociones/modelo_emociones.yml` | MUST |
| RF-E04 | Inferir emoción en vivo y mostrarla en la web | MUST |
| RF-E05 | Botón independiente para activar/desactivar la inferencia de emociones | MUST |
| RF-E06 | Métricas: aciertos, distancias, matriz de confusión | SHOULD |

### 5.4 Gemelo digital

| ID | Requisito | Prioridad |
|---|---|---|
| RF-G01 | Estado con identidad facial + emoción + confianza | MUST |
| RF-G02 | Historial de emociones por sesión | SHOULD |
| RF-G03 | Indicar claramente que es 1 persona | MUST |

## 6. Criterios de aceptación

| ID | Criterio | Método |
|---|---|---|
| CA-R01 | El video se ve y se reconecta solo | Cortar y verificar |
| CA-R02 | Los botones responden y cambian de estado | Clic + inspección |
| CA-R03 | Etiquetas explícitas del estado | Inspección visual |
| CA-R04 | **El modelo facial sigue intacto** | SHA-256 antes/después |
| CA-R05 | **El dataset facial sigue intacto** | Conteo antes/después |
| CA-E01 | 3 emociones capturadas | ≥ 20 fotos por emoción |
| CA-E02 | Modelo de emociones entrenado | Archivo + métricas |
| CA-E03 | Emoción reconocida en vivo | Distancia ≤ umbral |
| CA-E04 | Botón de emociones independiente | Toggle funcional |
| CA-E05 | El facial funciona con emociones apagadas | Prueba |
| CA-G01 | El gemelo muestra identidad + emoción | JSON |

## 7. Fases

| Fase | Contenido | Entregable |
|---|---|---|
| **R** | Recuperación: arranque verificado, video robusto, toggles | Web funcionando |
| **E1** | Captura de emociones (3 clases × 1 persona) | Dataset de emociones |
| **E2** | Entrenamiento y validación del modelo de emociones | Modelo + métricas |
| **E3** | Inferencia de emociones + gemelo digital | UI + estado |

> Fase R se ejecuta **ya**. E1 requiere la participación del usuario
> (poner cara de cada emoción ante la cámara).

## 8. Riesgos

| Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|
| El proceso vuelve a caer | Media | Alto | Arranque verificado + auto-reconexión del video |
| LBPH de emociones confunde expresiones | **Alta** | Medio | Documentar como limitación; no prometer precisión |
| Pocas fotos por emoción | Media | Alto | Mínimo 20 por emoción |
| La cámara falla al init (~50 %) | Alta | Alto | Reintentos (ya implementado) |
| Dañar el modelo facial | **Baja** | **Crítico** | Rutas separadas + verificación SHA-256 |

**Advertencia honesta sobre emociones:** LBPH distingue texturas faciales, no
comprende emociones. Con una sola persona y 3 clases puede alcanzar resultados
útiles en demo, pero **no es un detector de emociones fiable**. Se documentará
como limitación, sin inflar métricas.

## 9. Trazabilidad

| Requisito | Criterio | Evidencia |
|---|---|---|
| RF-R01 | CA-R01 | Prueba de reconexión |
| RF-R04 | CA-R02 | Log de arranque |
| RF-T01/02 | CA-R03 | Captura de UI |
| C1 | CA-R04 | SHA-256 del modelo |
| C2 | CA-R05 | Conteo del dataset |
| RF-E01 | CA-E01 | `Fotografias/emociones/` |
| RF-E03 | CA-E02 | Reporte de entrenamiento |
| RF-E04 | CA-E03 | Inferencia en vivo |
| RF-E05 | CA-E04 | Toggle |
| RF-G01 | CA-G01 | `/api/status` |

## 10. Fuera de alcance

- Reconocimiento facial multiusuario.
- Detección de emociones en varias personas.
- Publicación en Internet (sigue pendiente y sin autorizar).
- Sustituir el modelo facial existente.