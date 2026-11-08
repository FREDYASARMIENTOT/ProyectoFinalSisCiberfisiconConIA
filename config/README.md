# Configuración

| Archivo | Se versiona | Propósito |
|---|---|---|
| `secrets.example.h` | ✅ | Plantilla de credenciales Wi-Fi y token del dispositivo |
| `secrets.h` | ❌ (en `.gitignore`) | Valores reales, solo en el equipo local |
| `.env.example` | ✅ | Variables de la aplicación Python |
| `.env` | ❌ | Valores reales |
| `board.json` | ✅ (cuando exista) | Placa confirmada, puerto y parámetros de cámara |
| `threshold.json` | ✅ (cuando exista) | Umbral LBPH calibrado y métricas que lo justifican |

## Regla

Nunca se commitean credenciales. Antes de cada commit:

```powershell
git diff --cached | Select-String -Pattern 'WIFI_PASSWORD|DEVICE_TOKEN'
```

## Wi-Fi

La ESP32-CAM solo admite **2.4 GHz**. El SSID debe ser de una red 2.4 GHz; si el router usa el mismo nombre para 2.4 y 5 GHz, puede ser necesario separar los SSID o fijar el canal.
