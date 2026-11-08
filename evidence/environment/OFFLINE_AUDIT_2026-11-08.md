# OFFLINE AUDIT — 2026-11-08

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital — Sistemas Ciberfísicos con IA |
| Fase | Fase 1 — preparación offline |
| Fecha | 2026-11-08 |
| Alcance | Auditoría y preparación **sin intervenir la placa** |
| Estado | Respaldo 13/64 · cámara OV3660 detectada con fallo `0x20002` · Fase 1 **NO validada** |

---

## 1. Qué se revisó

| Elemento | Ubicación |
|---|---|
| Script original | `scripts/backup_flash.ps1` |
| Script seguro v2 | `scripts/backup_flash_safe_v2.ps1` |
| Manifiesto de bloques | `evidence/environment/flash_backup/partial_chunks_manifest_2026-11-07.sha256` |
| 13 bloques | `evidence/environment/flash_backup/_chunks_original_flash_2026-11-07/` |
| Logs de respaldo | `evidence/environment/flash_backup/*.log` |
| Informe de recuperación | `evidence/environment/RECOVERY_REPORT_2026-11-07.md` |
| Auditoría previa | `evidence/environment/PRE_RESUME_AUDIT_2026-11-07.md` |
| Sketch diagnóstico | `firmware/esp32cam_diag/` |
| Sketch seguro | `firmware/esp32cam_diag_safe/` |
| Documentación de cámara | `docs/CAMERA_ERROR_0x20004.md` |
| Logs de arranque | `evidence/firmware/COM11_boot_*.log` |
| Core ESP32 | 3.3.12 |
| IDE | Arduino 1.8.19 (Store 1.8.57.0) |

## 2. Estado comprobado

| Aspecto | Resultado |
|---|---|
| Bloques | **13/64**, 65 536 bytes cada uno |
| Offsets | 0x000000–0x0CFFFF, consecutivos |
| Hashes | 13/13 coinciden con el manifiesto |
| Archivo final 4 MB | **No existe** |
| Faltantes | **51**: índices 13–63, offsets 0x0D0000–0x3F0000 |
| COM11 | Presente; **no se abrió** |
| Sensor | El firmware original detectó **OV3660** |
| Error de cámara | `0x20002` al configurar 1600×1200; antes `0x20004` |
| SCCB | Dos escrituras fallidas (`0x5825`, `0x3802`) |
| PSRAM | OK en el arranque original |
| Sketch `esp32cam_diag` | Compilado, no flasheado |
| Sketch `esp32cam_diag_safe` | **Compilado**, no flasheado |
| IDE | ESP32 Dev Module · 4 MB · DIO · 40 MHz · PSRAM · Huge APP · 115200 · COM11 |

## 3. Qué se hizo

1. **Auditoría del respaldo** y de los 13 bloques (sin tocar el puerto).
2. **Script v2** con `-DryRun`, `-Resume`, SHA-256, protección de sobrescritura, MAC, doble lectura y ensamblado condicionado.
3. **SelfTest** con 64 bloques ficticios: **7/7 PASS**.
4. **DryRun** real: 13/64, 51 faltantes, sin ensamblar (exit 2).
5. **Sketch seguro** `esp32cam_diag_safe.ino` creado y **compilado** (373 121 bytes, 11 %).
6. Documentación actualizada.

## 4. Qué NO se hizo

- No se abrió COM11.
- No se ejecutó esptool contra la placa.
- No se reinició la placa.
- No se flasheó ni se subió nada.
- No se borró ni modificó la flash.
- No se sobrescribieron bloques.
- No se eliminaron evidencias.
- No se tocó el sketch de Arduino Nano.

## 5. Hallazgos

### 5.1 Respaldo

- Los 13 bloques son consistentes con su manifiesto.
- **La consistencia no es una verificación independiente**: el manifiesto se generó a partir de esos mismos archivos.
- El script original tiene defectos D1–D7; el v2 los corrige y está probado offline.
- **No se puede declarar “respaldo verificado”** hasta completar 64/64 y calcular el SHA-256 final.

### 5.2 Cámara

- El sensor **OV3660** fue detectado por el firmware original.
- El fallo `0x20002` ocurre al aplicar 1600×1200, con escrituras SCCB fallidas.
- No hay evidencia para afirmar que el sensor esté dañado.
- Las causas probables son cinta/contacto, alimentación, resolución o driver; ver `evidence/firmware/CAMERA_DIAGNOSTIC_PLAN_2026-11-08.md`.

### 5.3 IDE

- Arduino IDE 1.8.19 (Store 1.8.57.0), perfil ESP32 Dev Module.
- Configuración registrada correcta: 4 MB, DIO, 40 MHz, PSRAM, Huge APP, 115200, COM11.
- El sketch `esp32cam_diag` compiló en la IDE; el `esp32cam_diag_safe` compiló con Arduino CLI.

## 6. Trazabilidad

| Requisito | Evidencia | Estado |
|---|---|---|
| Respaldo completo | 64 bloques verificados | **Pendiente** (13/64) |
| Integridad SHA-256 del archivo final | Hash final | **Pendiente** |
| Identificación de cámara | OV3660 (driver) | **Parcial** (falta PID directo) |
| Captura VGA | Frame válido | **Pendiente** |
| Captura SVGA | Frame válido | **Pendiente** |
| Captura UXGA | Frame válido | **Pendiente** |

## 7. Riesgos y siguiente paso

| Riesgo | Estado |
|---|---|
| Respaldo incompleto (R-18) | Abierto / bloqueante |
| Cámara no inicializa (R-17) | Abierto / bloqueante |
| Script original defectuoso (R-22/R-23) | Mitigado por v2, no ejecutado |
| USB inestable | Abierto |

**Siguiente paso seguro:** autorizar la reanudación con `backup_flash_safe_v2.ps1 -Resume -DoubleRead`, con cable/puerto estable; detenerse si COM11 desaparece. Después, autorizar el sketch seguro para PID/VGA/SVGA/UXGA.

## 8. Criterio de cierre

La Fase 1 **no se declara completada**. Faltan:
- 64/64 bloques,
- archivo final de 4 194 304 bytes,
- SHA-256 final,
- al menos un frame válido de cámara,
- evidencia reproducible de las pruebas.
