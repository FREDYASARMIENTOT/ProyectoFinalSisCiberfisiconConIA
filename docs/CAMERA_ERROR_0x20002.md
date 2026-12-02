# Error `0x20002` en la cámara OV3660 (ESP32-CAM): diagnóstico causal y plan de recuperación

**Estado:** diagnóstico causal en español, evidencia vs hipótesis, sin medición eléctrica todavía.
**Fecha:** 2026-11-14 (amplía y sustituye la lectura del `0x20004` en `CAMERA_ERROR_0x20004.md`).
**Restricciones vigentes al redactar:** no se flashea ni se reinicia físicamente nada; no se abre COM ni se miden tensiones; no se declara la cámara "funcional" hasta comprobar recepción de JPEG completos y continuos.

---

## 1. Resumen ejecutivo

- La cámara NO es funcional de forma fiable hoy. El único estado funcional demostrado fue **transitorio** (10 frames JPEG 640×480 válidos el 08/11) y **no se reproduce sin re-integrabilidad** (power-cycle + recuperación de bus).
- El sensor **responde físicamente** (PID `0x3660` legible tras la recuperación), por lo que **no debe concluirse "sensor dañado"**.
- La causa raíz del `0x20002` **no está confirmada** porque la evidencia disponible es de **software/log**, no de medición eléctrica. La hipótesis principal apunta a una **vía SCCB (I2C) inestable** por alimentación marginal o contacto del módulo, sin descartar otras.
- El mecanismo de recuperación en sofás (`PWDN` + bus recovery de 9 SCL + STOP) es una **mitigación intermitente**, NO un fix. Este documento lo enmarca como tal para no dar falsas expectativas.

---

## 2. Hecho (evidencia directa, no hipótesis)

### 2.1 Cronología observada en logs crudos (evidencia conservada tal cual)

| Fecha/archivo | Error | Lectura SCCB | Interpretación |
|---|---|---|---|
| `_boot_full_2026-11-07.log` | `0x20004` | `[5825]`, `[3802]` (probe fail) | Probe NO detecta el sensor |
| `_boot_after_reconnect_2026-11-07.log` | `0x20002` | `[5825]`, `[3802]` (UXGA 1600×1200, set_framesize) | Sensor detectado; falla escribir resolución |
| `OV3660_STABILIZATION_TEST_2026-11-08.log` | `0x20002` | `[380f]` (VGA) + contador `568e` fail | set_framesize falla en `Y_TOTAL_SIZE_L` |
| `OV3660_RECOVERY_TEST_2026-11-08.log` | init 0x0 | tras power-cycle + bus recovery | **Recuperación PHP intermitente** |

### 2.2 Los tres patrones seguros de fallo en el bus SCCB

1. `E (2576) i2c.master: I2C bus is still busy but software timeout detected` → `W [380f]=0f fail` → `0x20002` (set_framesize).
2. `E (1463) i2c_master: I2C hardware timeout detected` → `W [568e]=11 fail` → `0xffffffff` (probe failed).
3. `W [583a]=15 fail` → `0xffffffff` (probe failed).

El mecanismo central es el mismo: **el bus SCCB queda ocupado** (transferencia previa sin completar / ACK no recibido / SCL-SDA atascado) y **el timeout lo detecta pero la escritura aborta**.

### 2.3 Dos puntos de fallo SCCB distintos (hallazgo central)

- **Punto A — probe/identificación:** fallan registros de detección del sensor (`[568e]`, `[583a]`) → `Camera probe failed` → `0xffffffff`. Sin esto el driver ni siquiera decide modelo.
- **Punto B — set_framesize (probe YA OK):** el ASM8600/OV3660 YA se detectó, pero falla escribir `Y_TOTAL_SIZE_L` (`[380f]`) → `Setting framesize to 640x480 failed` → `ERR_CAMERA_NOT_SUPPORTED` → `0x20002`.

