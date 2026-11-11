/*
 * Secretos de red — NO versionado (config/secrets.h esta en .gitignore).
 *
 * Copia este archivo a config/secrets.h y rellena tus credenciales:
 *     Copy-Item config\secrets.example.h config\secrets.h
 *
 * El firmware incluye "config/secrets.h" (o el del sketch) mediante
 * SECRETS_HEADER. La contrasena NUNCA debe subirse al repositorio.
 */

#ifndef SECRETS_H
#define SECRETS_H

// --- Red Wi-Fi a la que se conecta la ESP32-CAM --------------------------
// Es la banda de 2.4 GHz: la ESP32 NO soporta 5 GHz.
#define WIFI_SSID       "Sarmiroa"
#define WIFI_PASSWORD   "PEGA_AQUI_TU_CONTRASENA"

// --- Token para el endpoint de control -----------------------------------
// Cadena larga y aleatoria. El cliente Python la envia en X-Device-Token.
#define DEVICE_TOKEN    "CAMBIA_ESTE_TOKEN_POR_UNO_ALEATORIO_LARGO"

// --- Nombre del dispositivo (aparece en /api/status) ---------------------
#define DEVICE_ID       "esp32cam-fredy"

// --- IP fija opcional (0.0.0.0 = usar DHCP) ------------------------------
// Una IP fija evita tener que buscar la placa en el router.
#define STATIC_IP       ""          // p.ej. "192.168.1.50"
#define STATIC_GATEWAY  ""          // p.ej. "192.168.1.1"
#define STATIC_SUBNET   ""          // p.ej. "255.255.255.0"

#endif  // SECRETS_H