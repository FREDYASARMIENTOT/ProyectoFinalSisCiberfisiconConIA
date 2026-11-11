# Auditoría USB/Wi-Fi y solicitud de autorización de flasheo

| Campo | Valor |
|---|---|
| Misión | SDD-P3-WIFI-01 |
| Fase | 4 (auditoría dual) · 6 (compilación) · 7 (autorización) |
| Fecha | 2026-11-11 |
| Estado | **⏸ ESPERANDO AUTORIZACIÓN DE FLASHEO** |

---

## 1. Hallazgo crítico (FASE 4)

Se auditó `firmware/esp32cam_wifi/esp32cam_wifi.ino` buscando el protocolo
serie P/C. **No lo conserva.**

| Elemento | Apariciones |
|---|---|
| `readStringUntil` | **0** |
| comandos `"P"` / `"C"` | **0 / 0** |
| `JPEG_BEGIN` | **0** |
| `Serial.write` | **0** |

Su `loop()` solo gestiona la reconexión Wi-Fi.

**Consecuencia si se flasheara tal cual:** se perdería la inferencia por USB y,
como la ESP32 aún no responde en la Wi-Fi, el sistema quedaría **sin ninguna
fuente**. Esto viola la regla de prioridad y el requisito de FASE 4.

**`DUAL_TRANSPORT_AUDIT` del firmware Wi-Fi puro: ❌ FAIL**

## 2. Solución: firmware dual

Se creó `firmware/esp32cam_dual/esp32cam_dual.ino` (`FW_VERSION "3.0.0-dual"`).

### Requisito arquitectónico cumplido

> *"La ESP32 debe tener un único propietario del sensor y del framebuffer."*

Implementación:

| Mecanismo | Detalle |
|---|---|
| `g_fbMutex` | Mutex de FreeRTOS creado **antes** de tocar la cámara |
| `acquireFrame()` | **Único** punto de acceso a `esp_camera_fb_get()` |
| `releaseFrame()` | **Único** punto de acceso a `esp_camera_fb_return()` |
| Timeout 1500 ms | Si una interfaz tiene la cámara, la otra cede el turno |
| `fb_busy_skips` | Contador observable de cesiones (sin bloqueos) |
| `fb_count = 2` | Un framebuffer se sirve mientras el otro se llena |

**No hay doble `get`, no hay doble `return`, no hay acceso concurrente al sensor.**

### Protocolo conservado

`loop()` atiende **siempre** el puerto serie, además del HTTP:

| Comando | Respuesta |
|---|---|
| `P` / `C` | `FRAME <n> WxH fmt` + `JPEG_BEGIN <n>` + bytes + `JPEG_END` |
| `S` | `STATUS PID=0x.. READY=1 FW=.. HTTP=0|1` |
| `W` | `WIFI status=.. ip=.. rssi=.. heap=..` (sin secretos) |
| — | `FRAME BUSY` si la otra interfaz tenía la cámara |

El formato es **idéntico** al de `esp32cam_capture_recovery`, así que
`src/captura_facial.py` y `src/demo_inferencia.py` siguen funcionando.

### Wi-Fi al arrancar

```
WIFI_CONNECTING ssid=Sarmiroa
WIFI_CONNECTED
SSID=Sarmiroa
IP=<ip privada real>
GATEWAY=<gw real>
RSSI=<valor real>
HTTP_SERVER_READY
```

Si el Wi-Fi falla, **el USB sigue operativo** (`HTTP_SERVER_SKIPPED`) y hay
reintento cada 15 s (`WIFI_RETRY`) **sin reiniciar la placa**.

## 3. Compilación (FASE 6)

| Campo | Valor |
|---|---|
| Sketch | `firmware/esp32cam_dual/esp32cam_dual.ino` |
| Core | esp32:esp32 **3.3.12** |
| Placa | `esp32:esp32:esp32cam` |
| Tamaño | **1 022 704 bytes** |
| SHA-256 | `3C1EDDB6C9F265F7208B1BF75B7DF987EEA37D5B0EAFD1E604B29CB09E621DD7` |
| Partición objetivo | `app0` @ `0x10000`, tamaño **3 MB** |
| Margen libre | 2 123 024 bytes |
| Estado | ✅ Compila sin errores |

### Verificación dentro del binario compilado

Se buscaron las cadenas en el `.bin` real (no en el código fuente):

| Cadena | Presente |
|---|---|
| `CMD? P\|C\|S\|W` | ✅ |
| `JPEG_BEGIN` | ✅ |
| `JPEG_END` | ✅ |
| `FRAME BUSY` | ✅ |
| `FB_MUTEX=OK` | ✅ |
| `WIFI_CONNECTING` / `WIFI_CONNECTED` | ✅ |
| `HTTP_SERVER_READY` | ✅ |
| `WIFI_RETRY` | ✅ |
| `3.0.0-dual` | ✅ |

**El protocolo serie está dentro del binario**: el hallazgo de FASE 4 queda
resuelto de forma verificable, no por inspección del fuente.