### 2.4 Contraejemplo funcional (evita sobre-diagnóstico)

`OV3660_10FRAME_VALIDATION_2026-11-08.json`:
- tras power-cycle + bus recovery → `esp_camera_init` = 0x0, `PID=0x3660 VER=0x00`, `READY`, `FRAME 16928`.
- 10/10 JPEG 640×480 válidos (14 814–17 058 B declarado == recibido; SOI `ffd8` / EOI `ffd9`).

Consecuencia lógica: **el mismo binario a veces funciona y a veces no** → la falla no es del binario ni de la configuración, sino de una **condición física/eléctrica intermitente en la vía SCCB**.

---

## 3. Evidencia vs Hipótesis

| # | Afirmación | Tipo | Sustento |
|---|---|---|---|
| E1 | El error aparece como `0x20002` (probe OK, falla de escritura framesize) o `0xffffffff`/`0x20004` (probe fail) | **Evidencia** | Logs §2.1–2.2 |
| E2 | La escritura que aborta es `Y_TOTAL_SIZE_L` (`0x380f`), byte bajo del VTS | **Evidencia** | `ov3660_regs.h` del driver `esp32-camera`; `set_framesize` escribe `0x380c–0x380f` |
| E3 | El bus I2C/SCCB queda "busy" y el timeout aborta la escritura | **Evidencia** | Mensajes `I2C bus is still busy` / `hardware timeout` |
| E4 | Tras power-cycle + recuperación de bus la cámara pasa a 0x0 y entrega 10/10 JPEG válidos | **Evidencia** | `10FRAME_VALIDATION` |
| E5 | Sin reintegración, un 2.º arranque vuelve a fallar | **Evidencia** | `RECOVERY_INTERMITTENT` (90 líneas) |
| H1 | **Alimentación marginal** (3.3 V en límite, ruido, caída bajo carga al encender el flash/SCCB) provoca ACK perdido y bus atascado | **Hipótesis** (la más plausible; sin medir) | Requiere multímetro/fuente 5 V/analizador |
| H2 | **Contacto marginal** en el conector del módulo, el FFC o pines SDA/SCL | **Hipótesis** | Sin medir; no tocar FFC ni doble alimentación |
| H3 | Defecto del módulo/sensor en sí | **Hipótesis** de menor probabilidad tras E4 | De descartarse solo tras medir alimentación |
| H4 | Cable USB deficiente o fuente USB portátil incapaz de sostener el pico | **Hipótesis** | Sin confirmar |
| H5 | **Corrección en firmware** (lo que ya se hizo) es una mitigación de software | **Hipótesis (cierta)** | `sccbBusRecovery()` es eficaz pero intermitente → NO estable |

> **Regla de lectura:** E1–E5 son hechos registrados. H1–H5 NO se dan por ciertos; solo son hipótesis de trabajo. En particular **no se modifica el plan de medición por una hipótesis no confirmada**.

---

## 4. Métodos de verificación sin poder aún (PRIORIDAD ALTA, no-medida)

Esto NO es el protocolo de medición (va en un doc aparte, §6). Aquí solo se enmarcan las comprobaciones de software que YA se pudieron hacer y las que requieren medición:

- **Hecho demostrado de SW (no requiere hardware):** el mecanismo PWDN + bus recovery en `esp32cam_capture_recovery.ino` (PWDN pulse L48-54, `sccbBusRecovery()` 9 SCL + STOP en open-drain L58-80) consigue `0x20002` → 0x0. Se documenta como **mitigación**, no como fix.
- **Falta (requiere hardware, NO se hace hoy):** medir 3.3 V en SDA/SCL/PWDN y la alimentación de la placa; comprobar la vía USB; revisar contacto del módulo. El protocolo se prepara (Prioridad 2) y **no se ejecuta sin fotos previas del usuario** (placa, trasera, serigrafía, FTDI, cableado).

---

## 5. Plan de recuperación por etapas (en español)

