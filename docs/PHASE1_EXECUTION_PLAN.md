# Plan de ejecución condicionado — Fase 1

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital — Sistemas Ciberfísicos con IA |
| Estado | **Nada ejecutado**; ambos procedimientos requieren autorización |
| Regla | Una autorización para respaldar **no** autoriza flashear |

---

## E1 — Respaldo original (solo lectura)

### Precondiciones

1. Cable USB corto de datos, puerto directo, sin hub.
2. Placa estable; no moverla durante el proceso.
3. Autorización expresa.
4. COM11 confirmado como FTDI de la placa.

### Comando

```powershell
.\scripts\backup_flash_safe_v2.ps1 `
  -Port COM11 `
  -Resume `
  -DoubleRead `
  -WaitPortSeconds 15 `
  -PauseMs 300
```

### Qué hace

- Verifica MAC `20:50:0D:8D:0E:14`.
- Reutiliza los 13 bloques verificados.
- Lee los 51 faltantes con doble lectura.
- Se detiene si COM11 desaparece.
- Ensambla solo con 64/64.
- Verifica 4 194 304 bytes, SHA-256, cabecera, particiones y 5 relecturas.

### Riesgo

`esptool` reinicia la placa para entrar al bootloader. **No escribe** en la flash.

### Si falla

- No se modifica la placa.
- Los bloques previos se conservan.
- Se reanuda con `-Resume`.

### Éxito

- 64/64 bloques.
- `original_flash_2026-11-07.bin` de 4 194 304 bytes.
- SHA-256 registrado.
- Log completo.

---

## E2 — Diagnóstico real de cámara (requiere E1 completo)

### Precondiciones

1. **E1 completo y verificado** (64/64 + SHA-256).
2. Autorización **separada** para flashear.
3. Modelo/pinout al menos documentado como hipótesis.
4. Aceptar que se reemplaza la app original.

### Binario

| Dato | Valor |
|---|---|
| Sketch | `firmware/esp32cam_diag_safe/esp32cam_diag_safe.ino` |
| Binario | `evidence/compilation/esp32cam_diag_safe_2026-11-08.bin` |
| SHA-256 | `87749351FDCF7412ADB7781917BF8C413B2473504B77A3B8DCE57C8DE1EE0B7F` |
| FQBN | `esp32:esp32:esp32:PSRAM=enabled,PartitionScheme=huge_app` |

### Riesgo

- Se reemplaza la aplicación original en `app0`.
- El esquema de particiones podría cambiar.
- La recuperación depende del respaldo E1.

### Recuperación

```powershell
# NO ejecutar sin autorización
.\.venv\Scripts\python.exe -m esptool --chip esp32 --port COM11 `
  write-flash 0x0 evidence\environment\flash_backup\original_flash_2026-11-07.bin
```

### Secuencia

1. Flashear el sketch seguro.
2. Abrir Monitor Serie 115200.
3. Leer PID/VER/MIDH/MIDL.
4. VGA → frame válido.
5. SVGA solo si VGA OK.
6. UXGA solo si SVGA OK.
7. Registrar errores SCCB, heap y PSRAM.

### Éxito

- **P1-06:** al menos un frame VGA válido.
- La detección OV3660 no cuenta como éxito.

### Si falla

- Detenerse; no insistir con UXGA.
- Documentar error.
- Restaurar el respaldo si es necesario (con autorización).

---

## Secuencia de autorizaciones

| Orden | Autorización | Efecto | Estado |
|---|---|---|---|
| 1 | E1: leer flash | Reinicia, no escribe | **Pendiente** |
| 2 | E2: flashear diagnóstico | Escribe app0, reinicia | **Pendiente** |
| 3 | Restaurar si falla | Escribe flash completa | Solo si E1/E2 lo requieren |

No se solicita la autorización 2 hasta completar la 1.

## Criterios de parada

- COM11 desaparece.
- MAC inesperada.
- Hash/tamaño inconsistente.
- Olor/calentamiento.
- Cualquier intento de escribir sin respaldo 64/64.

## Trazabilidad

| Criterio | Procedimiento |
|---|---|
| P1-02 | E1 (64/64) |
| P1-03 | E1 (4 MB + SHA-256) |
| P1-04 | Restauración documentada |
| P1-06 | E2 (frame VGA) |
| P1-07 | Logs E1/E2 |
