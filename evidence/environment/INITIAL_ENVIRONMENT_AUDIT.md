# INITIAL ENVIRONMENT AUDIT — Auditoría inicial del entorno

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM |
| Fase | 0–1 (reconocimiento del entorno e inventario) |
| Fecha | 2026-11-07 20:55–21:15 (America/Bogota, UTC−05:00) |
| Equipo | Lenovo 21MR · Intel Core Ultra 5 125U · 31.3 GB RAM |
| SO | Microsoft Windows 11 Enterprise 10.0.26200 |
| Autor | Agente DSH (ingeniero de sistemas ciberfísicos) |
| Estado | Diagnóstico completo · **sin escritura en flash** · pendiente de aprobación |

---

## 0. Veredicto

**Buenas noticias:** la ESP32-CAM **está conectada y funciona** a nivel de chip. Se identificó como **ESP32-D0WD-V3 rev 3.1**, 4 MB de flash, PSRAM presente, MAC `20:50:0d:8d:0e:14`, a través de un adaptador **FTDI FT232R (COM11)** con auto-reset.

**Bloqueo actual:** la **cámara no inicializa**. El firmware ya instalado (ESP-IDF v4.1) imprime:

```
[E][camera.c:1113] camera_probe(): Detected camera not supported.
[E][camera.c:1379] esp_camera_init(): Camera probe failed with error 0x20004
Camera init failed with error 0x20004
```

Ese error (`ESP_ERR_NOT_SUPPORTED`) apunta a cinta FFC mal conectada, sensor distinto al esperado por el firmware, o módulo defectuoso. **No se puede afirmar que la cámara esté rota** hasta revisar la cinta y leer el PID del sensor.

**No se ha escrito nada en la flash.** El respaldo de la imagen original de 4 MB está **pendiente**: el adaptador FTDI falla con lecturas de más de ~192 KB (`Read more than expected`), aunque las lecturas de 64 KB son estables. Se documenta como R-18 y como requisito previo al flasheo.

---

## 1. Raíz del proyecto y rutas compartidas

| Recurso | Ruta efectiva | Estado |
|---|---|---|
| Raíz autorizada | `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA` | Única, sin proyecto duplicado |
| Carpeta compartida DSH | la misma raíz | ✅ |
| Perfil DSH | `C:\Users\fredya.sarmiento\.dsh` | ✅ |
| Sesión DSH | `...\.dsh\sessions\--D-Proyectos-ProyectoFinalSisCiberfisiconConIA--` | ✅ |
| Agente DeepSeek | mismo perfil `.dsh` | ✅ |
| VS Code CLI | `D:\Users\fredya.sarmiento\AppData\Local\Programs\Microsoft VS Code\bin\code.cmd` | ✅ v1.145.2 |
| Ventana VS Code | ninguna abierta al momento de la auditoría | ⚠️ |
| OneDrive UR | `D:\OneDrive - Universidad del rosario` | Revisado; sin guía del proyecto |

Se usa la carpeta autorizada como raíz común (D-001); no se crea una carpeta anidada.

---

## 2. Materiales del docente y bibliografía

| Archivo | Qué es | ¿Guía del proyecto? |
|---|---|---|
| `references/digital_twins_Tao_2019.pdf` | Tao et al., *Digital Twin in Industry: State-of-the-Art*, IEEE TII 15(4), 2019 | No: bibliografía |
| `references/Entregable_Lecciones_Aprendidas_Reto_ICT.docx` | Entregable de otra asignatura | No |

**No se localizó la guía docente** ni las **fotografías de los dos dispositivos**. Riesgo R-01. Los requisitos quedan marcados `PENDIENTE DE CONTRASTE`.

---

## 3. Hardware detectado

### 3.1 Equipo anfitrión

| Elemento | Valor |
|---|---|
| Modelo | Lenovo 21MR |
| CPU | Intel Core Ultra 5 125U (12 núcleos / 14 hilos) |
| RAM | 31.3 GB |
| Disco C: / D: | 59.7 GB / 43.4 GB libres |
| Webcam integrada | Chicony `04F2:B808` (fuente de simulación) |
| Bluetooth | Realtek `0BDA:4853` |
| Huella | FPC `10A5:D805` |

### 3.2 ESP32-CAM (Dispositivo A) — **detectada**