### Etapa 0 — No hacer (reglas duras)
- NO flashear/compilar/tratar de cargar el binario hasta tener diagnóstico firmado y un cambio propuesto autorizado.
- NO repetir en bucle `esp_camera_init` ni reintentos sin control: la observación muestra no-determinismo.
- NO sobrescribir el respaldo flash (SHA-256 `254D9…ADA`).
- NO abrir COM/serial ni reiniciar físicamente sin permiso.

### Etapa 1 — Mediciones de software (ya disponibles, clasificar)
1. Diferenciar el error en el arranque actual: ¿`[380f]` (probe OK + set_framesize) o `[568e]`/`[583a]` (probe fail)?
2. Registrar cuántos arranques consecutivos dan cada patrón, SIN reintentar en bucle y SIN power-cycle; descontaminar de reinicios no autorizados.
3. Identificar el binario activo (debe ser `esp32cam_dual.ino`, 3.0.0-dual) y confirmar firmware desplegado vs fuente.
4. Confirmar que la vía de lectura de `led`/`status` es `/api/control`+`/api/status` (ver doc de endpoints, Prioridad 3) y no abrir la placa por otro endpoint inexistente.

### Etapa 2 — Mediciones eléctricas (PRIORIDAD 2, SOLO preparar)
> Ejecutar solo con autorización explícita y con fotos previas del cableado/placa. **No medir FFC, no doble alimentación, no 5 V en 3.3 V.**
1. Verificar alimentación: tensiones de placa y del módulo en reposo y bajo carga (encender el LED/SCCB).
2. Confirmar que 3.3 V de SDA/SCL/PWDN estén en rango y sin ruido.
3. Comprobar la vía USB del cable y la capacidad de la fuente (5 V).
4. Revisar contacto físico del módulo/conector/FCC sin tocar.

### Etapa 3 — Prueba controlada de reproducción (no destructiva)
1. Un solo arranque limpio SIN power-cycle → registrar resultado.
2. Si falla, un solo intento de recuperación (PWDN + bus recovery) → registrar si pasa a 0x0.
3. **No** asumir estabilidad: tras una recuperación satisfactoria, verificar una 2.ª arranque en caliente; si falla, se confirma la intermitencia (mitigación, no fix).

### Etapa 4 — Decisión y actualización de firmware (solo con autorización)
- Según resultado de Etapa 2/3, decidir entre (a) corrección de fuente/alimentación, (b) reemplazo del módulo/conector, (c) firmware de contingencia (recovery) con label claramente de **mitigación**.
- Cualquier cambio de firmware se hace con: diagnóstico previo firmado + cambio propuesto + autorización explícita. **No se flashea sin eso.**

### Etapa 5 — Criterio de aceptación (§11)
UNA pestaña → conectar → portal local → estado real → iniciar inferencia facial → video real OV3660 → detectar YuNet → reconocer LBPH → mostrar → detener → liberar → volver a IDLE. Modelo emocional sigue SIN disponibilidad (nunca simular).

> **Regla de cierre:** la cámara solo se declarará funcional cuando se compruebe la recepción de **imágenes JPEG completas y continuas** en la vía real. Hasta entonces el estado reportado es "sensor detectado, funcionalidad no estable".

---

## 6. Lecturas complementarias
- `docs/CAMERA_ERROR_0x20004.md` — patrón análogo del `0x20004` (probe fail) y su evolución al `0x20002` tras reconexión.
- `evidence/firmware/OV3660_RECOVERY_INTERMITTENT_2026-11-08.md` — no-determinismo.
- `evidence/firmware/OV3660_HARDWARE_STABILIZATION_REPORT.md` — `0x380f`=VTS_L y las dos firmas extra.
- Protocolo eléctrico: documento `docs/OV3660_PROTOCOLO_ELECTRICO.md` (Prioridad 2).

---
*Documento de diagnóstico causal — sin ejecución de medidas físicas.*
