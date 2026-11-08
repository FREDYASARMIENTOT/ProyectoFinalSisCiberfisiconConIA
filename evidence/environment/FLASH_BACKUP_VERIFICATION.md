# FLASH BACKUP VERIFICATION — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ✅ **COMPLETO** (64/64; salvedad documentada en NVS) |
| Archivo final | `original_flash_2026-11-07.bin` |
| Tamaño | **4 194 304 bytes** |
| SHA-256 final | `254D91B54D4777A8147B4E1D94DD83B6A319C954AC34587B7998CC711EB61ADA` |
| Cabecera ESP | `0xE9` en `0x1000` |
| Tabla de particiones | `0xAA 0x50` en `0x8000` |
| Bloques | **64/64** |
| Manifiesto | **64/64 hashes OK** |
| Escritura en flash | **Ninguna** (solo lectura) |
| App0 original extraída | `original_app0_2026-11-07.bin` (3 145 728 bytes) |
| SHA-256 app0 | `BFBD54281B7F6ADD07CE15AA4A106A27B90BC8BA95583A1B90271E1C4E5C1055` |

---

## 1. Historial de la recuperación

| Momento | Estado |
|---|---|
| 2026-11-07 21:xx | 13/64; dos desconexiones USB |
| 2026-11-07 22:43 | E1 detenido en bloque 30 por doble lectura |
| 2026-11-08 07:31 | Reanudado desde bloque 30; llegó a 62/64 |
| 2026-11-08 07:41 | Fallo en bloque 63; 62 verificados |
| 2026-11-08 07:42 | Fallo en bloque 64; 63 verificados |
| 2026-11-08 07:43 | **64/64**, archivo final y SHA-256 |

Los bloques no verificados se preservaron como `.unverified_2026-11-08` (bloques 30, 63 y 64). No se borró ninguno.

## 2. Verificación final

| Criterio | Resultado |
|---|---|
| 64 bloques de 65 536 bytes | ✅ 64/64 |
| Hashes vs manifiesto | ✅ 64/64 |
| Archivo final de 4 194 304 bytes | ✅ |
| SHA-256 final | ✅ `254D91B5…61ADA` |
| Cabecera `0xE9` | ✅ |
| Particiones `0xAA 0x50` | ✅ |
| Relectura de app/datos | ✅ 0 diferencias en `0x10000`, `0x30000`, `0x60000`, `0x3F0000` |
| Relectura de bootloader/particiones | ✅ 0 diferencias en `0x0000–0x8FFF` |
| Relectura de NVS | ⚠️ 2 482 bytes distintos en `0xB000–0xC13D` |
| Sin escritura en flash | ✅ |

## 3. Salvedad NVS

La relectura de `0x00000000` difiere del respaldo en **2 482 bytes**, todos dentro de la partición **NVS** (`0xB000–0xC13D`). El bootloader, la tabla de particiones y la app coinciden exactamente.

**Causa:** el ESP32 arranca y escribe NVS/otadata entre la lectura y la relectura. No es corrupción del respaldo; es un snapshot de una flash viva. Para restaurar, se restaura el snapshot completo (incluida la NVS de ese momento).

## 4. Criterios E1

| Criterio | Estado |
|---|---|
| 64/64 bloques | ✅ PASS |
| Cada bloque 65 536 bytes | ✅ PASS |
| Hashes vs manifiesto | ✅ PASS |
| Archivo final 4 194 304 bytes | ✅ PASS |
| SHA-256 final | ✅ PASS |
| Cabecera y particiones | ✅ PASS |
| Relectura de control | ✅ PASS (app/boot/part); ⚠️ NVS volátil documentada |
| Manifiesto y logs preservados | ✅ PASS |
| Sin escritura | ✅ PASS |

## 5. Archivos

| Archivo | Contenido |
|---|---|
| `original_flash_2026-11-07.bin` | Respaldo completo 4 MB |
| `original_app0_2026-11-07.bin` | App original (3 MB desde `0x10000`) |
| `_chunks_original_flash_2026-11-07/` | 64 bloques + 3 no verificados preservados |
| `partial_chunks_manifest_2026-11-07.sha256` | 64 hashes |
| `backup_real_2026-11-08_complete.log` | Log de la sesión final |
| `backup_real_2026-11-07_partial.log` | Log del primer intento |
| `backup_real_2026-11-08_partial2.log` | Log del segundo intento |
| `backup_real_2026-11-08_partial3.log` | Log del tercer intento |
| `verify_00000000_2026-11-08.bin` | Relectura de 0x0 usada para comparar NVS |

## 6. Restauración (NO ejecutada)

```powershell
# Restauración completa (4 MB)
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x0 evidence\environment\flash_backup\original_flash_2026-11-07.bin

# Restauración rápida solo de la app original (3 MB)
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x10000 evidence\environment\flash_backup\original_app0_2026-11-07.bin
```

Ambas escriben en flash; requieren autorización expresa. No se ejecutaron.

## 7. Conclusión

**El respaldo está completo y verificado.** P1-02, P1-03 y P1-07 pasan a **PASS**, con la salvedad de NVS documentada. El firmware original está preservado y hay una vía de restauración rápida de la app.
