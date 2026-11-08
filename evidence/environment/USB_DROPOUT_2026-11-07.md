# Registro de desconexiones USB y estado del respaldo

| Campo | Valor |
|---|---|
| Fecha | 2026-11-07 |
| Puerto | `COM11` (FTDI FT232R, `VID_0403:PID_6001`, serial `A5069RR4`) |
| Dispositivo | ESP32-D0WD-V3 rev 3.1, 4 MB, PSRAM OK |
| Objetivo | Respaldo completo de 4 MB antes de cualquier escritura |
| Estado | **PAUSADO** por inestabilidad del enlace USB (instrucción del usuario) |

## 1. Eventos

| Hora | Evento | Bloques completos | Acción |
|---|---|---|---|
| 21:24:09 | Inicio del respaldo en bloques de 64 KB | — | — |
| 21:25:08 | Bloque 8: `PermissionError(13, 'Acceso denegado')`; el puerto desaparece (`FileNotFoundError`) | 7/64 | Se detiene el proceso |
| 21:32 | El usuario reconecta el adaptador; COM11 vuelve | 7/64 | — |
| 21:33:24 | Reanudación con `-Resume`; se reutilizan los 7 bloques | 7/64 | — |
| 21:34:04 | Bloque 12: `Puerto COM11 ausente`; reaparece a las 21:34:09 (5 s) | 11/64 | El script espera y continúa |
| 21:34:19 | Bloque 13 completado; se detiene por instrucción del usuario | **13/64** | Proceso cancelado |

## 2. Estado actual del respaldo

| Elemento | Valor |
|---|---|
| Bloques completos | **13 de 64** |
| Cobertura | `0x000000`–`0x0CFFFF` (832 KB de 4 MB) |
| Tamaño de cada bloque | 65 536 bytes (todos) |
| Archivo concatenado | **No generado** |
| SHA-256 del respaldo | **Pendiente** |
| Integridad verificada | Parcial: cabecera ESP y tabla de particiones del bloque 0 |
| Ubicación | `evidence/environment/flash_backup/_chunks_original_flash_2026-11-07/` |
| Manifiesto | `partial_chunks_manifest_2026-11-07.sha256` |

## 3. Comprobaciones de integridad realizadas

| Comprobación | Resultado |
|---|---|
| Bloque 0: byte `0x1000` | `0xE9` (cabecera de imagen ESP válida) |
| Bloque 0: bytes `0x8000–0x8001` | `0xAA 0x50` (tabla de particiones válida) |
| Tamaño de los 13 bloques | 65 536 bytes cada uno |
| SHA-256 por bloque | Registrado en el manifiesto |
| Huecos | Ninguno entre 0x000000 y 0x0CFFFF |

> La integridad **global** (4 MB, SHA-256 del archivo final y relectura) no puede declararse hasta completar los 64 bloques.

## 4. Investigación de la desaparición de COM11

| Hipótesis | Evidencia | Estado |
|---|---|---|
| Suspensión selectiva de USB | `powercfg` muestra la configuración de suspensión selectiva **deshabilitada** | Descartada |
| Hub externo inestable | El FTDI cuelga directamente de `USB\ROOT_HUB30` | Descartada |
| Otro proceso usando el puerto | El puerto se abrió y funcionó; la desaparición es a nivel USB (`FileNotFoundError`), no `Access denied` persistente | Descartada como causa principal |
| Cable/conector USB | El dispositivo desaparece y reaparece; no hay eventos en el log de Sistema | **Probable** |
| Alimentación del adaptador/placa | El FTDI es bus-powered; la ESP32-CAM consume corriente variable | **Probable** |
| Adaptador FTDI defectuoso | Ocurre tras varios minutos de operación sostenida | Posible |

## 5. Acciones recomendadas antes de reintentar

1. **Cambiar el cable USB** por uno corto y de datos (no solo carga).
2. **Conectar directamente a un puerto USB 2.0 trasero** del PC; evitar hubs y adaptadores.
3. **No mover el cable ni la placa** durante el respaldo.
4. Si el adaptador lo permite, **alimentar la ESP32-CAM con 5 V externos estables** (sin retirar la alimentación del adaptador; verificar el esquema).
5. Reintentar con bloques de 64 KB y `-Resume`; si vuelve a caer, **detener y reportar**, no insistir.
6. Si persiste, probar otro adaptador USB-UART o una fuente powered hub.

## 6. Reanudación

```powershell
.\scripts\detect_ports.ps1 -Probe
.\scripts\backup_flash.ps1 -Port COM11 -Output evidence\environment\flash_backup\original_flash_2026-11-07.bin -Resume -WaitPortSeconds 15 -PauseMs 300
```

Al finalizar deben cumplirse: 64 bloques de 65 536 bytes, archivo de 4 194 304 bytes, SHA-256, cabecera `0xE9`, particiones `0xAA 0x50` y relectura de bloques.

## 7. Lo que NO se ha hecho

- No se ha borrado ni escrito la flash.
- No se ha flasheado firmware.
- No se ha modificado la configuración del dispositivo.
- No se ha insistido tras la segunda desconexión: se detuvo y se registró.
