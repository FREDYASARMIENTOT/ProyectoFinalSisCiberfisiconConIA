# PHASE 1 FINAL REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ⛔ **FASE 1 NO CERRADA — prioridad cámara; respaldo DEFERIDO** |
| E1 respaldo | 30/64 archivos; 29 verificados; bloque 30 sin hash |
| E2 cámara | No ejecutado; pinout no confirmado |
| Fotografía del usuario | No capturada |
| Escritura en flash | Ninguna |
| Commit de referencia | `2e042fd` |

> **ADR D-035:** la validación funcional de la cámara es la prioridad de la Fase 1. El respaldo parcial de flash queda **preservado y diferido**; no es condición para el diagnóstico de cámara. No se borra ni se sobrescribe ningún bloque.

---

## 1. Resumen ejecutivo

Se autorizó y ejecutó la lectura de flash (E1). La operación avanzó hasta el **bloque 30** (`0x001D0000`) y se detuvo porque falló la **segunda lectura** del bloque. Quedaron:

- **30 archivos** de 65 536 bytes;
- **29 bloques verificados** contra el manifiesto;
- **1 bloque sin hash** (bloque 30);
- **34 bloques faltantes** (31–64);
- **ningún archivo final** de 4 MB.

No se escribió en la flash. No se flasheó. No se capturó ninguna imagen.

**El respaldo queda DEFERIDO.** No se continúa E1 en esta misión; los 30 archivos se conservan y el bloque 30 queda marcado como no verificado. La prioridad pasa a ser la cámara.

## 2. Criterios P1

| ID | Criterio | Estado | Evidencia |
|---|---|---|---|
| P1-01 | Inventario de hardware | ⚠️ PARTIAL | Modelo/pinout sin confirmar |
| P1-02 | Respaldo 64/64 | ⛔ BLOCKED (diferido) | 30/64; 29 verificados |
| P1-03 | Integridad 4 MB + SHA-256 | ⛔ BLOCKED (diferido) | Sin archivo final |
| P1-04 | Recuperabilidad | ⚠️ PARTIAL | Procedimientos E1/E2 documentados; sin probar restauración |
| P1-05 | Diagnóstico de cámara | ✅ PASS | OV3660/`0x20002` identificados |
| P1-06 | Frame VGA | ⏳ NOT TESTED | Sin captura |
| P1-07 | Estabilidad | ⛔ BLOCKED | E1 se detuvo en bloque 30 |
| P1-08 | Trazabilidad | ⚠️ PARTIAL | Informes y matriz |
| P1-09 | Seguridad | ✅ PASS | Sin escrituras; parada ante error |

### 2.1 Criterios de cámara (prioridad actual)

| ID | Criterio | Estado |
|---|---|---|
| P1-C01 | Identificación de hardware/pinout | ⛔ BLOCKED (faltan fotos) |
| P1-C02 | OV3660 inicializa sin errores | ⏳ NOT TESTED |
| P1-C03 | Frame VGA 640×480 | ⏳ NOT TESTED |
| P1-C04 | JPEG decodificable y no vacío | ⏳ NOT TESTED |
| P1-C05 | Imagen guardada y mostrada | ⏳ NOT TESTED |
| P1-C06 | Sin borrado ni escritura no autorizada | ✅ PASS |
| P1-C07 | Logs/configuración/resultados documentados | ⚠️ PARTIAL |

## 3. Qué cambió en la placa

**Nada.** E1 solo leyó la flash. No se ejecutó `write-flash`, `erase_flash`, `Upload`, `Burn Bootloader` ni restauración. El firmware original permanece intacto.

## 4. Estado del respaldo

| Elemento | Valor |
|---|---|
| Archivos de bloque | 30 |
| Bloques verificados | 29 (1 900 544 bytes) |
| Bloque 30 | Sin hash (`chunk_029_001D0000.bin`, 65 536 bytes) |
| Faltantes | 34 (31–64) |
| Archivo final | No existe |
| SHA-256 final | No calculado |

## 5. Estado de la cámara

- Sensor detectado por el firmware original: **OV3660**.
- Error: `0x20002` al configurar 1600×1200.
- SCCB: dos escrituras fallidas (`0x5825`, `0x3802`).
- Frame VGA: **no obtenido**.
- Fotografía del usuario: **no capturada**.
- Motivo: **pinout no confirmado** (sin fotos). El respaldo parcial está **diferido** y no bloquea la cámara.

## 6. Cómo restaurar el firmware original

La restauración solo será posible cuando exista el respaldo completo de 4 MB. El procedimiento previsto es:

```powershell
# NO ejecutar sin autorización y sin respaldo 64/64
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x0 evidence\environment\flash_backup\original_flash_2026-11-07.bin
```

Hoy **no** se puede ejecutar porque el archivo final no existe.

## 7. Qué se necesita para continuar

**Prioridad actual: cámara.**

1. **Fotos de la placa** (frontal, trasera, cámara y conector FFC) para confirmar modelo y pinout.
2. Confirmar el pinout y el mapa de pines del firmware mínimo VGA.
3. Compilar el firmware mínimo y revisar su SHA-256.
4. **Autorizar la escritura** del firmware (separada de la lectura).
5. Abrir el Monitor Serie y capturar un frame VGA real.
6. Guardar y mostrar la imagen; después, la foto del usuario.
7. El respaldo E1 queda **diferido**; se retomará cuando la cámara esté validada.

## 8. Evidencias

- `evidence/environment/FLASH_BACKUP_VERIFICATION.md`
- `evidence/environment/backup_real_2026-11-07_partial.log`
- `evidence/camera/CAMERA_CAPTURE_REPORT.md`
- `evidence/environment/PHASE1_AUDIT_2026-11-08.md`
- `evidence/environment/BACKUP_READINESS_2026-11-08.md`
- `evidence/firmware/CAMERA_DIAG_READINESS_2026-11-08.md`

## 9. Conclusión

**La Fase 1 no está cerrada.** El respaldo está incompleto y la cámara no ha entregado un frame. No se declara éxito sin evidencia.
