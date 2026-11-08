# Guía de identificación física de la placa ESP32-CAM

| Campo | Valor |
|---|---|
| Objetivo | Confirmar modelo de placa, módulo de cámara y conector FFC sin asumir AI-Thinker |
| Estado | **Sin ejecutar**; requiere acción del usuario |
| Riesgo | Bajo si se sigue la guía; no manipular con la placa energizada |

---

## 0. Solicitud concreta (2026-11-08)

**No se recibieron fotografías de la placa.** Para confirmar el pinout y poder cargar el firmware mínimo VGA, necesito exactamente:

1. **Frontal completa** de la placa, con el módulo de cámara y el conector FFC visibles.
2. **Trasera completa**, con la serigrafía legible (modelo, versión, marcas).
3. **Detalle del módulo de cámara**: lente, marcas y conector.
4. **Detalle del conector FFC**: cinta insertada, orientación y número de contactos.

Opcional: foto del adaptador USB y del chip puente.

- Luz difusa, sin flash directo.
- Enfoque nítido; incluir los bordes de la placa.
- No hace falta desconectar nada para las fotos.
- No manipular la cinta con la placa energizada.

Con esas fotos se llenará la tabla de identificación y se confirmará o corregirá el mapa de pines.

---

## 1. Antes de empezar

- **No desconectes nada todavía** si la placa está en uso; primero termina el respaldo pendiente.
- Para fotografiar, **no hace falta desenergizar**: basta con buena luz y no tocar componentes.
- Para revisar la cinta FFC, **sí** hay que desconectar la alimentación (ver §5).

## 2. Fotografías necesarias

| Foto | Qué debe mostrar |
|---|---|
| 1 | Cara frontal completa de la placa, con el módulo de cámara y el conector FFC |
| 2 | Cara trasera completa, con el texto serigrafiado legible |
| 3 | Detalle del módulo de cámara (lente y marcas) |
| 4 | Detalle del conector FFC y de la cinta insertada |
| 5 | Adaptador USB y su conector (si es distinto de la placa) |

**Recomendaciones:**
- Luz difusa, sin flash directo (evita reflejos).
- Enfoque nítido; usa macro si es posible.
- Incluye una regla o moneda para escala.
- No cubras el texto serigrafiado con cables.
- Guarda las fotos en `references/photos/` o súbelas al chat.

## 3. Qué buscar en la placa

| Elemento | Ejemplos / notas |
|---|---|
| Nombre del modelo | `ESP32-CAM`, `ESP32-CAM-MB`, `AI-Thinker`, `TTGO`, `WROVER`, otro |
| Módulo | `ESP-32S`, `ESP32-WROVER`, `ESP32-S` |
| Antena | PCB o conector U.FL |
| Flash/PSRAM | Marcas del chip; no se puede confirmar solo por la foto |
| Cámara | `OV2640`, `OV3660`, `OV5640`; el lente y el conector ayudan |
| Botones | `RST`/`IO0` en la placa o en el adaptador |
| Alimentación | 5 V, 3.3 V, regulador, pin `5V`/`GND` |
| Conector FFC | Número de pines (típicamente 24), orientación de contactos |

> El firmware detectó **OV3660**, pero eso no confirma el modelo comercial de la placa ni el pinout.

## 4. Cómo identificar el módulo de cámara

- Mira la serigrafía del módulo o del lente.
- `OV2640` suele ser un módulo pequeño, con lente plástico; `OV3660`/`OV5640` pueden verse distintos.
- No desmontes el lente ni fuerces el conector.
- Si no hay marca visible, la confirmación vendrá del PID leído por el sketch de diagnóstico (cuando se autorice).

## 5. Revisión visual de la cinta FFC (solo si es necesario)

1. **Desconecta la alimentación** (USB y fuente externa).
2. Espera 10 s.
3. Toca una superficie metálica conectada a tierra.
4. **No uses herramientas metálicas**; usa uñas limpias o un spudger de plástico.
5. Levanta la pestaña del conector **solo unos milímetros**; no la arranques.
6. No saques la cinta si no es necesario; solo verifica que esté recta y a fondo.
7. Si la sacas, insértala recta y con los contactos en la misma orientación; cierra la pestaña sin forzar.
8. Toma una foto antes y después.

Si algo cruje, se dobla o no entra, **detente** y documenta.

## 6. Alimentación

- La ESP32-CAM suele requerir **5 V ≥ 1 A**; el puerto USB puede no bastar.
- No alimentes el servo desde 3.3 V (servo descartado en v1).
- No deshabilites protecciones para “hacer que funcione”.
- Si no tienes multímetro, no improvises: documenta y pide apoyo.

## 7. Qué NO hacer

- No comprar componentes sin demostrar que son necesarios.
- No cambiar el mapa de pines al azar.
- No flashear para “probar”.
- No mover la cinta con la placa energizada.
- No asumir AI-Thinker por la forma.

## 8. Checklist de entrega

- [ ] Foto frontal.
- [ ] Foto trasera.
- [ ] Detalle de cámara.
- [ ] Detalle del conector FFC.
- [ ] Texto serigrafiado legible.
- [ ] Modelo tentativo anotado.
- [ ] ¿Tiene PSRAM? (si se puede leer la marca)
- [ ] ¿Botones RST/IO0?
- [ ] ¿Adaptador USB y chip puente?

Con estas fotos se actualizará `spec/HARDWARE_INVENTORY.md` y se confirmará o corregirá el mapa de pines.
