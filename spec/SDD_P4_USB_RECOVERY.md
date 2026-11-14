# SDD-P4 — Recuperación USB, autodetección y validación física ESP32-CAM

| Campo | Valor |
|---|---|
| ID | SDD-P4-USB-RECOVERY |
| Versión | 1.0 |
| Fecha | 2026-11-13 |
| Autor | Fredy Alejandro Sarmiento Torres |
| Estado | **Fase 0 completada** — auditoría y especificación |
| Antecede a | SDD-P4.1, SDD-P4.2 (vigentes) |

---

## 1. Problema

Tras el flasheo app-only del firmware corregido (commit `7b73d2a`), la
validación física quedó incompleta:

1. El flasheo **se completó con éxito** (`Hash of data verified`).
2. Los reinicios por el bucle `HTTP_SERVER_FAIL` **se detuvieron**:
   0 reinicios en 100 s, uptime de 118 s (antes: reinicio cada ~50 s).
3. La cámara inicializó (`PID=0x3660`, OV3660).
4. **Durante la medición de estabilidad, el adaptador FTDI se desenumeró**
   y la placa dejó de responder por Wi-Fi.

**Estado actual verificado:** `FTDI AUSENTE`, `0 puertos COM`, sin respuesta
Wi-Fi. El enlace USB cayó físicamente (patrón ya documentado el 2026-11-08 y
2026-11-10).

### Observación pendiente de aclarar

Tras el flasheo se midió **1 reinicio a los ~35 s** con ~12 s sin responder.
Es una mejora sustancial frente al bucle anterior, pero **no es cero**. No se
puede distinguir si es:

- (a) otra ruta de saturación pendiente en el firmware, o
- (b) el cable/contacto que ya empezaba a fallar.

**No se declara resuelto del todo.** Requiere medición con el enlace estable.

## 2. Objetivos

1. **Recuperar** el enlace USB sin flashear, reiniciar ni escribir en Flash.
2. **Detectar** el dispositivo sin tomar posesión del puerto COM.
3. **Distinguir** con precisión los cuatro niveles de validación.
4. **Supervisar** conexión y desconexión con arranque controlado del servidor.
5. **Reflejar** el estado real en la web, sin afirmar lo no confirmado.
6. **Aclarar** el reinicio residual de ~35 s.

## 3. Alcance y exclusiones

### Dentro

- Diagnóstico USB de solo lectura (sin abrir COM).
- Supervisor de detección con espera de estabilización.
- Recuperación del enlace mediante intervención física del usuario.
- Validación física por niveles.
- Pruebas idempotentes de software y simulación.
- Interfaz web con estados honestos.

### Fuera

- **Flasheo** de firmware (cualquier forma).
- Escritura en Flash, cambio de particiones, bootloader.
- Modificación del modelo facial o del umbral 106.
- Publicación en Internet.
- Reconocimiento multiusuario o de emociones en varias personas.

## 4. Los cuatro niveles de validación (regla central)

> **No confundir disponibilidad del puerto, comunicación serial,
> inicialización de cámara y captura real.**

| Nivel | Estado | Cómo se demuestra |
|---|---|---|
| **N1** | `FTDI_DETECTADO` | Windows enumera VID `0403` PID `6001` |
| **N2** | `COM_DISPONIBLE` | Existe un puerto COM asociado |
| **N3** | `DISPOSITIVO_VALIDADO` | El firmware responde (HTTP `/health` o comando `S`) |
| **N4** | `CAMARA_VALIDADA` | `camera.initialized=true` **y** un JPEG decodificable |

**Regla:** un nivel nunca implica el siguiente. `COM_DISPONIBLE` **no** es
`CAMARA_VALIDADA`. Un HTTP 200 **no** demuestra captura real.

## 5. Arquitectura (existente, no se duplica)

