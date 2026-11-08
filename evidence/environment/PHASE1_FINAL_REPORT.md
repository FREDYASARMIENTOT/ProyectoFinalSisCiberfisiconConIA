# PHASE 1 FINAL REPORT — 2026-11-08

| Campo | Valor |
|---|---|
| Estado | ✅ **FASE 1 COMPLETA (VGA)** — con limitaciones documentadas |
| Respaldo | ✅ **64/64**, 4 194 304 bytes, SHA-256 `254D91B5…61ADA` |
| Cámara | ✅ **OV3660 inicializa y entrega frames VGA 640×480** |
| Fotografía del usuario | ✅ Capturada |
| Escritura en flash | Solo `app0` en `0x10000`; sin erase, bootloader ni particiones |
| App original | Preservada en `original_app0_2026-11-07.bin` |
| Commit de referencia | `2e042fd` (antes de la prueba VGA) |

---

## 1. Resumen ejecutivo

La Fase 1 se cierra con evidencia real:

- El respaldo de flash se completó: **64/64 bloques**, archivo de **4 194 304 bytes**, SHA-256 y cabecera/particiones válidas.
- El OV3660 **inicializó en VGA** con `ESP_OK` y PID `0x3660`.
- Se obtuvieron **dos imágenes JPEG reales de 640×480**.
- El fallo original `0x20002` era de **UXGA 1600×1200**, no de un sensor muerto. UXGA no se volvió a probar.
- El pinout AI-Thinker quedó **validado empíricamente** para la cámara; el modelo comercial sigue sin confirmarse por fotos.

## 2. Criterios P1

| ID | Criterio | Estado | Evidencia |
|---|---|---|---|
| P1-01 | Inventario de hardware | ✅ PASS (limitación documentada) | Pinout validado; modelo comercial no confirmado |
| P1-02 | Respaldo 64/64 | ✅ PASS | `FLASH_BACKUP_VERIFICATION.md` |
| P1-03 | Integridad 4 MB + SHA-256 | ✅ PASS | `254D91B5…61ADA` |
| P1-04 | Recuperabilidad | ✅ PASS (documentado) | Restauración completa y app0 |
| P1-05 | Diagnóstico de cámara | ✅ PASS | OV3660/`0x20002`/VGA |
| P1-06 | Frame VGA | ✅ PASS | `camera_vga_test_2026-11-08_074719.jpg` |
| P1-07 | Estabilidad | ✅ PASS | Respaldo 64/64 + dos capturas VGA; warning SCCB aislado |
| P1-08 | Trazabilidad | ✅ PASS | Informes, logs, hashes y matriz |
| P1-09 | Seguridad | ✅ PASS | Sin erase; solo app0 autorizada |

## 3. Criterios de cámara

| ID | Criterio | Estado |
|---|---|---|
| P1-C01 | Identificación/pinout | ✅ PASS (pinout funcional; modelo no confirmado) |
| P1-C02 | OV3660 inicializa | ✅ PASS (`ESP_OK`) |
| P1-C03 | Frame VGA 640×480 | ✅ PASS |
| P1-C04 | JPEG decodificable | ✅ PASS (OpenCV) |
| P1-C05 | Imagen guardada y mostrada | ✅ PASS |
| P1-C06 | Sin borrado/escritura no autorizada | ✅ PASS |
| P1-C07 | Logs/config documentados | ✅ PASS |

## 4. Evidencia de cámara

| Evidencia | Archivo | Tamaño | SHA-256 |
|---|---|---|---|
| Frame VGA de prueba | `camera_vga_test_2026-11-08_074719.jpg` | 13 060 bytes | `CC704A1A414A104DBFE2F831010C91F18F4EF2201697E14436458AD636BB92EF` |
| Fotografía del usuario | `face_capture_2026-11-08_074743.jpg` | 13 463 bytes | `2D657D66E5CAB9FBB14C7BCFAED66293F6C441F5A7BB8AC317FA4105E092D3E1` |
| Log limpio | `camera_vga_init_2026-11-08.log` | — | — |
| Log crudo | `camera_vga_boot_2026-11-08.log` | 25 237 bytes | — |

## 5. Respaldo

| Elemento | Valor |
|---|---|
| Archivo | `original_flash_2026-11-07.bin` |
| Tamaño | 4 194 304 bytes |
| SHA-256 | `254D91B54D4777A8147B4E1D94DD83B6A319C954AC34587B7998CC711EB61ADA` |
| Bloques | 64/64 |
| Cabecera/particiones | `0xE9` / `0xAA 0x50` |
| App0 original | `original_app0_2026-11-07.bin` (3 MB) |
| Salvedad | NVS cambió 2 482 bytes por arranque; app/boot/particiones coinciden |

## 6. Qué cambió en la placa

- Se cargó **solo la aplicación de prueba** en `0x10000`.
- **No** se borró la flash, **no** se cambió el bootloader ni la tabla de particiones.
- La app original está respaldada y se puede restaurar.

## 7. Restauración

```powershell
# Restauración completa (4 MB)
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x0 evidence\environment\flash_backup\original_flash_2026-11-07.bin

# Restauración rápida solo de la app original (3 MB)
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x10000 evidence\environment\flash_backup\original_app0_2026-11-07.bin
```

No se ejecutaron; requieren autorización.

## 8. Limitaciones

- **UXGA 1600×1200 no se volvió a probar.** El criterio de Fase 1 era VGA.
- El **modelo comercial** de la placa no se confirmó con fotos; el pinout de cámara sí funciona.
- Queda un warning SCCB aislado (`0x503d`) que no impide VGA.
- La foto es oscura/verdosa por la iluminación; se puede repetir con luz frontal.
- No se midió voltaje ni se inspeccionó la cinta con instrumentos.

## 9. Próximo paso

Integrar la cámara en el firmware del proyecto (Wi-Fi + HTTP/MJPEG o el pipeline definido) usando el pinout validado. El firmware mínimo `esp32cam_vga_min` queda como prueba de regresión de cámara.

## 10. Conclusión

**La Fase 1 está completa para el criterio VGA.** Hay respaldo verificado, cámara funcionando e imágenes reales. No se declara UXGA ni se afirma que el modelo comercial esté confirmado; ambas limitaciones quedan documentadas.