| Dato | Valor | Evidencia |
|---|---|---|
| Puerto | `COM11` | `10_port_detection.*` |
| Puente USB-UART | FTDI FT232R (`0403:6001`, serial `A5069RR4`) | PnP |
| Chip | **ESP32-D0WD-V3 rev 3.1**, 240 MHz, 40 MHz | `esptool chip-id` |
| MAC | `20:50:0d:8d:0e:14` | `esptool chip-id` |
| Flash | **4 MB**, DIO, 40 MHz, JEDEC `0x5E/0x4016` | `esptool flash-id` |
| PSRAM | Presente (`PSRAM OK` en el boot log); tamaño por determinar | Boot log |
| Bootloader | ESP-IDF v4.1-dirty, chip revision 3 | Boot log |
| Particiones | nvs, otadata, app0 (3 MB @0x10000), spiffs (960 KB @0x310000) | Boot log |
| Auto-reset | Sí (DTR/RTS) | `esptool` conecta y reinicia |
| Cámara | **Falla** (`0x20004`) | Boot log |
| SD | `Card Mount Failed` (sin tarjeta) | Boot log |
| Modelo de placa | Pendiente de fotos; compatible con AI-Thinker ESP32-CAM | — |

### 3.3 ESP32 DevKit (Dispositivo B) — **no detectada**

No aparece un segundo puerto COM ni un VID de Espressif/WCH. No se asume que tenga cámara.

### 3.4 Puertos COM

| Puerto | Chip | Driver | Datos |
|---|---|---|---|
| `COM11` | FTDI FT232R | FTDI 2.12.36.20 | Boot log ESP-IDF + respuesta a `esptool` |

La primera apertura no capturó datos (la placa ya había arrancado); las capturas posteriores, con reset por DTR/RTS, obtuvieron el arranque completo.

### 3.5 Controladores USB-UART

| Driver | Proveedor | Uso |
|---|---|---|
| `ch341ser.inf` (oem66) | WCH | CH340/CH341 |
| `ch343ser.inf` (oem67) | WCH | CH343 |
| `ftdibus.inf` / `ftdiport.inf` (oem106/107) | FTDI | FT232/FT231 |
| CP210x | Silicon Labs | **No instalado**; no se necesita con el adaptador actual |

---

## 4. Software y herramientas

### 4.1 Disponibles

| Herramienta | Versión | Ruta |
|---|---|---|
| PowerShell | 7.6.3 (Core) | — |
| Python | 3.14.0 | `C:\Python314\python.exe` |
| pip | 25.2 | `C:\Python314\Scripts\pip.exe` |
| Git | 2.56.0.windows.4 | `D:\Program Files\Git\cmd\git.exe` |
| VS Code | 1.145.2 | `...\Microsoft VS Code\bin\code.cmd` |
| Node.js | v24.11.1 | `D:\Program Files\nodejs\node.exe` |
| npm | 11.6.2 | `D:\Program Files\nodejs\npm.ps1` |
| Chocolatey | 2.5.1 | `C:\ProgramData\chocolatey\bin\choco.exe` |
| **esptool** | **5.6.0** | `.venv\Scripts\python.exe -m esptool` |
| **venv del proyecto** | Python 3.14 | `.venv\` (creado) |

### 4.2 Faltantes / pendientes

| Herramienta | Impacto | Plan |
|---|---|---|
| `arduino-cli` | No se puede compilar/cargar desde CLI | Instalar portátil en `tools/arduino-cli/` |
| PlatformIO | Alternativa | **No instalar** salvo necesidad (D-002) |
| `ffmpeg` | Evidencia de vídeo | Opcional |
| `winget` | Gestor | No disponible; se usa choco o descarga directa |

### 4.3 Toolchain ESP32 presente

| Elemento | Valor |
|---|---|
| `%LOCALAPPDATA%\Arduino15` | Existe |
| Núcleo ESP32 | **3.3.12** |
| URL de paquetes | `https://espressif.github.io/arduino-esp32/package_esp32_index.json` |
| IDE Arduino | No instalado |
| Extensiones VS Code | Python, Pylance, PowerShell, Jupyter, Remote; **sin Arduino/PlatformIO** |

### 4.4 Python

| Paquete | Global | `.venv` |
|---|---|---|
| opencv-contrib-python | 5.0.0.93 (`cv2.face` ✅) | pendiente de instalar |
| opencv-python | 4.13.0.92 (conflicto) | **no se instalará** |
| numpy | 2.4.2 | pendiente |
| pyserial | 3.5 | pendiente |
| fastapi / uvicorn | 0.129.1 / 0.41.0 | pendiente |
| requests | 2.32.5 | pendiente |
| pytest | 9.0.3 | pendiente |
| esptool | — | **5.6.0** ✅ |

> El venv se creó solo con `esptool` para la identificación. El resto de dependencias se instala en la fase 5.

### 4.5 Red

| Interfaz | Estado | IPv4 |
|---|---|---|
| Ethernet (Intel I219-V) | Up, 1 Gbps | `192.168.1.36/24` |
| Wi-Fi | Sin conexión (APIPA) | `169.254.149.215` |

La ESP32 se conectará por Wi-Fi 2.4 GHz al router; el PC está en la misma LAN por Ethernet. Falta confirmar subred y aislamiento de clientes.

---

## 5. Diagnóstico de capacidad

