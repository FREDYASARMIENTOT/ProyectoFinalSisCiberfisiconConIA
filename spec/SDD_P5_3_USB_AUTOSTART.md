# SDD-P5.3 — Autostart USB de la ESP32-CAM y apertura automática de la web

| Campo | Valor |
|---|---|
| ID | SDD-P5.3-USB-AUTOSTART |
| Versión | 1.0 |
| Fecha | 2026-11-14 |
| Proyecto | ProyectoFinalSisCiberfisiconConIA |
| Estado | **Implementado y probado en software. NO instalado en Windows.** |

---

## 1. Objetivo

Que al conectar la ESP32-CAM por USB:

1. Windows detecte el adaptador FTDI (`VID_0403` / `PID_6001`).
2. Se obtenga el COM **dinámicamente**, sin abrirlo.
3. Se arranque la webapp Python **solo si no está activa**.
4. Se verifique `HTTP 200` en `http://127.0.0.1:8000/api/status`.
5. Se abra el navegador predeterminado **una sola vez por conexión**.

Al desconectar: el servidor **sigue activo**; no se cierran procesos del usuario.

---

## 2. Arquitectura

```
Windows detecta USB
        │
        ▼
scripts/usb_autostart.ps1        ← supervisor (enumera PnP, NUNCA abre COM)
        │
        ├── Get-FtdiDevices       VID 0403 / PID 6001
        ├── Get-ComDelPuerto      COM por número de serie (no por COM11)
        ├── Test-WebApp           HTTP 200 en /api/status
        ├── Start-WebApp          lanza scripts/servir.py (lanzador oficial)
        ├── Wait-WebApp           espera hasta 30 s
        └── Open-AppBrowser       Start-Process (navegador predeterminado)
                │
                ▼
        evidence/usb/usb_autostart.jsonl   (log de eventos)
        evidence/usb/usb_autostart_state.json (navegador ya abierto por InstanceId)
        evidence/usb/usb_autostart.lock      (instancia única por PID)
```

### Reutilización, no duplicación

Se reutilizan los componentes existentes:

- `scripts/servir.py` — lanzador **oficial**: comprueba dependencias, detecta si
  ya hay un servidor sano, espera `/api/status` y **no mata procesos** por defecto.
- `scripts/monitor_usb.ps1` — supervisor previo de diagnóstico; **no se modifica**.
  `usb_autostart.ps1` es el supervisor operativo de esta misión.

---

## 3. Flujo de conexión USB

### Al conectar

1. Sondeo PnP cada 3 s (mínimo 2 s).
2. Se detecta el nodo con `VID_0403` y `PID_6001`.
3. **Debounce de 3 s** (rango 2–5): se vuelve a comprobar que el dispositivo
   sigue presente antes de declarar la conexión. Evita falsos positivos
   mientras Windows termina de enumerar en dos pasos
   (*USB Serial Converter* → *USB Serial Port*).
4. Se obtiene el COM del nodo `Port`, casando por **número de serie**.
5. Si el servidor responde HTTP 200 → se reutiliza.
6. Si no responde:
   - Se identifica el dueño del puerto 8000.
   - Si **no** es del proyecto → conflicto: se registra y **se detiene** (no se mata).
   - Si es del proyecto o no hay dueño → se lanza `servir.py`.
7. Se espera HTTP 200 hasta 30 s.
8. Se abre el navegador **solo** si hay HTTP 200 y **solo** si no se abrió ya
   para ese `InstanceId`.

### Al desconectar

1. Se registra `ftdi_desconectado`.
2. Se **mantiene** el servidor Python (no se cierra).
3. Se marca cámara y LED como **NO CONFIRMADOS**.
4. Se borra `browser_instance` del estado: la próxima conexión reabrirá el navegador.

---

## 4. Identificación FTDI

| Nivel | Cómo se determina | Qué prueba |
|---|---|---|
| USB presente | `Win32_PnPEntity` con `VID_0403` | el adaptador existe |
| COM asignado | nodo `(COMnn)` casado por serial | Windows le dio puerto |
| ESP32 validada | respuesta del firmware (fuera de este script) | **NO lo prueba el autostart** |

**El autostart no valida la placa.** Solo detecta el adaptador y arranca la web.

### Identidad del evento: InstanceId PnP, no el COM

Se usa `USB\VID_0403&PID_6001\A5069RR4` como identidad. Motivo: el COM
puede cambiar de `COM11` a `COM12` sin que sea una conexión distinta, y
viceversa un mismo COM puede reaparecer tras reconectar.

### Configuración persistente opcional

`config/usb_device.json` con `{"instance_id": "USB\\VID_0403&PID_6001\\A5069RR4"}`
restringe el autostart a **esa** placa. Si no existe el archivo, se acepta
cualquier FTDI `0403:6001`. El archivo **no se crea automáticamente**:
requiere acción del usuario para no fijar un identificador por accidente.

---

## 5. Inicio seguro del servidor

### Distinción de cuatro estados

