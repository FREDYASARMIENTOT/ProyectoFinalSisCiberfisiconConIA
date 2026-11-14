# SDD-P4.1 — Informe de auditoría inicial (sin hardware)

| Campo | Valor |
|---|---|
| Fecha | 2026-11-13 |
| Fase | 1 — Auditoría del repositorio |
| Estado físico | **ESP32-CAM DESCONECTADA** (0 puertos COM detectados) |
| Origen de los datos | `SOFTWARE_ONLY` |
| Commit base | `7b73d2a` |

---

## 1. Estado físico verificado

```
Puertos COM disponibles: NINGUNO
```

Confirmado por enumeración real del sistema. **No se intentó abrir COM11.**
No se interpreta la ausencia como fallo del firmware.

## 2. Estado de Git

| Elemento | Valor |
|---|---|
| Rama | `master` |
| Último commit | `7b73d2a` fix(firmware): bucle infinito HTTP_SERVER_FAIL… |
| Working tree | Modificado: `.gitignore` + carpetas nuevas |

### Trabajo preservado antes de empezar (commit `7b73d2a`)

Se encontró un cambio **sin commitear** en el firmware: la corrección del
bucle infinito. **Se preservó íntegro**, sin sobrescribirlo. Contenía:

- `startServer()` devolviendo `bool`
- `HTTP_MAX_RETRIES` = 4 con espera creciente
- Una sola línea de error en vez de miles por segundo

Verificado con comprobación de texto antes de commitear.

## 3. Estructura real del repositorio

| Ruta | Estado |
|---|---|
| `firmware/` | existe (60 archivos) |
| `src/` | existe (19 archivos) |
| `src/web/` | existe (10 archivos) |
| `scripts/` | existe (25 archivos) |
| `spec/` | existe (12 archivos) |
| `modelos/` | existe (3 archivos) |
| `evidence/` | existe (243 archivos) |
| `.vscode/` | existe (3 archivos) |

### Carpetas que la misión pedía y NO existían (creadas)

`src/hardware/`, `src/camera/`, `src/orchestration/`, `src/training/`,
`data/`, `evidence/sdd/`, `evidence/usb/`, `evidence/emociones/`,
`modelos/lbph/emociones/`.

## 4. Protección de datos (acción prioritaria)

### Problema detectado

`.gitignore` **NO ignoraba `data/`**. Las fotografías de emociones habrían
entrado al repositorio — datos biométricos personales.

### Corrección aplicada

```gitignore
data/
!data/.gitkeep
!data/**/.gitkeep
modelos/lbph/emociones/*.yml
```

**Verificado con `git check-ignore`:**
- `data/emociones/alegre/foto.png` → **IGNORADO** ✅
- `data/.gitkeep` → **versionado** (mantiene la carpeta) ✅

## 5. Preservación de lo que funciona

| Activo | Estado | Comprobación |
|---|---|---|
| Modelo facial LBPH | ✅ intacto | SHA `B043DDEF…68DD0` |
| Dataset facial | ✅ intacto | 86 fotos |
| Umbral facial 106 | ✅ sin cambios | — |
| Firmware dual | ✅ corregido y commiteado | `7b73d2a` |
| Respaldo de Flash 4 MB | ✅ presente | 64/64 bloques |
| Evidencias históricas | ✅ intactas | 243 archivos |

## 6. Arquitectura implementada (Fases 2, 3, 5)

```
src/
  hardware/
    interfaces.py       Contrato comun + Origen (HARDWARE_VERIFIED/SIMULATED)
    esp32_simulator.py  Dispositivo SIMULADO con marca visible en cada frame
    usb_detector.py     Deteccion por VID/PID FTDI 0403:6001 (sin abrir puerto)
    device_manager.py   Singleton, maquina de estados, un unico propietario
  camera/
    camera_manager.py   Administrador UNICO de camara; un solo propietario
  orchestration/
    process_manager.py  4 procesos con exclusion mutua garantizada
```

### Decisión de diseño clave

**La aplicación no depende de COM11.** Habla solo con la interfaz
`HardwareCamara`, que tiene dos implementaciones: real y simulada.

## 7. Máquina de estados

