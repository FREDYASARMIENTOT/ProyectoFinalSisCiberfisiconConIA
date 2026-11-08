# RECOVERY REPORT — 2026-11-07 21:45

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM |
| Raíz | `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA` |
| Fecha/hora | 2026-11-07 21:45 (America/Bogota) |
| Motivo | Cierre inesperado de DeepSeek Harness durante una prueba de tres arranques |
| Estado | **Placa y firmware original intactos** · respaldo 13/64 · sin escrituras |
| Decisión | **No flashear** hasta completar respaldo verificado y recibir autorización |

---

## 0. Resumen para principiantes

La placa está bien y el firmware original **no se ha tocado**. Lo que falló fue el **programa que ejecuta los comandos** (DeepSeek Harness): no pudo iniciar el proceso de Python para la prueba de los tres arranques y se cerró. Esa prueba **no llegó a ejecutarse**, así que no hay tres registros nuevos.

El respaldo de la memoria está a medias: **13 de 64 bloques** (832 KB de 4 MB), todos completos y con hashes verificados. Faltan 51 bloques. La cámara **sí responde**: el firmware detecta un **OV3660**, pero falla al configurar 1600×1200 (`0x20002`) porque no puede escribir dos registros por SCCB. Eso apunta a contacto/cable o alimentación, no a que la cámara esté muerta.

**No se ha escrito, borrado ni flasheado nada.** El siguiente paso seguro es estabilizar el cable USB y reanudar el respaldo desde el bloque 14 (offset `0x0D0000`), sin sobrescribir los 13 bloques ya verificados.

---

## 1. Qué se recuperó

| Elemento | Estado | Ubicación |
|---|---|---|
| Bloques de respaldo | **13/64**, 65 536 bytes cada uno | `evidence/environment/flash_backup/_chunks_original_flash_2026-11-07/` |
| Manifiesto de bloques | 13 hashes SHA-256 | `.../partial_chunks_manifest_2026-11-07.sha256` |
| Log de la primera sesión | Conservado (7 bloques, fallo en bloque 8) | `.../original_flash_2026-11-07.log` |
| Log de la reanudación | Conservado (13 bloques, dos desconexiones) | `.../session_2026-11-07_2133.log` |
| Sketch de diagnóstico compilado | **Sí** (372 672 bytes) | `evidence/compilation/esp32cam_diag_2026-11-07.bin` |
| Evidencia de compilación | Sí | `evidence/compilation/COMPILE_DIAG_2026-11-07.md` |
| Último arranque con OV3660 | Sí | `evidence/firmware/COM11_boot_after_reconnect_2026-11-07.log` |
| Documentación de cámara/LED/WiFi | Sí | `docs/` |
| Código de referencia del docente | Sí | `references/teacher_code/` |

## 2. Qué está funcionando

| Elemento | Verificación |
|---|---|
| ESP32-CAM | Presente; chip ESP32-D0WD-V3 rev 3.1, 4 MB, PSRAM OK |
| Adaptador FTDI | `VID_0403:PID_6001`, driver OK |
| COM11 | Presente y estable durante 10 s de sondeo (sin abrir el puerto) |
| Python | 3.14.0; `python -c` responde correctamente |
| Arduino CLI | 1.5.1 portátil en `tools/arduino-cli/` |
| Core ESP32 | 3.3.12 |
| Sketch de diagnóstico | Compila sin errores (11 % de la partición) |
| Procesos bloqueando COM11 | Ninguno detectado |

## 3. Qué sigue fallando

| Problema | Estado | Evidencia |
|---|---|---|
| Respaldo de 4 MB | **Incompleto**: 13/64 bloques | `partial_chunks_manifest...` |
| Inicialización de cámara | **FAIL**: OV3660 detectado, `0x20002` al configurar 1600×1200 | `COM11_boot_after_reconnect...` |
| Prueba de 3 arranques | **No ejecutada**: `spawn UNKNOWN` antes de iniciar Python | Sin archivos `COM11_boot_test_*.log` |
| Cierre de DSH | **No explicado**: no hay log de runtime ni evento de aplicación de DSH | `.dsh/logs` solo tiene arranques de octubre |

## 4. Integridad del respaldo (verificada)