| Aspecto | Evaluación |
|---|---|
| Visión artificial | ✅ CPU suficiente; OpenCV 5 con `cv2.face` |
| Almacenamiento | ✅ 43 GB libres en D: |
| Red | ✅ Ethernet 1 Gbps |
| Firmware | ⚠️ Core ESP32 presente; `arduino-cli` ausente |
| Hardware | ⚠️ ESP32 OK; **cámara con fallo** |
| Guía docente | ❌ No localizada |

---

## 6. Riesgos (resumen)

| ID | Riesgo | Exposición | Estado |
|---|---|---|---|
| R-17 | Cámara no inicializa (`0x20004`) | 20 | **Bloqueante** |
| R-01 | Guía docente ausente | 16 | Activo |
| R-05 | Alimentación insuficiente | 12 | Latente |
| R-04 | Modelo de placa distinto | 8 | Latente |
| R-08 | Precisión LBPH | 12 | Latente |
| R-02/R-03 | Sin ESP32 / adaptador incompatible | 1 | **Cerrados** |

Detalle en `spec/RISKS.md`.

---

## 7. Plan de instalación (sin cambios globales)

| Paso | Acción | Admin | Impacto |
|---|---|---|---|
| 1 | `.venv` + `requirements.txt` | No | Local |
| 2 | `arduino-cli` portátil en `tools/` | No | Local |
| 3 | Reutilizar core ESP32 3.3.12 | No | Ninguno |
| 4 | Driver CP210x | Solo si se usa otro adaptador | Cambio de driver |
| 5 | Regla de firewall puerto 8000 | Opcional | Acceso LAN a la UI |

---

## 8. Decisiones pendientes del usuario

1. **¿Dónde está la guía docente** y cuáles son los entregables exactos?
2. **Fotografías de las dos placas** (frontal/trasera) para confirmar el modelo.
3. **¿La cinta de la cámara está bien conectada?** ¿Hay repuesto de cámara/cinta?
4. **¿Hay servo, LEDs externos, protoboard, fuente de 5 V?**
5. **SSID Wi-Fi 2.4 GHz** para la ESP32 y confirmación de que el PC y la placa quedan en la misma subred.
6. **¿Se autoriza flashear** el firmware del proyecto (tras respaldar la flash) para diagnosticar la cámara?

---

## 9. Próximos comandos

```powershell
# 1) Confirmar que NO existe un respaldo completo todavía
Get-ChildItem .\evidence\firmware\original_flash_backup_2026-11-07.bin

# 2) Revisar el arranque actual
Get-Content .\evidence\firmware\COM11_boot_full_2026-11-07.log

# 3) Preflight
.\scripts\run_preflight.ps1
```

Después de revisar la cinta FFC y volver a alimentar:

```powershell
python -c "import serial,time; s=serial.Serial('COM11',115200,timeout=0.3); s.dtr=False; s.rts=True; time.sleep(0.15); s.rts=False; time.sleep(0.1); print(s.read(4000).decode('utf-8','replace')); s.close()"
```

---

## 10. Evidencias

| Archivo | Contenido |
|---|---|
| `evidence/environment/00_system.txt` | SO, CPU, RAM, PowerShell |
| `evidence/environment/01_tools.txt` | Herramientas y rutas |
| `evidence/environment/02_serial_ports.txt` | SERIALCOMM y PnP |
| `evidence/environment/03_usb_devices.txt` | USB presentes |
| `evidence/environment/04_serial_drivers.txt` | Drivers serie |
| `evidence/environment/05_arduino_toolchain.txt` | Arduino15 / core ESP32 |
| `evidence/environment/06_python_env.txt` | Paquetes Python |
| `evidence/environment/07_network.txt` | Red |
| `evidence/environment/08_disks.txt` | Discos |
| `evidence/environment/09_summary.*` | Resumen |
| `evidence/environment/10_port_detection.*` | COM11 = FTDI |
| `evidence/environment/11_preflight.txt` | Preflight |
| `evidence/firmware/COM11_boot_full_2026-11-07.log` | Arranque completo |
| `evidence/firmware/esptool_chipid_2026-11-07.log` | Chip y MAC |
| `evidence/firmware/esptool_flashid_2026-11-07.log` | Flash 4 MB |
| `evidence/firmware/esptool_readflash_*.log` | Intentos de respaldo (fallidos por límite de lectura) |
| `evidence/firmware/chunk_5A000.bin` | Prueba de lectura estable de 64 KB |
| `evidence/environment/pdf_pages/` | Render del PDF de Tao et al. |

**Conclusión:** fase 0–1 cerrada con evidencia. El bloqueo técnico ya no es “no hay placa”, sino **la cámara no inicializa**. Se requiere la información pendiente (§8) y autorización para continuar con la implementación y, cuando corresponda, el flasheo.
