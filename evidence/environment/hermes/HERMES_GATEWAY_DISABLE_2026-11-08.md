# Hermes Gateway — desactivación de arranque (2026-11-08)

| Campo | Valor |
|---|---|
| Motivo | El usuario indicó que era una prueba y pidió quitar su arranque, puerto y reserva |
| Estado | ⚠️ **Proceso detenido y lanzador neutralizado**; tarea aún registrada (sin permisos para borrarla) |
| Gateway | `pythonw.exe -m hermes_cli.main gateway run` |
| Puertos liberados | 57364, 54244 |
| Procesos activos | **Ninguno** |
| Config Hermes | **No modificada** |

---

## 1. Qué se encontró

| Elemento | Detalle |
|---|---|
| Tarea programada | `\Hermes_Gateway`, trigger **Al iniciar sesión** |
| Acción | `C:\Users\fredya.sarmiento\AppData\Local\hermes\gateway-service\Hermes_Gateway.cmd` |
| Lanzador | `pythonw.exe -m hermes_cli.main gateway run` |
| Procesos | PID 14448 (`pythonw.exe`, padre) y PID 14616 (`python.exe`) |
| Puertos | 57364 y 54244 (locales, efímeros) |
| Otros arranques | Sin accesos directos en Startup, sin claves Run HKCU/HKLM, sin servicio |

## 2. Qué se hizo

1. Se exportó la tarea a `%LOCALAPPDATA%\hermes\backups_2026-11-08\Hermes_Gateway_task_2026-11-08.xml` (**fuera del repositorio**, porque contiene el SID del usuario).
2. Se copió el lanzador original a `Hermes_Gateway.cmd.bak`.
3. Se copió `gateway_state.json` a `%LOCALAPPDATA%\hermes\backups_2026-11-08\gateway_state_2026-11-08.json.bak`.
4. Se detuvieron los procesos 14448 y 14616.
5. `Unregister-ScheduledTask` y `schtasks /Change /DISABLE` fallaron con **Acceso denegado** (la tarea requiere administrador).
6. Para que no vuelva a arrancar, se renombró el lanzador original a:
   `Hermes_Gateway.cmd.disabled_2026-11-08`
   y se creó un `Hermes_Gateway.cmd` **no-op** que termina con `exit /b 0`.
7. Se verificó: sin procesos gateway, sin conexiones en 57364/54244, no-op exit 0.

## 3. Estado actual

- **No hay gateway Hermes ejecutándose.**
- **No hay puertos reservados** por Hermes.
- Al iniciar sesión, la tarea se ejecutará pero el lanzador no-op **no inicia ningún proceso**.
- La tarea sigue apareciendo como `Ready` en el Programador de tareas; **no se pudo borrar** por permisos.
- La configuración de Hermes (`config.yaml`) **no se tocó**; no se borraron datos, sesiones ni credenciales.

## 4. Cómo borrar la tarea definitivamente (requiere administrador)

Abrir **PowerShell como administrador** y ejecutar:

```powershell
Unregister-ScheduledTask -TaskName 'Hermes_Gateway' -Confirm:$false
```

O en el Programador de tareas: buscar `Hermes_Gateway` → Eliminar.

## 5. Cómo restaurar Hermes (si se necesitara)

1. Borrar el `Hermes_Gateway.cmd` no-op.
2. Renombrar `Hermes_Gateway.cmd.disabled_2026-11-08` a `Hermes_Gateway.cmd`.
3. Rehabilitar la tarea `Hermes_Gateway` (o importar el XML).

## 6. Nota sobre “reserva computacional”

La reserva efectiva era el proceso del gateway (CPU/RAM y puertos). Al detenerlo, se libera. La configuración `gateway.api_server.max_concurrent_runs: 10` permanece en el archivo, pero **no está activa** mientras el gateway no se ejecute. No se editó para no romper una futura restauración.