```
scripts/monitor_usb.ps1        Supervisa: detecta, NO abre el puerto
src/hardware/usb_detector.py   Enumera por VID/PID, sin tomar posesión
src/hardware/device_manager.py Valida y aplica la maquina de estados
src/camera/camera_manager.py   Unico propietario de la camara
src/orchestration/process_manager.py  4 procesos, exclusion mutua
src/web/app.py                 Presenta el estado real
```

**Separación de responsabilidades (L10):** el supervisor **detecta**; el
administrador de dispositivo **valida**; el de cámara **controla**; la web
**presenta**.

## 6. Máquina de estados

```
SIN_DISPOSITIVO
      │  USB conectado
      ▼
FTDI_DETECTADO  ──(espera de estabilizacion 2 s)──►
      │
      ▼
COM_DISPONIBLE
      │  validacion por protocolo
      ▼
VALIDANDO_DISPOSITIVO ──fallo──► ERROR_RECUPERABLE
      │  exito
      ▼
DISPOSITIVO_VALIDADO
      │  captura inicial
      ▼
CAMARA_VALIDADA ──► CAMARA_INACTIVA ──► PROCESO_ACTIVO
                                            │
      USB retirado  ◄───────────────────────┘
      ▼
DESCONECTADO  (servidor SIGUE ACTIVO; LED NO CONFIRMADO)
      │  reconexion
      └────────────► SIN_DISPOSITIVO
```

## 7. Requisitos funcionales

| ID | Requisito | Prioridad |
|---|---|---|
| RF-01 | Detectar FTDI por VID/PID **sin abrir** el puerto | MUST |
| RF-02 | Espera de estabilización antes de declarar conectado | MUST |
| RF-03 | Distinguir los 4 niveles N1-N4 | MUST |
| RF-04 | No declarar `CAMARA_VALIDADA` sin JPEG decodificable | MUST |
| RF-05 | Iniciar el servidor solo si no existe otro | MUST |
| RF-06 | Abrir el navegador **una sola vez** por conexión | MUST |
| RF-07 | No abrir pestañas repetidas por cada sondeo | MUST |
| RF-08 | Al desconectar: marcar `NO CONFIRMADO`, no afirmar LED apagado | MUST |
| RF-09 | Mantener el servidor activo tras desconectar | MUST |
| RF-10 | No iniciar inferencia/entrenamiento automáticamente | MUST |
| RF-11 | No enviar comandos a la placa al detectar USB | MUST |
| RF-12 | Registro de transiciones con hora y motivo | SHOULD |
| RF-13 | Web con los 9 estados mínimos | MUST |
| RF-14 | Mensajes concretos de acción requerida | MUST |

## 8. Requisitos no funcionales

| ID | Requisito | Meta |
|---|---|---|
| NFR-01 | Sondeo sin saturar | ≥ 2 s, solo cambios de estado |
| NFR-02 | Pruebas idempotentes | Repetibles sin estado previo |
| NFR-03 | Una sola instancia de servidor | 1 socket en :8000 |
| NFR-04 | Sin procesos huérfanos | Verificado tras cada prueba |
| NFR-05 | Datos biométricos fuera de Git | `git check-ignore` |
| NFR-06 | Sin ciclos de alimentación | 1 reconexión autorizada |

## 9. Riesgos

| ID | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R1 | El enlace USB vuelve a caer | **Alta** | Alto | Supervisor + mensaje de acción; sin ciclos repetidos |
| R2 | Reinicio residual de ~35 s sin explicar | Media | Medio | Medir con enlace estable; no declararlo resuelto |
| R3 | Arduino IDE ocupa COM11 | Media | Medio | Detectar antes; pedir cierre del Monitor Serie |
| R4 | Fallo de cámara intermitente (~50 %) | Alta | Medio | P3 (medir 5 V/3 V) y P6 (reseat FFC) pendientes |
| R5 | Servidor duplicado | Baja | Medio | Comprobar socket, no procesos |
| R6 | Declarar PASS sin prueba física | Media | **Alto** | Niveles N1-N4 separados; `NOT TESTED` explícito |

## 10. Criterios de aceptación