| Comprobación | Resultado |
|---|---|
| Bloques presentes | **13** |
| Tamaño de cada bloque | 65 536 bytes (todos) |
| Bytes totales | **851 968** (0x0D0000) |
| Cobertura | `0x000000`–`0x0CFFFF` |
| Orden de offsets | **Correcto** (0x000000, 0x010000, …, 0x0C0000) |
| Hashes vs manifiesto | **13/13 OK**, 0 fallos |
| Cabecera ESP en bloque 0 (`0x1000`) | `0xE9` ✅ |
| Tabla de particiones (`0x8000`) | `0xAA 0x50` ✅ |
| Bloques faltantes | **51**: índices 13–63, offsets `0x0D0000`–`0x3F0000` |
| Archivo final de 4 MB | **No generado** |
| SHA-256 del archivo final | **Pendiente** |

> Un bloque con hash correcto demuestra que se leyó igual que cuando se generó el manifiesto; **no** demuestra por sí solo que el contenido sea el firmware correcto. Esa comprobación final se hará al concatenar los 64 bloques y releer puntos de control.

## 5. Qué pasó con la prueba de tres arranques

- Se intentó ejecutar un comando de PowerShell que llamaba a Python para abrir COM11, reiniciar la placa y leer el arranque tres veces.
- El resultado fue `Error: spawn UNKNOWN`: **el proceso hijo no llegó a iniciarse**.
- **No se creó ningún archivo** `COM11_boot_test_1/2/3_2026-11-07.log`.
- No hay evidencia de que la placa se haya reiniciado por esa prueba.
- El último arranque válido sigue siendo el de las **21:32** (`COM11_boot_after_reconnect...`), que detectó OV3660 y falló con `0x20002`.

## 6. Diagnóstico de cámara (sin asumir daño)

| Dato | Valor |
|---|---|
| Sensor detectado por el firmware | **OV3660** (driver `ov3660.c`) |
| Resolución solicitada | 1600×1200 (UXGA) |
| Error actual | `0x20002` (`ESP_ERR_CAMERA_FAILED_TO_SET_FRAME_SIZE`) |
| Error anterior | `0x20004` (`ESP_ERR_CAMERA_NOT_SUPPORTED`) |
| Fallos SCCB | `W [5825]=15 0 fail`, `W [3802]=00 1 fail` |
| PSRAM | OK |
| SD | `Card Mount Failed` (sin tarjeta; normal) |

**Lectura sencilla:** la cámara “se deja ver” (el chip la reconoce como OV3660), pero cuando el programa intenta configurarla para 1600×1200, dos escrituras de configuración fallan. Eso puede pasar por:
1. cinta/conector con contacto marginal,
2. alimentación insuficiente en 3.3 V/2.8 V,
3. resolución UXGA no sostenible con este módulo/firmware,
4. driver/firmware antiguo.

**No hay evidencia suficiente para decir que la cámara está dañada.** Tampoco para afirmar que la placa es AI-Thinker: el mapa de pines sigue siendo una hipótesis.

## 7. Diagnóstico de `spawn UNKNOWN`

| Comprobación | Resultado |
|---|---|
| Python funciona ahora | ✅ `python --version` y `python -c` responden |
| COM11 estable | ✅ presente en 5 sondeos durante 10 s |
| Proceso bloqueando COM11 | ✅ ninguno |
| Logs de DSH recientes | ❌ no hay runtime logs; solo arranques de octubre |
| Evento de aplicación de DSH | ❌ no aparece en el log de Windows |
| Eventos concurrentes | ⚠️ dos cierres de `OneDrive.exe` a las 21:37:11 y 21:38:06 |
| Impacto en la placa | ❌ ninguno: no hubo escritura ni reinicio por esa prueba |

**Interpretación:** el fallo fue del **arnés que lanza procesos** (DSH/Node), no de Python ni del hardware. El cierre de la aplicación ocurrió antes de que el comando llegara a ejecutarse. No se reinstala ni se modifica DSH.

**Mitigación:** ejecutar comandos más cortos, uno a la vez, guardar salida en archivo y evitar bloques largos de Python embebidos en PowerShell.

## 8. Riesgos actuales

| ID | Riesgo | Exposición | Estado |
|---|---|---|---|
| R-17 | Cámara no inicializa (OV3660, `0x20002`) | 20 | Abierto / bloqueante |
| R-18 | Respaldo incompleto; desconexiones USB | 20 | Abierto / bloqueante |
| R-01 | Rúbrica docente no disponible | 16 | Abierto |
| R-19 | GPIO de LED en conflicto con cámara/SD | 9 | Abierto |
| R-20 | La rúbrica podría exigir servo | 9 | Abierto |
| R-21 | Cierre inesperado de DSH durante comandos | 8 | Nuevo |

## 9. Siguiente paso seguro (no ejecutado)

**No flashear.** Primero:

