# BACKUP SCRIPT AUDIT — 2026-11-08

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital — Sistemas Ciberfísicos con IA |
| Alcance | Auditoría offline de `backup_flash.ps1`, manifiestos, bloques y logs |
| Hardware | **No se abrió COM11 ni se ejecutó esptool** |
| Estado | 13/64 bloques; script v2 probado offline; respaldo **no** ejecutado |
| Autorización | Pendiente para lectura real |

---

## 1. Defectos del script original (`backup_flash.ps1`)

| ID | Defecto | Consecuencia |
|---|---|---|
| D1 | `-Resume` reutiliza bloques solo por tamaño, no por SHA-256 | Un bloque corrupto de 64 KB puede pasar como válido |
| D2 | No verifica la MAC del chip antes de leer | Podría leer otro ESP32 si cambia el puerto |
| D3 | Borra el archivo final existente sin verificar procedencia | Pérdida de un respaldo previo |
| D4 | Sin `-Resume`, sobrescribe bloques existentes | Pérdida de los 13 bloques válidos |
| D5 | Regenera el manifiesto desde los chunks actuales | Un chunk corrupto obtiene un hash nuevo “válido” |
| D6 | Solo relee 3 bloques al final | No detecta corrupción en los bloques 2–12 |
| D7 | No tiene `-DryRun`/`-VerifyOnly` | No se puede auditar sin abrir el puerto |

## 2. Correcciones en `backup_flash_safe_v2.ps1`

| Requisito | Implementación |
|---|---|
| Modo `-DryRun` | Valida archivos/manifiesto y muestra el plan; no abre COM11 |
| Modo `-Resume` | Reutiliza solo bloques con tamaño y SHA-256 correctos |
| Modo `-SelfTest` | Crea 64 bloques ficticios y prueba casos positivos/negativos |
| SHA-256 por bloque | Compara contra manifiesto; `NO_HASH` y `HASH_MISMATCH` abortan |
| 64 bloques exactos | Exige `TotalSize=0x400000` y `ChunkSize=0x10000` |
| Protección de sobrescritura | Aborta si hay bloques sin `-Resume`; aborta si el final existe sin `-Force` |
| Identidad | `esptool chip-id` + MAC esperada `20:50:0D:8D:0E:14` |
| Desconexiones | `Test-PortPresent`, espera configurable, reintentos y log |
| Interrupciones | `try/catch`, log, no ensambla si falta un bloque |
| Ensamblado | Solo si cobertura 64/64; tamaño final exacto; SHA-256 final |
| Validación de contenido | Cabecera `0xE9`, particiones `0xAA 0x50`, relectura de 5 bloques |
| Doble lectura | `-DoubleRead`: lee dos veces cada bloque nuevo y compara hashes |
| Logs | `logs/backup_safe_v2_<modo>_<timestamp>.log` |

## 3. Pruebas offline ejecutadas

### 3.1 SelfTest (archivos ficticios en `%TEMP%`)

| Prueba | Resultado |
|---|---|
| Cobertura 64/64 | **PASS** |
| Ensamblado 4 194 304 bytes + SHA-256 | **PASS** (`7524EFB7…B6A081`) |
| Rechaza bloque faltante | **PASS** |
| Rechaza hash corrupto | **PASS** |
| Rechaza bloque truncado | **PASS** |
| Rechaza bloque sin hash | **PASS** |
| Protege archivo final existente sin `-Force` | **PASS** |
| **Total** | **7/7 PASS** |

Log: `logs/backup_safe_v2_selftest_20261107_222415.log`.

### 3.2 DryRun contra los 13 bloques reales

```
Cobertura: 13/64 OK | faltantes=51 | tamano_malo=0 | sin_hash=0 | hash_malo=0
DryRun: NO LISTO; faltan bloques o hay invalidos. No se ensambla.
```

- Exit code: **2** (no listo).
- No se abrió COM11.
- No se escribió en la flash.
- No se creó archivo final.

Log: `logs/backup_safe_v2_dryrun_20261107_222421.log`.

## 4. Limitaciones que permanecen

1. **La lectura real sigue reiniciando la placa** al entrar al bootloader; requiere autorización.
2. **`-DoubleRead` duplica el tiempo**; sin él, los bloques nuevos tienen una lectura + relecturas de control.
3. **No se revalida la MAC en cada bloque**; se asume que el adaptador/dispositivo no cambia durante la sesión.
4. **No hay timeout externo** alrededor de esptool; se confía en su manejo interno.
5. **No se comprueba espacio libre** antes de escribir; el volumen tiene espacio suficiente.
6. **El manifiesto de bloques nuevos se escribe después de cada lectura**; si el proceso muere entre el chunk y el manifiesto, el bloque queda `NO_HASH` y el script se detiene (comportamiento seguro).

## 5. Comando previsto (NO ejecutado)

```powershell
.\scripts\backup_flash_safe_v2.ps1 `
  -Port COM11 `
  -Resume `
  -DoubleRead `
  -WaitPortSeconds 15 `
  -PauseMs 300
```

Este comando **no se ejecutó** en esta sesión. Requiere autorización expresa.

## 6. Conclusión

El script v2 corrige D1–D7 y fue validado con archivos ficticios. **No se ha ejecutado contra la placa.** El respaldo sigue en 13/64 y **no se declara verificado** hasta completar los 64 bloques, el tamaño exacto y el SHA-256 final.