No se declara «listo» por tener un proceso. Se distinguen:

| Estado | Cómo se comprueba |
|---|---|
| Proceso iniciado | `Start-Process` devuelve PID |
| Servidor escuchando | socket en `LISTEN` sobre el puerto |
| Endpoint de salud | `HTTP 200` en `/api/status` |
| Aplicación web lista | las tres anteriores |

**Solo se abre el navegador cuando hay HTTP 200.**

### Conflicto de puerto

Si el puerto 8000 lo ocupa un proceso que **no** pertenece al proyecto:

```
CONFLICTO: el puerto 8000 lo ocupa 'otro.exe' (PID 1234)
           NO es de este proyecto. No se mata. Autostart detenido.
```

Código de salida `4`. **Nunca se ejecuta `Stop-Process` sobre procesos ajenos.**

---

## 6. Política de apertura del navegador

| Situación | ¿Se abre? |
|---|---|
| Primera conexión y HTTP 200 | **Sí** |
| Misma conexión, sondeo siguiente | No (ya consta en `browser_instance`) |
| Servidor ya activo + conexión nueva | **Sí** (es una conexión nueva) |
| Sin HTTP 200 | **No** |
| `-NoBrowser` (pruebas) | No |

El estado se guarda en `evidence/usb/usb_autostart_state.json`, de modo que
sobrevive a reiniciar el supervisor: no se reabre una pestaña por cada arranque.

---

## 7. Prevención de duplicados

| Duplicado posible | Mecanismo |
|---|---|
| Dos supervisores | `usb_autostart.lock` con PID; si el PID vive y es del supervisor, se sale con código `3` |
| Dos servidores | Se consulta HTTP 200 **antes** de lanzar; además `servir.py` ya reutiliza |
| Dos pestañas | `browser_instance` en el archivo de estado |
| Dos tareas programadas | `Register-ScheduledTask -Force` (reemplaza, no duplica) |
| Dos tareas al iniciar sesión | `MultipleInstances = IgnoreNew` |

---

## 8. Instalación

**NO se ha ejecutado.** El instalador es *dry-run* por defecto.

```powershell
# 1. Ver el plan (no modifica nada)
.\scripts\install_usb_autostart.ps1

# 2. Instalar de verdad — REQUIERE AUTORIZACIÓN DEL USUARIO
.\scripts\install_usb_autostart.ps1 -ConfirmarInstalacion
```

### Qué crea

| Elemento | Valor |
|---|---|
| Nombre de la tarea | `ESP32CAM_USB_Autostart` |
| Disparador | Al iniciar sesión del usuario actual |
| Nivel | **Limitado** (sin administrador) |
| Acción | `pwsh.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "<proyecto>\scripts\usb_autostart.ps1"` |
| Directorio de trabajo | Raíz del proyecto (nunca rutas temporales) |
| Repetición | `MultipleInstances = IgnoreNew` |
| Límite de tiempo | Sin límite (`00:00:00`) |
| Reintentos | 2, cada 1 minuto |

### Probar sin reiniciar sesión

```powershell
Start-ScheduledTask -TaskName "ESP32CAM_USB_Autostart"
```

---

## 9. Desinstalación

```powershell
# Ver el plan
.\scripts\uninstall_usb_autostart.ps1

# Desinstalar de verdad — REQUIERE AUTORIZACIÓN
.\scripts\uninstall_usb_autostart.ps1 -ConfirmarDesinstalacion

# Además borrar el log
.\scripts\uninstall_usb_autostart.ps1 -ConfirmarDesinstalacion -BorrarEstado
```

Elimina **solo**: la tarea del proyecto y los archivos `.lock` / `_state.json`.
**No toca**: el servidor Python, datos, modelos, fotografías, evidencias ni
otras tareas de Windows. El log se conserva salvo `-BorrarEstado`.

---

## 10. Logs

| Archivo | Contenido |
|---|---|
| `evidence/usb/usb_autostart.jsonl` | Una línea JSON por evento |
| `evidence/usb/usb_autostart_state.json` | `browser_instance`, `last_seen` |
| `evidence/usb/usb_autostart.lock` | PID del supervisor activo |

Campos de cada evento:

```json
{"ts":"2026-11-14T00:40:12.123-05:00","kind":"ftdi_conectado",
 "detail":"FTDI detectado: COM11","origin":"HARDWARE_VERIFIED",
 "instance_id":"USB\\VID_0403&PID_6001\\A5069RR4","com":"COM11",
 "server":true,"browser":false}
```

Eventos posibles: `ftdi_conectado`, `ftdi_desconectado`, `servidor_reutilizado`,
`servidor_arrancado`, `servidor_listo`, `servidor_sin_respuesta`,
`servidor_error`, `conflicto_puerto`, `navegador_abierto`.

`origin` vale `HARDWARE_VERIFIED` solo si el dispositivo es real; con
`-SimularConectado` vale `SIMULATED`.

---

## 11. Pruebas

