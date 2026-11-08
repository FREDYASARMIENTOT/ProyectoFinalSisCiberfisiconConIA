# Configuración de red Wi-Fi (2.4 GHz)

> **No hay credenciales en el repositorio.** Este documento explica cómo obtenerlas y dónde guardarlas localmente.

## 1. Requisito clave: 2.4 GHz

La ESP32-CAM solo soporta **Wi-Fi 2.4 GHz** (802.11 b/g/n). No se conecta a redes de 5 GHz.

## 2. Obtener el SSID de 2.4 GHz

### Opción A — Windows

```powershell
netsh wlan show networks mode=Bssid
```

- Windows 11 puede pedir permiso de ubicación; actívalo si no muestra redes.
- En la salida, identifica el canal (1–13 = 2.4 GHz; 36–165 = 5 GHz).
- Si el router usa el mismo nombre para ambas bandas, el canal te dice cuál es cuál.

### Opción B — Router

- Entra al panel del router (normalmente `192.168.1.1` o `192.168.0.1`).
- Revisa la red inalámbrica de 2.4 GHz y su nombre (SSID).
- Si es posible, separa los SSID de 2.4 y 5 GHz (ej. `MiRed` y `MiRed_5G`).

### Opción C — Teléfono

- Ajustes → Wi-Fi → red conectada → frecuencia/canal.
- Apps de análisis Wi-Fi muestran banda y canal.

## 3. Confirmar que el PC y la ESP32 estarán en la misma red

La ESP32 obtiene IP por DHCP del mismo router. El PC debe estar en la misma subred.

```powershell
Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notmatch '^127\.' -and $_.IPAddress -notmatch '^169\.254\.' } |
    Select-Object InterfaceAlias, IPAddress, PrefixLength
```

En la auditoría del 2026-11-07 el PC mostró `192.168.1.36/24` por Ethernet. **Debe verificarse de nuevo** antes de usarlo; no se asume.

- Si el PC está en `192.168.1.0/24`, la ESP32 debe recibir una IP `192.168.1.x`.
- Si el PC está en otra subred (por ejemplo, `10.0.0.x`), la ESP32 debe conectarse a esa red o el PC a la red de la ESP32.
- Evita redes de invitados con **aislamiento de clientes** (AP isolation): impiden que el PC vea la ESP32.
- Si el PC usa VPN, puede perder acceso a la LAN; desconéctala para la demo.

## 4. Guardar las credenciales (sin versionarlas)

### Firmware

```powershell
Copy-Item .\config\secrets.example.h .\config\secrets.h
notepad .\config\secrets.h
```

Completa:

```c
#define WIFI_SSID     "TU_SSID_2G"
#define WIFI_PASSWORD "TU_PASSWORD"
#define DEVICE_TOKEN  "un-token-aleatorio"
```

`config/secrets.h` ya está en `.gitignore`. **No lo subas al repositorio.**

### Python (si aplica)

```powershell
Copy-Item .\.env.example .\.env
notepad .\.env
```

`.env` también está en `.gitignore`.

## 5. Verificar la conexión

1. Carga el firmware (cuando esté autorizado) y abre el monitor serial.
2. La ESP32 debe imprimir su IP (`WiFi.localIP()`).
3. Desde el PC:

   ```powershell
   ping <IP_ESP32>
   Test-NetConnection -ComputerName <IP_ESP32> -Port 80
   ```

4. Abre `http://<IP_ESP32>/mjpeg` en el navegador.

## 6. Seguridad

- Usa WPA2/WPA3; evita redes abiertas.
- No compartas capturas con la contraseña visible.
- Cambia el token del dispositivo antes de la demo.
- La cámara y los endpoints no deben exponerse a Internet (sin port forwarding).
- Al terminar la asignatura, rota la contraseña si se compartió en algún medio.
