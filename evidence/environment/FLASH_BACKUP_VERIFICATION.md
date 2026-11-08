# FLASH BACKUP VERIFICATION — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ⏸️ **DEFERIDO — respaldo parcial preservado; prioridad cámara** |
| MAC confirmada | `20:50:0D:8D:0E:14` |
| Bloques en disco | **30** (1 966 080 bytes) |
| Bloques verificados | **29** (1 900 544 bytes) |
| Bloque 30 (`0x001D0000`) | **Sin hash** (primera lectura hecha; segunda falló) |
| Bloques faltantes | **34** (índices 30–63; `0x1E0000`–`0x3FFFFF`) |
| Archivo final 4 MB | **No existe** |
| SHA-256 final | **No calculado** |
| Escritura en flash | **Ninguna** |

> **Decisión 2026-11-08 (D-035):** el respaldo parcial se conserva y se **difiere**. La prioridad de la Fase 1 pasa a ser la validación funcional de la cámara. No se borra ni se sobrescribe ningún bloque; el bloque 30 queda preservado como no verificado. No se continúa E1 en esta misión.

---

## 1. Qué ocurrió

- 22:38:46: inicio de E1 con `-Resume -DoubleRead`.
- 22:38:49: MAC correcta; 13 bloques originales reutilizados.
- 22:39–22:43: lectura de bloques 14 a 29 con doble lectura correcta.
- 22:43:39: bloque 30 (`0x001D0000`) primera lectura.
- 22:43:57: **falló la segunda lectura**; el script se detuvo.
- No se reintentó automáticamente.

Log: `evidence/environment/backup_real_2026-11-07_partial.log`.

## 2. Estado de los bloques

| Rango | Bloques | Estado |
|---|---|---|
| `0x000000`–`0x0CFFFF` | 1–13 | ✅ Verificados (originales) |
| `0x0D0000`–`0x1CFFFF` | 14–29 | ✅ Verificados con doble lectura |
| `0x1D0000` | 30 | ⚠️ Archivo de 65 536 bytes, **sin hash** |
| `0x1E0000`–`0x3FFFFF` | 31–64 | ⛔ Faltantes |

- Manifiesto: **29 entradas**, todas coinciden con sus bloques.
- `chunk_029_001D0000.bin` existe, mide 65 536 bytes, pero no está en el manifiesto.
- Hash del bloque 30: `9F9F3F1FC80D80EFC60086CFA2377CC2A5BD2F677D7E1C8DF68D303DF2C6B1F4` (no verificado contra una segunda lectura).

## 3. Criterios E1

| Criterio | Estado |
|---|---|
| 64/64 bloques | ⛔ **NO** (30/64 en disco; 29 verificados) |
| Cada bloque 65 536 bytes | ✅ para los 30 existentes |
| Hashes vs manifiesto | ✅ 29/29 |
| Archivo final 4 194 304 bytes | ⛔ No existe |
| SHA-256 final | ⛔ No calculado |
| Cabecera/particiones | ⛔ No evaluadas (sin archivo final) |
| Relectura de control | ⛔ No ejecutada (el script se detuvo antes) |
| Manifiesto/logs preservados | ✅ |
| Sin escritura en flash | ✅ |

## 4. Recuperación propuesta (NO ejecutada; diferida)

El bloque 30 no puede reutilizarse sin verificación. La opción segura, cuando se retome E1, es **cuarentenar** el archivo no verificado (sin borrarlo) y dejar que el script lo lea de nuevo con doble lectura:

```powershell
# Requiere autorización; no ejecutar aún
Move-Item `
  evidence\environment\flash_backup\_chunks_original_flash_2026-11-07\chunk_029_001D0000.bin `
  evidence\environment\flash_backup\_chunks_original_flash_2026-11-07\chunk_029_001D0000.bin.unverified_2026-11-08
```

Después:

```powershell
.\scripts\backup_flash_safe_v2.ps1 `
  -Port COM11 `
  -Resume `
  -DoubleRead `
  -WaitPortSeconds 15 `
  -PauseMs 300
```

- El script verá el bloque 30 como faltante y lo leerá de nuevo.
- Los 29 bloques verificados no se tocan.
- Si vuelve a fallar, se detiene y se conserva todo.

## 5. Conclusión

**No se puede declarar respaldo verificado.** Faltan 35 bloques por verificar (30 sin hash + 34 faltantes), el archivo de 4 MB y el SHA-256 final. No se ha escrito en la flash.