| ID | Criterio | Nivel |
|---|---|---|
| CA-01 | Diagnóstico USB sin abrir COM | N1 |
| CA-02 | FTDI detectado tras reconectar | N1 |
| CA-03 | COM disponible identificado | N2 |
| CA-04 | Supervisor sin sondeo excesivo | N1 |
| CA-05 | Servidor único reutilizado | — |
| CA-06 | Navegador abierto una sola vez | — |
| CA-07 | Comunicación confirmada (protocolo) | N3 |
| CA-08 | Cámara OV3660 inicializada | N4 |
| CA-09 | LED apagado y **confirmado** | N4 |
| CA-10 | Sin bucle `HTTP_SERVER_FAIL` | N3 |
| CA-11 | Sin reinicios en la ventana observada | N3 |
| CA-12 | Captura JPEG válida (SOI/EOI, 640×480) | N4 |
| CA-13 | Inferencia facial con frames reales | N4 |
| CA-14 | Estado honesto al desconectar | — |
| CA-15 | Servidor activo tras desconexión | — |
| CA-16 | Datos biométricos fuera de Git | — |

> Todo criterio físico se marca `NOT TESTED` mientras no se ejecute con la
> placa conectada. **No se aprueba por simulación.**

## 11. Estrategia de pruebas

| Tipo | Origen | Hardware |
|---|---|---|
| Unitarias | `SOFTWARE_ONLY` | No |
| Integración software | `SOFTWARE_ONLY` | No |
| Simulador | `SIMULATED` | No |
| USB Windows | `HARDWARE_VERIFIED` | Sí |
| Cámara física | `HARDWARE_VERIFIED` | Sí |
| Inferencia real | `HARDWARE_VERIFIED` | Sí |

### Pruebas idempotentes (L9)

Cada prueba limpia el estado al empezar. La lección ya se aplicó en P4.2 tras
detectar que una ejecución previa contaminaba los resultados.

## 12. Evidencias esperadas

```
spec/SDD_P4_USB_RECOVERY.md                       (este documento)
evidence/diagnostico/usb_recovery_<TS>.txt        diagnostico de enumeracion
evidence/usb/supervisor_<TS>.jsonl                transiciones del supervisor
evidence/usb/validacion_fisica_<TS>.json          niveles N1-N4
evidence/firmware/estabilidad_<TS>.json           uptime y reinicios
evidence/sdd/SDD_P4_USB_REPORT.md                 informe final
```

## 13. Protocolo de intervención humana

Toda acción física se solicita con el formato:

```
ACCIÓN REQUERIDA
FASE / MOTIVO / ACCIÓN EXACTA / ESTADO DEL CABLE / ESTADO DE LA PLACA
ARDUINO IDE / VISUAL STUDIO CODE / DURACIÓN / QUÉ OBSERVAR / RESPUESTA
NO REALIZAR
```

Sin confirmación del usuario **no se avanza**. No se simula una acción física.

## 14. Comandos de diagnóstico disponibles en el firmware

Inspeccionados en `firmware/esp32cam_dual/esp32cam_dual.ino` (no inventados):

| Comando | Respuesta | Escritura |
|---|---|---|
| `S` | `STATUS PID=0x.. READY=1 FW=.. HTTP=..` | ❌ ninguna |
| `W` | `WIFI status=.. ip=.. rssi=.. heap=..` | ❌ ninguna |
| `P` / `C` | `JPEG_BEGIN <n>` + bytes + `JPEG_END` | usa cámara |

**`S` y `W` son de solo lectura** y sirven para validar el nivel N3 sin
provocar reinicios ni escrituras.

### Efecto de DTR/RTS al abrir el puerto

Abrir COM11 con pyserial puede conmutar DTR/RTS. En el FTDI del proyecto:

- **DTR → GPIO0** y **RTS → EN** del ESP32.
- Si la apertura los conmuta, **puede provocar un reinicio**.

**Mitigación aplicada:** las comprobaciones de disponibilidad se hacen con
`dsrdtr=False` y `rtscts=False`, y solo cuando es imprescindible.