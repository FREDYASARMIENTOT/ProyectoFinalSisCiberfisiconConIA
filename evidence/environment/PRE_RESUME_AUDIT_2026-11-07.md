# PRE-RESUME AUDIT — 2026-11-07 22:00

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM |
| Raíz | `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA` |
| Alcance | Auditoría **pasiva**: sin abrir COM11, sin `esptool`, sin reiniciar la placa |
| Estado | Respaldo 13/64 · script con defectos · **no se reanuda todavía** |
| Decisión | No flashear, no escribir, no borrar; esperar autorización |

---

## 1. Archivos encontrados

| Archivo | Bytes | Función |
|---|---|---|
| `.../flash_backup/_chunks_original_flash_2026-11-07/chunk_000…chunk_012` | 13 × 65 536 | Bloques de respaldo |
| `.../flash_backup/partial_chunks_manifest_2026-11-07.sha256` | 1 170 | Hashes de los 13 bloques |
| `.../flash_backup/original_flash_2026-11-07.log` | 1 875 | Primera sesión (7 bloques) |
| `.../flash_backup/session_2026-11-07_2133.log` | 1 117 | Reanudación (13 bloques) |
| `evidence/firmware/original_flash_backup_2026-11-07.log` | 9 269 | Log de intentos fallidos de lectura larga (histórico) |
| `evidence/firmware/chunk_5A000.bin` | 65 536 | Bloque de prueba de lectura (no forma parte del respaldo) |

**No existe** `original_flash_2026-11-07.bin` (archivo final de 4 MB). **No hay** archivos `verify_*` ni bloques duplicados.

## 2. Verificación de los 13 bloques

| Comprobación | Resultado |
|---|---|
| Bloques presentes | **13/64** |
| Tamaño de cada bloque | 65 536 bytes (todos) |
| Bytes totales | **851 968** (0x0D0000) |
| Cobertura | `0x000000`–`0x0CFFFF` |
| Offsets consecutivos | **Sí** (0x000000, 0x010000, …, 0x0C0000) |
| Hashes vs manifiesto | **13/13 OK**, 0 mismatch, 0 sin entrada |
| Hashes duplicados | **Ninguno** |
| Bloques constantes (todo 0x00/0xFF) | **Ninguno** |
| Cabecera ESP en `0x1000` | `0xE9` ✅ |
| Tabla de particiones en `0x8000` | `0xAA 0x50` ✅ |
| Archivo final de 4 MB | **No existe** |
| Bloques faltantes | **51**: índices 13–63, offsets `0x0D0000`–`0x3F0000` |
| Siguiente bloque | índice **13** (bloque humano 14), offset `0x0D0000` |

### 2.1 Advertencia de integridad

El manifiesto fue generado **después** de leer los 13 bloques, a partir de esos mismos archivos. Por tanto, que los 13 hashes coincidan con el manifiesto demuestra **consistencia interna**, no una verificación independiente contra la placa. La cabecera `0xE9` y la tabla `0xAA 0x50` sí son comprobaciones de contenido razonables, pero no cubren los bloques 2–12.

## 3. Auditoría del script `backup_flash.ps1`

### 3.1 Comportamiento requerido vs. real

| Requisito | ¿Cumple? | Detalle |
|---|---|---|
| `-Resume` omite bloques completos | ⚠️ **Parcial** | Omite por **tamaño**, no por hash (línea 95) |
| No sobrescribe los 13 bloques | ✅ con `-Resume` | Los salta; sin `-Resume` los sobrescribe |
| Revisa el tamaño de cada bloque | ✅ | Línea 118 |
| Verifica el hash de cada bloque | ❌ | Solo calcula hashes para el manifiesto (línea 138); no compara |
| Reanuda desde el primer bloque faltante | ✅ | El bucle recorre 0..63 y salta existentes |
| Detecta desconexiones de COM11 | ✅ | `Test-PortPresent` + reintentos + espera |
| Se detiene ante errores de comunicación | ✅ | 3 intentos y `throw` (línea 130) |
| No acepta lectura parcial como bloque | ✅ | Compara tamaño exacto (línea 118) |
| No construye el final si falta un bloque | ✅ | El `throw` ocurre antes de concatenar |
| Unión en orden de direcciones | ✅ | `$chunkFiles` se llena en orden 0..63 |