```
NO_DEVICE -> USB_DETECTED -> VALIDATING_DEVICE -> DEVICE_READY
    -> CONNECTED_IDLE -> CAMERA_INITIALIZING -> CAMERA_READY
    -> [4 procesos] -> STOPPING -> CONNECTED_IDLE
Estados extra: DEVICE_ERROR, CAMERA_ERROR, DISCONNECTED
```

### Estado inicial obligatorio verificado

| Indicador | Valor |
|---|---|
| DISPOSITIVO | `CONNECTED_IDLE` |
| CÁMARA | `INACTIVA` |
| LED | apagado, **confirmado** |
| VIDEO | detenido |
| PROCESO | `NINGUNO` |

## 8. Pruebas ejecutadas (sin hardware)

| Suite | Resultado | Origen |
|---|---|---|
| `test_device_simulator.py` | **14/14 PASS** | `SIMULATED` |
| `test_process_exclusivity.py` | **12/12 PASS** | `SIMULATED` |

### Garantías anti-engaño verificadas

| Prueba | Resultado |
|---|---|
| S3 — El simulador se declara SIMULADO | ✅ |
| S6 — La lectura de estado NO cambia el LED | ✅ |
| S11 — El frame simulado lleva marca visible (2022 px) | ✅ |
| S13 — Tras desconectar, el LED queda **no confirmado** | ✅ |
| E9 — Detener la cámara apaga el LED | ✅ |
| E12 — No se afirma corte eléctrico del sensor | ✅ |

## 9. Causa raíz del ciclo del LED (documentada)

**No era el LED.** Era esta cadena:

1. Cámara falla al inicializar (`ESP_FAIL`)
2. `httpd_start()` falla por memoria (`error in listen 112`)
3. **Bug**: `startServer()` no informaba del fallo → reintentos sin límite
4. **385 584 líneas de error en 70 s** saturaban la CPU
5. La CPU saturada provocaba **reinicios** (uptime nunca > 60 s)
6. **Cada reinicio enciende el flash GPIO4** → ciclo 20-30 s ON / 1 s OFF

**Corregido en `7b73d2a`. NO flasheado** (requiere autorización).

## 10. Riesgos abiertos

| ID | Riesgo | Mitigación |
|---|---|---|
| R1 | Framework `src/training/` no implementado aún | Pendiente Fase 8 |
| R2 | Supervisor USB de Windows no implementado | Pendiente Fase 4 |
| R3 | Interfaz web no conectada a la nueva arquitectura | Pendiente Fase 9 |
| R4 | Firmware corregido **sin flashear** | Requiere autorización |
| R5 | Fallo de cámara intermitente (~50 %) sin causa raíz | P3 (medir 5 V/3 V) y P6 (reseat FFC) |

## 11. Criterios de aceptación — estado

### Desarrollo sin hardware

| ID | Criterio | Estado |
|---|---|---|
| P4-01 | Repositorio auditado | **PASS** |
| P4-02 | El simulador funciona | **PASS** |
| P4-03 | Los 4 procesos tienen estados definidos | **PASS** |
| P4-04 | Administrador de cámara con único propietario | **PASS** |
| P4-05 | Control del LED con única ruta de escritura | **PASS** |
| P4-06 | La cámara no se activa en reposo | **PASS** |
| P4-07 | El video no se inicia automáticamente | **PASS** |
| P4-08 | Interfaz emocional con 3 clases | `NOT TESTED` (pendiente Fase 8) |
| P4-09 | Pruebas de software pasan | **PASS** (26/26) |
| P4-10 | Sin servidores duplicados en pruebas | **PASS** |

### Hardware

| ID | Criterio | Estado |
|---|---|---|
| P4-11 … P4-22 | USB, cámara, procesos, emociones, desconexión | **NOT TESTED** (placa desconectada) |

> Los criterios P4-11 a P4-22 **no pueden aprobarse por simulación** y así se
> declaran. No se mezclan resultados simulados con reales.

## 12. ¿Requiere intervención del usuario?

**NO** para continuar. Queda trabajo sin hardware:

- Fases 4, 8 y 9 (supervisor USB, entrenamiento emocional, interfaz web)
- Resto de pruebas de software

La conexión física se solicitará **solo cuando sea indispensable** (Fase 11),
con el formato de acción requerida.