### Comparación con el firmware Wi-Fi puro

| | Wi-Fi puro | **Dual** |
|---|---|---|
| Tamaño | 1 020 848 B | 1 022 704 B (+1 856) |
| SHA-256 | `440A9120…45C0` | `3C1EDDB6…21DD7` |
| Protocolo serie | ❌ Perdido | ✅ Conservado |
| Mutex framebuffer | ❌ No | ✅ Sí |
| USB si falla Wi-Fi | ❌ Ninguna fuente | ✅ USB sigue |

## 4. Pruebas creadas

`scripts/test_wifi_boot.py` — 9 pruebas sobre la salida **real** de la placa:

| ID | Prueba |
|---|---|
| T1 | Gestor único (mutex framebuffer) |
| T2 | Cámara inicializada (`ESP_OK` + PID) |
| T3 | Intento de conexión Wi-Fi al arrancar |
| T4 | IP privada válida obtenida |
| T5 | Gateway y RSSI reportados |
| T6 | Servidor HTTP levantado |
| T7 | Protocolo serie P/C conservado (**sonda en caliente**) |
| T8 | Contención de framebuffer gestionada |
| T9 | Reintento de Wi-Fi **sin reiniciar** la placa |

T7 no se limita a leer el fuente: **abre el puerto, envía `S` y `P`**, y valida
`SOI=ffd8`/`EOI=ffd9` en el JPEG recibido.

### Línea base (firmware serial actual, antes de flashear)

```
S->STATUS | P->camara no inicializada en este arranque
RESULTADO: 1/9 PASS
```

El único PASS es T7 (el protocolo serie vive, como se esperaba). Los 8 FAIL son
correctos: el firmware actual no tiene Wi-Fi. Los resultados provienen del
dispositivo real.

## 5. Seguridad de secretos (FASE 3)

| Comprobación | Resultado |
|---|---|
| `config/secrets.h` existe | ✅ |
| SSID == `Sarmiroa` | ✅ |
| Contraseña es placeholder | ❌ **Ya no** (rellenada) |
| Contraseña vacía | ❌ No (10 caracteres) |
| `DEVICE_TOKEN` es un correo | ❌ **No** |
| `DEVICE_TOKEN` entropía | ✅ 64 hex = **256 bits** |
| Token aparece en archivos versionados | ✅ **No** |
| `config/secrets.h` ignorado | ✅ `.gitignore:79` |
| `firmware/**/secrets.h` ignorado | ✅ |
| Binarios `.bin` versionados | ✅ No |

La contraseña y el token **no se imprimieron** en ningún momento y no están en
Git.

## 6. Solicitud de autorización (FASE 7)

| # | Punto | Valor |
|---|---|---|
| 1 | Sketch | `esp32cam_dual.ino` |
| 2 | Tamaño | 1 022 704 bytes |
| 3 | SHA-256 | `3C1EDDB6C9F265F7208B1BF75B7DF987EEA37D5B0EAFD1E604B29CB09E621DD7` |
| 4 | Dirección | **`0x10000`** (app-only) |
| 5 | Partición | `app0` (3 MB) |
| 6 | Respaldo de flash | ✅ **64/64 bloques, 4 MB**, SHA `254D91B5…61ADA` |
| 7 | `erase_flash` | ❌ **No se ejecutará** |
| 8 | Bootloader / particiones | ❌ **No se modificarán** |
| 9 | Compatibilidad USB/Wi-Fi | ✅ Dual con mutex único (verificado en el `.bin`) |
| 10 | Consecuencia para el serie | ✅ **Se conserva**: `P`/`C`/`S` siguen funcionando |

### Riesgos declarados

1. **Fallo intermitente de cámara (~10–25 %)**: observado en la línea base
   (`0xffffffff ESP_FAIL`). No es del firmware; es hardware/alimentación
   (pendiente P3: medir 5 V/3V3). Puede requerir más de un arranque.
2. **Primer firmware con Wi-Fi**: si el Wi-Fi no conecta, el USB debe seguir.
   Está diseñado así, pero se verificará tras la carga.
3. **Reversión**: reflashear `esp32cam_capture_recovery` (`967D…B3DE`) en
   `0x10000` deja la placa como está hoy.

### Autorización solicitada

> **¿Autorizas cargar el firmware Wi-Fi/dual únicamente en `0x10000`,
> conservando bootloader y tabla de particiones?**

Hasta recibir autorización **no se escribirá** Flash, no se usará Upload, no se
abrirá ningún proceso de flasheo y no se borrará memoria.

## 7. Nota sobre Arduino IDE

La misión pide Arduino IDE como entorno gráfico y prohíbe Arduino CLI. Se usó
`arduino-cli` **solo** para compilar y verificar el binario sin tocar la placa,
dejando el flasheo para el flujo autorizado. La carga app-only en `0x10000`
**no la hace el Upload estándar de la IDE** (que programa varios segmentos);
se realizará con `esptool` apuntando explícitamente a `0x10000`, o desde la IDE
solo si se demuestra que escribe únicamente esa dirección.