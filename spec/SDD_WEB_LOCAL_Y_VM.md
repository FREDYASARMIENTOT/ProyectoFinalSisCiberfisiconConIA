# SDD — Web local y publicación en VM con anotación de inferencia

| Campo | Valor |
|---|---|
| ID | SDD-WEB-01 |
| Versión | 1.0 |
| Fecha | 2026-11-11 |
| Autor | Fredy Alejandro Sarmiento Torres |
| Estado | **Aprobado** — Fase 1 en ejecución |
| Objetivo | Servir la inferencia facial anotada por web local y publicarla en una VM de Google Cloud con dominio DuckDNS |

---

## 1. Objetivo

Convertir la demo de escritorio (`src/demo_inferencia.py`, ventana OpenCV) en un
**servicio web** que:

1. Sirva el **video en vivo anotado** (recuadro **rojo** sin inferencia, **verde**
   al inferir) con la etiqueta del usuario entrenado.
2. Funcione **localmente** (`http://127.0.0.1:8000`) en Fase 1.
3. Se **publique** en una VM de Google Cloud con dominio gratuito **DuckDNS** en Fase 2.
4. Consuma la cámara **priorizando USB (COM11)** y use Wi-Fi solo si el USB no está.

## 2. Restricciones duras (verificadas, no supuestas)

| # | Restricción | Consecuencia de diseño |
|---|---|---|
| R1 | Solo el PC tiene el modelo LBPH y el adaptador USB | **La inferencia y el dibujo del recuadro ocurren en el PC** |
| R2 | El firmware cargado en la ESP32 es de **captura por serie** (`P`/`C`); **no** transmite por Wi-Fi | La ruta Wi-Fi **requiere firmware nuevo** y queda fuera de Fase 1 |
| R3 | Reflashear toca bootloader/particiones, riesgo que el proyecto evita | Fase 1 **no reflashea**; USB es la ruta por defecto |
| R4 | La VM de Google Cloud **no ve el USB** ni la cámara | La VM sirve **solo la web** y se conecta al PC por túnel |
| R5 | Obligatorio: la etiqueta dice **"Fredy Alejandro Sarmiento Torres"** | El manifiesto actual tiene `Fredy`; se añade el nombre completo |
| R6 | Umbral ya calibrado en vivo = **106** (ver `INFERENCIA_LIVE_2026-11-11.md`) | Se usa 106, no 75 |
| R7 | Distancia futura del usuario: **~1 metro** | Se documenta como condición de operación |

## 3. Requisitos funcionales

| ID | Requisito | Prioridad | Verificación |
|---|---|---|---|
| RF-W01 | Servir UI web en `http://127.0.0.1:8000` | MUST | HTTP 200 + HTML |
| RF-W02 | Endpoint de frames anotados (`/video`) | MUST | MJPEG con recuadro |
| RF-W03 | Recuadro **rojo** si no hay inferencia válida | MUST | Píxeles del borde |
| RF-W04 | Recuadro **verde** si la inferencia es `conocido` | MUST | Píxeles del borde |
| RF-W05 | Etiqueta **"Fredy Alejandro Sarmiento Torres"** sobre el video | MUST | Texto renderizado |
| RF-W06 | Endpoint de estado JSON (`/api/status`) | MUST | JSON con distancia/umbral |
| RF-W07 | Endpoint de eventos (`/api/events`) | SHOULD | Historial JSON |
| RF-W08 | Prioridad USB: si COM11 está disponible, se usa | MUST | Log de selección |
| RF-W09 | Fallback a Wi-Fi si el USB no está | SHOULD | Log de selección |
| RF-W10 | Selección de fuente **automática** y registrada | MUST | Campo `source` en estado |

## 4. Requisitos no funcionales

| ID | Requisito | Meta |
|---|---|---|
| NFR-W01 | Latencia de inferencia | ≤ 60 ms |
| NFR-W02 | Sin dependencias de build JS (HTML/JS estático) | 0 pasos de build |
| NFR-W03 | Reconexión automática si cae el puerto | ≤ 10 s |
| NFR-W04 | El estado refleja fuente activa y motivo | Siempre |
| NFR-W05 | No exponer el puerto serie a la red | Solo el PC lo abre |
| NFR-W06 | Sin credenciales en el repositorio | `.gitignore` |

## 5. Arquitectura

