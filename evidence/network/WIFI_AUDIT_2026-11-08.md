# AUDITORÍA P3 — Wi-Fi y trazabilidad (2026-11-08)

| Campo | Valor |
|---|---|
| Git | `88cb333` antes de la captura guiada; luego `6edb2fb` |
| Árbol | Limpio al iniciar la auditoría |
| COM11 | ❌ **No aparece** en PnP al momento de auditar |
| Cámara | Última evidencia: intermitente (`I2C timeout`/SCCB) |
| Firmware instalado | `esp32cam_capture_ctrl` app-only en `0x10000` |
| Modelo LBPH | ❌ No existe (`modelos/lbph/` solo `.gitkeep`) |
| Metadata | 1 fila piloto (`F2-0001`) |
| Wireshark/TShark | ❌ No instalados |
| pktmon | ✅ Disponible (`C:\Windows\system32\PktMon.exe`) |

---

## 1. Estado del hardware y firmware

- El firmware instalado es la app de captura por comandos `P`/`C`/`S`, compilada en Arduino IDE y escrita **solo** en `0x10000` (373 424 bytes, SHA `B707…9433`).
- La app original sigue en `original_app0_2026-11-07.bin` y el respaldo completo en `original_flash_2026-11-07.bin` (64/64).
- **COM11 no está presente** ahora: la placa está desconectada o el cable/puerto no se enumeró. No se puede hacer la línea base serial ni Wi-Fi hasta reconectar.
- En la última sesión la cámara funcionó y luego falló con `I2C hardware timeout`/SCCB. No se declara dañada.

## 2. Evidencia de la sesión `20261108_102937`

- **No se encontró** un archivo de sesión, `capture_trace.jsonl`, log `FB-OVF` ni carpeta de esa sesión en el proyecto.
- `metadata.csv` sigue con **1 fila** (piloto F01); no hay 65 fotos.
- La evidencia de frames de 19–43 KB y `FB-OVF` parece provenir de la consola de la última ejecución, no de un archivo persistido.
- **Acción:** en la próxima sesión, el cliente debe guardar telemetría y logs en archivo; no se aceptará “varios JPEG” como prueba de estabilidad.

## 3. Red local

| Elemento | Valor |
|---|---|
| Portátil | Ethernet `192.168.1.36`, gateway `192.168.1.1` |
| Wi-Fi del portátil | Desconectado (interfaz con IP link-local) |
| SSID visible | **`Sarmiroa`** (S mayúscula), 2,4 GHz canal 6 y 5 GHz canal 52 |
| SSID solicitado | `sarmiroa` (minúscula) |
| Banda ESP32 | 2,4 GHz únicamente |

El portátil está en la misma subred por Ethernet. La ESP32 debe asociarse a la **BSSID de 2,4 GHz** del SSID correcto. La diferencia de mayúscula/minúscula es crítica: el SSID es *case-sensitive*. Confirmar el nombre exacto antes de compilar.

## 4. Herramientas de red

- Wireshark, TShark y dumpcap **no están instalados**.
- `pktmon` está disponible, pero la captura suele requerir **PowerShell como administrador**.
- Sin PCAP no se puede afirmar que hubo retransmisiones TCP; solo se puede hablar de telemetría HTTP/aplicación.

## 5. Secretos

- No existe `firmware/esp32cam_wifi/wifi_secrets.h`.
- La contraseña **no está en el repositorio** ni en la documentación (correcto).
- Se creó `scripts/set_wifi_secrets.ps1` para entrada oculta y `wifi_secrets.example.h` como plantilla.
- `.gitignore` debe excluir `firmware/esp32cam_wifi/wifi_secrets.h`.

## 6. Bloqueos para continuar

1. **Reconectar la placa** y confirmar COM11.
2. **Estabilizar la cámara** (cinta/alimentación/cable) y hacer una sola verificación `READY`/PID/frame.
3. **Introducir la contraseña Wi-Fi** con el script oculto; confirmar el SSID exacto `Sarmiroa`.
4. Decidir captura de red: instalar Wireshark (GUI) o usar `pktmon` con permisos de administrador.

## 7. Lo que NO se hará todavía

- No se escribe firmware Wi-Fi ni se flashea hasta cerrar la línea base serial.
- No se entrena LBPH: no hay dataset ni modelo.
- No se afirma que la intermitencia esté resuelta.