1. **Estabilizar el USB**: cable corto de datos, puerto directo del PC (sin hub), no mover la placa durante el proceso.
2. **Reanudar el respaldo** (solo lectura) con `-Resume`; el script salta los 13 bloques verificados y empieza en el bloque 14 (`0x0D0000`).
3. **Detenerse** si COM11 desaparece y registrar el incidente.
4. Al completar 64/64: verificar tamaño 4 194 304, SHA-256, cabecera, particiones y relectura.
5. Solo entonces, y con autorización, considerar el sketch de diagnóstico para leer el PID y probar VGA/SVGA.

Comando previsto (no ejecutado):

```powershell
.\scripts\detect_ports.ps1
.\scripts\backup_flash.ps1 -Port COM11 -Output evidence\environment\flash_backup\original_flash_2026-11-07.bin -Resume -WaitPortSeconds 15 -PauseMs 300
```

## 10. Autorizaciones que necesito

1. **Reanudar el respaldo** (solo lectura; reinicia la placa al entrar al bootloader). ¿Autorizas?
2. **Repetir la prueba de 3 arranques** (solo lectura serial; reinicia la placa). ¿Autorizas?
3. **Revisión física de la cinta y medición de tensiones** (la haces tú; no la ejecuto yo).
4. **Flasheo del sketch de diagnóstico**: **no** se solicita todavía; requiere respaldo 64/64 y autorización expresa posterior.

## 11. Archivos protegidos y evidencia

| Archivo | Qué contiene |
|---|---|
| `evidence/environment/flash_backup/_chunks_original_flash_2026-11-07/` | 13 bloques de 64 KB |
| `evidence/environment/flash_backup/partial_chunks_manifest_2026-11-07.sha256` | Hashes de los 13 bloques |
| `evidence/environment/flash_backup/original_flash_2026-11-07.log` | Primera sesión (7 bloques) |
| `evidence/environment/flash_backup/session_2026-11-07_2133.log` | Reanudación (13 bloques) |
| `evidence/environment/USB_DROPOUT_2026-11-07.md` | Investigación de desconexiones |
| `evidence/firmware/COM11_boot_after_reconnect_2026-11-07.log` | Arranque con OV3660 |
| `evidence/compilation/esp32cam_diag_2026-11-07.bin` | Sketch compilado (no flasheado) |
| `evidence/compilation/COMPILE_DIAG_2026-11-07.md` | Evidencia de compilación |
| `firmware/esp32cam_diag/esp32cam_diag.ino` | Fuente del diagnóstico |

**No se ha modificado la flash. No se ha borrado nada. No se ha flasheado.**

---

## 12. Addendum 22:00 — auditoría pre-reanudación

Se realizó una auditoría **pasiva** (sin abrir COM11, sin `esptool`, sin reiniciar) cuyo detalle está en
`evidence/environment/PRE_RESUME_AUDIT_2026-11-07.md`.

| Hallazgo | Resultado |
|---|---|
| Bloques | 13/64; 65 536 bytes cada uno; offsets consecutivos; 13/13 hashes coinciden con el manifiesto |
| Archivo final 4 MB | **No existe** |
| Parciales/duplicados | Ninguno; ningún bloque constante |
| COM11 | Presente, problem code 0, driver 2.12.36.20; 12 s de sondeo pasivo estable |
| Script `backup_flash.ps1` | **No cumple todas las garantías**: reanuda por tamaño (no por hash), no verifica MAC del chip, borra el archivo final si existe y regenera el manifiesto |
| Arduino IDE | **Microsoft Store 1.8.57.0 (IDE 1.8.19)**; `preferences.txt` guarda `board=nano` y `serial.port=COM9`; core 3.3.12 y CLI 1.5.1 disponibles |
| `spawn UNKNOWN` | Sin crash dumps ni eventos; Python y COM11 funcionan; no hubo impacto en la placa |
| Decisión | **No se reanuda el respaldo ni se modifica el script** hasta autorización y corrección de D1–D7 |

> **Matiz de integridad:** la coincidencia 13/13 es contra el manifiesto generado a partir de esos mismos archivos; demuestra consistencia interna, **no** una verificación independiente contra la placa. La cabecera `0xE9` y la tabla `0xAA 0x50` sí son comprobaciones de contenido, pero no cubren los bloques 2–12.

**Conclusión:** el respaldo es recuperable y los 13 bloques están consistentes con su manifiesto, pero el script actual no garantiza que los bloques reutilizados sean correctos. No se debe declarar “respaldo verificado” todavía.