```
┌──────────────────── PC Windows (192.168.1.36 / .93) ─────────────────────┐
│                                                                          │
│  ESP32-CAM ──USB COM11──▶ SerialCamera ──┐                               │
│                                          │                               │
│  (Wi-Fi, opcional) ──────▶ WifiCamera ───┤                               │
│                                          ▼                               │
│                              ┌───────────────────────┐                   │
│                              │  Pipeline (hilo)      │                   │
│                              │  YuNet → LBPH → umbral│                   │
│                              └───────────┬───────────┘                   │
│                                          │ FrameAnotado (rojo/verde)     │
│                                          ▼                               │
│                              ┌───────────────────────┐                   │
│                              │  FastAPI + uvicorn    │                   │
│                              │  /  /video /api/status│                   │
│                              └───────────┬───────────┘                   │
└──────────────────────────────────────────┼───────────────────────────────┘
                                           │ 127.0.0.1:8000
                                           │
        Fase 1: navegador local ◀──────────┘
        Fase 2: túnel SSH/Cloudflare ◀── VM Google Cloud ◀── DuckDNS
```

**Principio rector:** el PC es dueño del hardware y del modelo. La VM es una
ventana pública, nunca la fuente de verdad.

## 6. Fases

### Fase 1 — Web local (esta sesión)

| ID | Entregable | Criterio de aceptación |
|---|---|---|
| F1-01 | Módulo de fuente de frames con prioridad USB | `source=usb` cuando COM11 existe |
| F1-02 | Pipeline de inferencia reutilizable (hilo) | Procesa sin bloquear la web |
| F1-03 | Anotador rojo/verde + etiqueta | CA-W03, CA-W04, CA-W05 |
| F1-04 | App FastAPI con `/`, `/video`, `/api/status` | HTTP 200 verificados |
| F1-05 | Etiqueta "Fredy Alejandro Sarmiento Torres" | Renderizada sobre el video |
| F1-06 | Evidencia de la fase | Informe + capturas |

### Fase 2 — Publicación (posterior)

| ID | Entregable | Criterio |
|---|---|---|
| F2-01 | Instancia VM Google Cloud (e2-micro) | `gcloud compute ssh` funciona |
| F2-02 | Reverse proxy (Caddy/Nginx) + TLS | HTTPS válido |
| F2-03 | Túnel PC → VM | El video remoto muestra anotación |
| F2-04 | DuckDNS apuntando a la IP de la VM | Resolución pública correcta |
| F2-05 | Reporte de despliegue | URLs y hashes |

> **Fase 2 no se ejecuta en esta sesión.** Requiere que Fase 1 esté verde y
> decisiones de coste/seguridad (la VM es de pago y el video facial es dato
> sensible: la exposición pública debe autorizarse explícitamente).

## 7. Criterios de aceptación

| ID | Criterio | Método |
|---|---|---|
| CA-W01 | La web responde en 127.0.0.1:8000 | `curl` |
| CA-W02 | `/video` entrega MJPEG | `curl` + content-type |
| CA-W03 | Sin rostro ⇒ recuadro rojo / sin recuadro verde | Inspección de frame |
| CA-W04 | Con rostro conocido ⇒ recuadro verde | Inspección de frame |
| CA-W05 | La etiqueta muestra el nombre completo | OCR visual / captura |
| CA-W06 | `/api/status` reporta distancia y umbral | JSON |
| CA-W07 | `source` reporta `usb` con COM11 presente | JSON |
| CA-W08 | La latencia media es ≤ 60 ms | JSON |
| CA-W09 | La UI funciona con el puerto ocupado y se recupera | Prueba de reconexión |

## 8. Riesgos

| Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|
| Cámara falla al init (~10–25 %) | Alta | Medio | Reintentos de arranque (ya probado) |
| USB se desenumera (histórico) | Media | Alto | Fallback a Wi-Fi; mensaje claro en UI |
| Exponer video facial en Internet | Media | **Alto** | Fase 2 requiere autorización explícita; token de acceso |
| Coste de la VM | Media | Medio | e2-micro; apagar cuando no se use |
| La VM pierde el túnel | Media | Medio | Reconexión automática (`systemd` + `autossh`) |

## 9. Trazabilidad

| Requisito | Criterio | Evidencia Fase 1 |
|---|---|---|
| RF-W01 | CA-W01 | `WEB_LOCAL_2026-11-11.md` |
| RF-W02 | CA-W02 | `/video` |
| RF-W03 | CA-W03 | Frame sin rostro |
| RF-W04 | CA-W04 | Frame con rostro |
| RF-W05 | CA-W05 | Captura de UI |
| RF-W06 | CA-W06 | `/api/status` |
| RF-W08 | CA-W07 | Campo `source` |
| NFR-W01 | CA-W08 | `latency_ms` |
| NFR-W03 | CA-W09 | Log de reconexión |

## 10. Fuera de alcance

- Firmware Wi-Fi nuevo (requiere flasheo; decisión separada).
- Anotación dentro de la ESP32.
- Autenticación biométrica de alta seguridad.
- Multiusuario / múltiples identidades.
- Servo (descartado en v1).