### 3.2 Defectos encontrados

| ID | Defecto | Consecuencia posible | Corrección propuesta | Verificación sin placa |
|---|---|---|---|---|
| D1 | `-Resume` reutiliza un bloque solo por tamaño | Un bloque corrupto de 64 KB se usa y se “bendice” en un nuevo manifiesto | Comparar SHA-256 contra un manifiesto inmutable; si no coincide, renombrar a `.corrupt` y releer | Crear 64 bloques sintéticos; corromper uno; el script debe rechazarlo |
| D2 | No verifica la identidad del chip/MAC antes de leer | Leer otra ESP32 si el puerto cambia de dispositivo | Ejecutar `esptool chip-id` y abortar si la MAC no es `20:50:0d:8d:0e:14` | Simular/inyectar un `-ExpectedMac` y probar el rechazo |
| D3 | Borra el archivo final si existe (línea 143) | Pérdida de un respaldo previo válido | Si existe, renombrarlo a `.bak` o abortar salvo `-Force` | Crear un archivo final ficticio y comprobar que no se borra |
| D4 | Sin `-Resume`, sobrescribe bloques existentes | Pérdida de los 13 bloques válidos por un comando mal escrito | Abortar si el bloque existe; exigir `-Force` y conservar copia | Dummy chunk preexistente; comprobar aborto |
| D5 | El manifiesto se regenera desde los chunks actuales | Un chunk corrupto obtiene un hash nuevo “válido” | Mantener un manifiesto esperado separado y comparar | Ejecutar `-VerifyOnly` contra el manifiesto existente |
| D6 | Solo relee 3 bloques al final | No detecta corrupción en los bloques 2–12 | Releer todos los bloques o verificar cada hash contra manifiesto | Prueba sintética con corrupción en el bloque 5 |
| D7 | No hay modo `-VerifyOnly`/`-DryRun` | No se puede validar sin abrir COM11 | Añadir modo que solo lea archivos y calcule hashes | Ejecutarlo sobre los 13 bloques actuales |

**Conclusión:** el script **no es todavía suficientemente seguro** para afirmar un respaldo “verificado”. Puede leer y no sobrescribir con `-Resume`, pero no garantiza que los bloques reutilizados sean correctos. **No se modifica en esta fase**; se propone corregirlo antes de reanudar.

## 4. Estado de COM11 y estabilidad USB

| Dato | Valor |
|---|---|
| Dispositivo | USB Serial Port (COM11), FTDI FT232R |
| Estado PnP | OK |
| Problem code | `0` (sin problema) |
| Driver | 2.12.36.20 |
| Padre | `USB\VID_0403&PID_6001\A5069RR4` → root hub |
| Última llegada | 2026-11-07 21:27:30 |
| Sondeo pasivo | Presente en 6/6 muestras durante 12 s (sin abrir el puerto) |
| Procesos Python/esptool | Ninguno |
| Suspensión selectiva USB | Deshabilitada (verificada antes) |

### 4.1 Hipótesis sobre las desapariciones

| Hipótesis | Evidencia a favor | Evidencia en contra | Estado |
|---|---|---|---|
| Desconexión/movimiento físico | La primera caída (21:25) coincide con la reconexión del usuario (21:32); la segunda duró 5 s | No confirmado por el usuario | **Probable** |
| Cable/conector flojo | Dos caídas sin evento de sistema | No se ha probado otro cable | **Probable** |
| Alimentación insuficiente | La ESP32-CAM consume corriente variable | No se midió tensión | Posible |
| Adaptador FTDI defectuoso | Caídas repetidas | Problem code 0; driver OK | Posible, menos probable |
| Puerto/controlador USB | Sin eventos | Root hub directo | Posible, menos probable |

