#pragma once
// Plantilla de secretos del firmware ESP32-CAM.
// Copiar este archivo como config/secrets.h y completar los valores.
// config/secrets.h está en .gitignore y NUNCA debe subirse al repositorio.

// Red Wi-Fi 2.4 GHz (la ESP32-CAM no soporta 5 GHz).
#define WIFI_SSID     "TU_SSID_2G"
#define WIFI_PASSWORD "TU_PASSWORD"

// Token compartido para /api/control. Cambiarlo por un valor aleatorio.
#define DEVICE_TOKEN  "cambia-este-token"

// Identificador legible; si se omite, el firmware usa la MAC.
#define DEVICE_ID     "esp32cam-01"