`scripts/test_usb_autostart.ps1` — **32 casos**, grupos A/B/C/D.

| Grupo | Qué cubre | Casos |
|---|---|---|
| A — Arranque | proyecto, scripts, sintaxis, servidor, listener, ruta de salud, navegador | A1–A8 |
| B — Detección USB | VID/PID, COM dinámico, no abrir COM, debounce, sondeo, desconexión | B1–B9 |
| C — Idempotencia | lock, dos ejecuciones, estado del navegador, instalador, dry-run, huérfanos | C1–C7 |
| D — Seguridad | no flasheo, no RESET, no comandos serie, no GPIO4, no cámara, logs sin secretos, no matar procesos | D1–D8 |

Resultado: **32/32 PASS**, origen `SOFTWARE_ONLY` / `SIMULATED`.

### Falsos positivos corregidos durante las pruebas

Documentados porque afectan a la validez de la evidencia:

1. **C7** contaba el propio script de test (`test_usb_autostart.ps1` contiene
   la cadena `usb_autostart`). Corregido excluyendo `*test_usb_autostart*`.
2. **D4** buscaba `GPIO4` en el texto completo, pero el header del supervisor
   dice literalmente «NO activa GPIO4». Corregido analizando el **código
   efectivo sin comentarios**.
3. **B1/B2** fallaban porque `exit` dentro de un `.ps1` invocado con `&`
   termina también el script llamador. Corregido ejecutando el supervisor en
   **proceso aparte** (`pwsh -File`).

---

## 12. Limitaciones

1. **La disponibilidad de la web no demuestra que la cámara haya inicializado.**
   Son hechos independientes: el servidor puede responder HTTP 200 mientras
   `/capture` devuelve 503 porque la cámara no inicializó (~50 % de arranques,
   fallo de hardware pendiente de P3/P6).
2. El autostart **no valida** la placa: solo detecta el adaptador FTDI.
3. El COM se obtiene por enumeración PnP; si Windows tarda en exponer el nodo
   `Port`, la primera iteración informa «no expuesto aun» y la siguiente ya
   lo encuentra.
4. La detección es por **sondeo**, no por eventos WMI. Con 3 s de intervalo la
   latencia máxima percibida es de ~3 s más el debounce.
5. Si el puerto 8000 lo ocupa un proceso ajeno, el autostart se **detiene**
   (código 4) en lugar de intentar liberarlo.
6. La tarea programada arranca el supervisor **al iniciar sesión**, no como
   servicio: si el usuario cierra sesión, el autostart no actúa.

---

## 13. Riesgos pendientes

| ID | Riesgo | Impacto | Mitigación |
|---|---|---|---|
| R1 | El enlace USB se desenumeró dos veces en sesiones previas | Alto | El supervisor reconecta solo; no hay ciclos de alimentación |
| R2 | Fallo de inicialización de cámara ~50 % | Alto | Ajeno al autostart. Pendiente P3 (medir 5 V/3 V3) y P6 (reseat FFC) |
| R3 | LED blanco observado encendido con `led=false` | Medio | `LED_STATE_MISMATCH` registrado; requiere observación física |
| R4 | El instalador crea una tarea persistente | Medio | Doble confirmación: dry-run por defecto y `-ConfirmarInstalacion` |
| R5 | Arduino IDE con Monitor Serie abierto ocupa el COM | Medio | El autostart no abre COM, así que no compite; el servidor sí lo necesitaría |

---

## 14. Criterios de aceptación

| Criterio | Resultado | Origen |
|---|---|---|
| Detección FTDI | PASS | SOFTWARE_ONLY + SIMULATED |
| VID/PID correctos | PASS | SOFTWARE_ONLY |
| COM dinámico | PASS | HARDWARE (COM11 detectado) |
| Puerto COM no abierto | PASS | SOFTWARE_ONLY (código) |
| Servidor existente reutilizado | PASS | SOFTWARE_ONLY |
| Servidor nuevo iniciado | PASS | SOFTWARE_ONLY |
| HTTP 200 | PASS | SOFTWARE_ONLY |
| Navegador una sola vez | PASS | SOFTWARE_ONLY (lógica de estado) |
| Navegador abierto de verdad | **NOT TESTED** | requiere evento físico |
| Duplicados controlados | PASS | SOFTWARE_ONLY |
| Desconexión reconocida | PASS | SIMULATED (lógica) |
| Reconexión reconocida | **NOT TESTED** | requiere evento físico |
| No comandos seriales | PASS | SOFTWARE_ONLY |
| No activa cámara | PASS | SOFTWARE_ONLY |
| No activa GPIO4 | PASS | SOFTWARE_ONLY |
| No flashea firmware | PASS | SOFTWARE_ONLY |
| Instalador creado, no ejecutado | PASS | — |
| Desinstalador creado, no ejecutado | PASS | — |

> Los criterios marcados **NOT TESTED** requieren conectar y desconectar la
> placa físicamente. No se declaran PASS por simulación.