**No se declara ninguna causa como comprobada.** Recomendación: cable corto de datos, puerto USB 2.0 trasero directo, sin hub, cable asegurado y sin movimiento durante el respaldo. Si vuelve a caer, detenerse y registrar.

## 5. Diagnóstico de cámara (solo evidencia existente)

| Categoría | Contenido |
|---|---|
| **Evidencia comprobada** | El firmware detecta OV3660 (`ov3660.c`); intenta 1600×1200; falla con `0x20002`; SCCB falla en `0x5825` y `0x3802`; PSRAM OK; antes se vio `0x20004` |
| **Hipótesis técnicas** | Contacto marginal de cinta/conector; alimentación 3.3 V/2.8 V insuficiente; UXGA no sostenible; firmware/driver antiguo |
| **Pruebas pendientes** | 3 capturas de arranque (requieren autorización); inspección visual de cinta; medición de tensiones; lectura de PID con firmware de diagnóstico (requiere flasheo) |

No hay evidencia para afirmar que la cámara esté dañada ni que la placa sea AI-Thinker.

## 6. Herramientas y Arduino

| Elemento | Estado |
|---|---|
| Arduino CLI | 1.5.1 portátil en `tools/arduino-cli/` |
| Core ESP32 | 3.3.12 |
| Arduino IDE | **Microsoft Store 1.8.57.0 (IDE 1.8.19)**; `preferences.txt` guarda `board=nano` y `serial.port=COM9`; core 3.3.12 |
| Sketch de diagnóstico | Compilado: `build/esp32cam_diag/esp32cam_diag.ino.bin` (372 672 bytes) |
| Copia archivada | `evidence/compilation/esp32cam_diag_2026-11-07.bin` |
| ¿Flasheado? | **No**: no hay rastros de `write-flash`/`erase_flash`; el arranque sigue mostrando el firmware original |
| `monitoreo_temperatura_sleep_nano` | Localizado en el sketchbook (`...\Documentos\Arduino`); es un proyecto **Arduino Nano**, no se tocó |

> **Corrección 22:10.** La búsqueda inicial no encontró `arduino.exe` porque la IDE está instalada como paquete de Microsoft Store dentro de `WindowsApps`. La IDE **sí está instalada** (1.8.57.0, IDE 1.8.19), con datos en `Documents\ArduinoData`; su `preferences.txt` guarda `board=nano` y `serial.port=COM9`. Ver `ARDUINO_IDE_AUDIT_2026-11-07.md`.

## 7. `spawn UNKNOWN`

| Comprobación | Resultado |
|---|---|
| Python | Funciona (`python --version`, `python -c`) |
| CrashDumps recientes | Ninguno |
| Logs DSH recientes | Ninguno en las últimas 6 h |
| Eventos de aplicación DSH | Ninguno |
| Eventos concurrentes | Dos cierres de `OneDrive.exe` (21:37, 21:38) |
| Impacto en la placa | Ninguno: no hubo escritura ni reinicio por esa prueba |

**Interpretación:** fallo del arnés que lanza procesos (DSH/Node), no de Python ni de la placa. No reinstalar DSH.

## 8. Qué falta y qué se propone

1. Corregir el script (D1–D7) o ejecutar una verificación manual adicional de los 13 hashes antes de reanudar. **No modificar sin autorización.**
2. Estabilizar el USB (cable/puerto, sin hub, sin movimiento).
3. Reanudar el respaldo desde el bloque 14 (`0x0D0000`) con `-Resume`.
4. Al completar 64/64: verificar 4 194 304 bytes, SHA-256, cabecera, particiones y relectura.
5. Solo después: autorizar el sketch de diagnóstico para PID/VGA.

## 9. Autorización necesaria

- **No** se reanuda el respaldo en esta fase.
- Se requiere autorización expresa para:
  1. corregir el script (sin tocar la placa),
  2. reanudar la lectura (reinicia la placa al entrar al bootloader),
  3. repetir capturas de arranque (reinician la placa).

**No se modificó el script. No se abrió COM11. No se reinició la placa. No se escribió en la flash.**
