# BACKUP READINESS — 2026-11-08

| Campo | Valor |
|---|---|
| Script | `scripts/backup_flash_safe_v2.ps1` |
| Estado | Auditado y probado **offline**; **no ejecutado contra la placa** |
| Respaldo actual | 13/64 bloques |
| Siguiente bloque | índice 13 (bloque humano 14), offset `0x0D0000` |
| Autorización | **Pendiente** (Nivel 2) |

---

## 1. Checklist de auditoría

| Requisito | Estado | Detalle |
|---|---|---|
| `-DryRun` | ✅ PASS | Valida archivos/manifiesto sin abrir COM11 |
| `-SelfTest` | ✅ PASS | 64 bloques ficticios + casos negativos |
| `-Resume` | ✅ PASS (código) | Reutiliza solo bloques con tamaño y SHA-256 correctos |
| `-VerifyOnly` | ⚠️ NO IMPLEMENTADO | `-DryRun` cumple la función de verificación sin puerto |
| Tamaño de bloque 65 536 | ✅ PASS | El script exige `0x10000`; aborta si no |
| 64 bloques | ✅ PASS | Exige `TotalSize=0x400000`; 64 × 64 KB |
| Tamaño final 4 194 304 | ✅ PASS | Verifica tamaño exacto antes de dar éxito |
| SHA-256 por bloque | ✅ PASS | Compara contra manifiesto; `NO_HASH`/`HASH_MISMATCH` abortan |
| Protección de archivos existentes | ✅ PASS | Sin `-Force` no sobrescribe el final; sin `-Resume` no toca bloques |
| Protección de los 13 bloques | ✅ PASS | Solo se reutilizan si hash y tamaño coinciden |
| Identidad de placa | ✅ PASS (código) | `esptool chip-id` + MAC `20:50:0D:8D:0E:14` |
| Desconexión | ✅ PASS (código) | Espera, reintentos, parada y log |
| Logs y códigos de salida | ✅ PASS | `logs/backup_safe_v2_*.log`; 0/1/2 |
| Ensamblado condicionado | ✅ PASS | Solo con cobertura 64/64 |
| Cabecera/particiones | ✅ PASS | `0xE9` y `0xAA 0x50` |
| Relectura de control | ✅ PASS | 5 bloques: 0x0, 0x10000, 0x30000, 0x60000, último |

## 2. Pruebas ejecutadas (sin COM11)

### SelfTest — 7/7 PASS

- Cobertura 64/64.
- Ensamblado 4 194 304 bytes y SHA-256.
- Rechazo de bloque faltante.
- Rechazo de hash corrupto.
- Rechazo de bloque truncado.
- Rechazo de bloque sin hash.
- Protección de archivo final existente.

Log: `evidence/environment/backup_selftest_2026-11-08_run2.log`.

### DryRun real — 13/64

```
Cobertura: 13/64 OK | faltantes=51 | tamano_malo=0 | sin_hash=0 | hash_malo=0
DryRun: NO LISTO; faltan bloques o hay invalidos. No se ensambla.
```

- Exit code: **2**.
- No se abrió COM11.
- No se creó archivo final.

Log: `evidence/environment/backup_dryrun_2026-11-08_run2.log`.

## 3. Cobertura actual

| Rango | Estado |
|---|---|
| `0x000000`–`0x0CFFFF` | 13 bloques verdes |
| `0x0D0000`–`0x3FFFFF` | 51 bloques faltantes |
| Archivo final | No existe |
| SHA-256 final | No calculado |

## 4. Procedimiento E1 — respaldo original (NO ejecutado)

### 4.1 Precondiciones

1. Cable USB corto de datos, puerto directo, sin hub.
2. No mover la placa durante el proceso.
3. Autorización expresa del usuario.
4. Confirmar que COM11 sigue siendo el FTDI de la placa.

### 4.2 Comando previsto

```powershell
.\scripts\backup_flash_safe_v2.ps1 `
  -Port COM11 `
  -Resume `
  -DoubleRead `
  -WaitPortSeconds 15 `
  -PauseMs 300
```

### 4.3 Qué hará exactamente

1. Verificará la MAC del chip (`20:50:0D:8D:0E:14`) con `esptool chip-id`.
2. Revisará los 13 bloques existentes contra el manifiesto.
3. Leerá solo los 51 faltantes, de 64 KB cada uno, con doble lectura.
4. Guardará cada bloque y actualizará el manifiesto.
5. Si COM11 desaparece, esperará 15 s y reintentará; si no vuelve, se detendrá.
6. Al tener 64/64, ensamblará el archivo final.
7. Verificará tamaño 4 194 304, SHA-256, cabecera, particiones y 5 relecturas.

### 4.4 Por qué reinicia la placa

`esptool` necesita entrar al bootloader para leer la flash. Eso reinicia el chip; **no escribe** en la flash.

### 4.5 Riesgos

| Riesgo | Mitigación |
|---|---|
| Desconexión USB | `-Resume` conserva bloques; detenerse y reintentar |
| Bloque corrupto | Hash mismatch aborta; no se sobrescribe |
| Otro dispositivo en COM11 | MAC inesperada aborta |
| Tiempo largo | 51 bloques × 2 lecturas ≈ 15–20 min (estimado) |
| Archivo final existente | Sin `-Force` aborta |

### 4.6 Archivos que producirá

- 51 bloques nuevos en `_chunks_original_flash_2026-11-07/`.
- Manifiesto actualizado.
- `original_flash_2026-11-07.bin` (4 MB).
- Log en `logs/backup_safe_v2_real_<timestamp>.log`.

### 4.7 Recuperación ante fallo

- Si se detiene: no hay escritura en la placa; los bloques previos quedan.
- Se reanuda con el mismo comando `-Resume`.
- El firmware original no se toca.

## 5. Autorización solicitada

**Una sola autorización:** ejecutar el procedimiento E1 (lectura de flash, con reinicio de la placa al entrar al bootloader). No incluye flashear, borrar ni escribir.

## 6. Conclusión

El script está listo y probado offline. **El respaldo no está completo.** No se declara integridad final hasta obtener 64/64, el archivo de 4 MB y su SHA-256.
