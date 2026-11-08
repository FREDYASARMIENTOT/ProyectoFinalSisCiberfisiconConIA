# ARDUINO IDE AUDIT — 2026-11-07 22:10

| Campo | Valor |
|---|---|
| Proyecto | Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM |
| Alcance | Inspección **documental** de Arduino IDE; sin abrir Monitor Serie, sin Subir, sin Quemar Bootloader |
| Estado | IDE localizada · perfil ESP32 Dev Module disponible · **preferencias guardadas: nano / COM9** |

---

## 1. Instalación encontrada

| Dato | Valor |
|---|---|
| Paquete | `ArduinoLLC.ArduinoIDE` |
| Versión del paquete | **1.8.57.0** (Microsoft Store) |
| IDE | **1.8.19** (clave `last.ide.1.8.19.daterun` en preferences) |
| Instalación | `C:\Program Files\WindowsApps\ArduinoLLC.ArduinoIDE_1.8.57.0_x86__mdqgnx93n4wtt` |
| Carpeta de datos | `D:\OneDrive - Universidad del rosario\Documentos\ArduinoData` |
| Sketchbook | `D:\OneDrive - Universidad del rosario\Documentos\Arduino` |

> La búsqueda inicial no encontró `arduino.exe` porque está dentro de `WindowsApps` (ruta protegida). La IDE **sí está instalada**.

## 2. Configuración guardada (`preferences.txt`)

| Clave | Valor | Interpretación |
|---|---|---|
| `board` | **`nano`** | La última placa guardada es **Arduino Nano**, no ESP32 |
| `custom_cpu` | `nano_atmega328` | Procesador de Nano |
| `serial.port` | **`COM9`** | El puerto guardado **no es COM11** |
| `serial.debug_rate` | `9600` | Monitor Serie a 9600 |
| `sketchbook.path` | `...\Documentos\Arduino` | Carpeta de sketches |
| `last.sketch0.path` | `...\monitoreo_temperatura_sleep_nano\...ino` | Último sketch abierto: el proyecto de Nano |
| `programmer` | `arduino:avrispmkii` | Programador AVR, no ESP32 |
| `upload.verify` | `true` | Verifica después de subir |

**Discrepancia importante:** el usuario indica que el perfil seleccionado es *ESP32 Dev Module*, pero el archivo guarda `board=nano` y `serial.port=COM9`. Si la IDE está abierta con ESP32 Dev Module/COM11, el cambio **no se ha guardado** o corresponde a otra sesión. Debe verificarse en `Herramientas > Placa` y `Herramientas > Puerto` antes de compilar.

## 3. Core ESP32

| Ubicación | Versión |
|---|---|
| `D:\...\Documentos\ArduinoData\packages\esp32\hardware\esp32\3.3.12` | **3.3.12** |
| `C:\Users\fredya.sarmiento\AppData\Local\Arduino15\packages\esp32\hardware\esp32\3.3.12` | **3.3.12** |

Ambas instalaciones existen; la IDE usa `ArduinoData`, el CLI usa `Arduino15`.

## 4. Perfil ESP32 Dev Module

| Dato | Valor |
|---|---|
| Nombre | **ESP32 Dev Module** |
| FQBN | `esp32:esp32:esp32` |
| MCU | `esp32` |
| Flash por defecto | 4 MB |
| Flash freq por defecto | 40 MHz |
| Flash mode por defecto | DIO |
| Particiones por defecto | `default` (1.2 MB APP / 1.5 MB SPIFFS) |

### 4.1 Opciones disponibles

| Menú | Opciones relevantes |
|---|---|
| Flash Size | 2MB, **4MB (32Mb)**, 8MB, 16MB |
| Flash Mode | **DIO**, QIO |
| Flash Frequency | **40MHz**, 80MHz |
| PSRAM | **Enabled**, Disabled |
| Partition Scheme | Default 4MB, **Huge APP (3MB No OTA/1MB SPIFFS)**, Minimal, No OTA, etc. |
| Upload Speed | 115200, 230400, 256000, 460800, 512000, 921600 |
| CPU Frequency | 240MHz (WiFi/BT), 160, 80, 40… |
| Core Debug Level | None, Error, Warn, Info, Debug, Verbose |
| Erase Flash | **Disabled**, Enabled |

`huge_app.csv` (core 3.3.12):

```
nvs      0x9000   0x5000
otadata  0xE000   0x2000
app0     0x10000  0x300000   (3 MB)
spiffs   0x310000 0xE0000    (896 KB)
coredump 0x3F0000 0x10000
```

El firmware original arranca con `app0` de 3 MB y `spiffs` de 960 KB (0xF0000, sin coredump separado). **Huge APP** es el esquema más cercano; no es idéntico al original.

## 5. Configuración recomendada para COMPILAR (sin subir)

| Opción | Valor recomendado | Motivo |
|---|---|---|
| Placa | **ESP32 Dev Module** (`esp32:esp32:esp32`) | Modelo físico no confirmado; no usar `esp32cam` todavía |
| Flash Size | **4MB (32Mb)** | Confirmado por `esptool flash-id` |
| Flash Mode | **DIO** | Coincide con el arranque actual (`mode:DIO`) |
| Flash Frequency | **40MHz** | Coincide con el arranque actual |
| PSRAM | **Enabled** | `PSRAM OK` en el arranque |
| Partition Scheme | **Huge APP (3MB No OTA/1MB SPIFFS)** | La app original ocupa 3 MB; default 1.2 MB no la contendría |
| Upload Speed | **115200** | El FTDI falló a 460800; 115200 es más estable |
| CPU Frequency | **240MHz** | Coincide con el chip |
| Core Debug Level | **None** | Menos ruido |
| Erase Flash | **Disabled** | No borrar la flash |
| Puerto | **COM11** | Presente y estable; el guardado es COM9 |

### 5.1 Qué depende del modelo físico

| Opción | Depende de | Estado |
|---|---|---|
| Placa exacta (AI-Thinker vs Dev Module) | Fotos/silkscreen | **No confirmado** |
| Pines de cámara | Modelo de placa | **No confirmado** (el sketch usa mapa AI-Thinker como hipótesis) |
| PSRAM (tamaño) | Modelo/módulo | Presente; tamaño no medido |
| Partition Scheme | Layout que se quiera conservar | Huge APP es el más cercano al original |
| Velocidad de subida | Calidad del cable/FTDI | 115200 recomendado |

## 6. Sketchbook y “no confundir”

- `D:\...\Documentos\Arduino\monitoreo_temperatura_sleep_nano\` es un proyecto **Arduino Nano** (temperatura + sleep). **No es este proyecto**; no se ha abierto ni modificado.
- El sketch de diagnóstico del proyecto está en:
  `D:\Proyectos\ProyectoFinalSisCiberfisiconConIA\firmware\esp32cam_diag\esp32cam_diag.ino`
- Para compilarlo: abrir ese `.ino` y usar **Sketch > Verify/Compile** (Ctrl+R). **No** usar **Upload** (Ctrl+U).

## 7. Acciones no ejecutadas

- No se abrió el Monitor Serie.
- No se pulsó Subir ni Quemar Bootloader.
- No se ejecutó Erase Flash.
- No se abrió COM11 desde la IDE ni desde Python.
- No se reinició ni se desconectó la placa.
- No se tocó el sketch de Nano.

> La selección de placa/puerto, la edición de `preferences.txt` con respaldo y la compilación **sí se realizaron** en la sesión supervisada posterior; ver §9.

## 8. Conclusión

La IDE 1.8.19 está instalada y el perfil **ESP32 Dev Module** está disponible. La configuración quedó ajustada a **4 MB, DIO, 40 MHz, PSRAM Enabled, Huge APP, 115200 y COM11**, y el sketch de diagnóstico compiló correctamente. **No se subió nada a la placa.**

## 9. Sesión supervisada 22:05–22:13

| Hora | Acción | Resultado |
|---|---|---|
| 22:05 | Se abrió la IDE (paquete Store) y se inspeccionó | Ventana visible, perfil ESP32 Dev Module |
| 22:06 | Se abrió `firmware/esp32cam_diag/esp32cam_diag.ino` | Ventana `esp32cam_diag` |
| 22:07 | Se seleccionó **COM11** en `Herramientas > Puerto` | Barra inferior: `COM11` |
| 22:10 | Se respaldó `preferences.txt` y se ajustaron las opciones | `preferences.txt.bak_2026-11-07_2210` |
| 22:11 | Primer `Ctrl+R` | Compiló por error `sketch_nov07a` (ventana vacía) |
| 22:12 | Se cerró `sketch_nov07a` | Queda solo `esp32cam_diag` |
| 22:13 | Segundo `Ctrl+R` | **Compilado** correctamente |

### 9.1 Configuración final

`ESP32 Dev Module · 4 MB (32Mb) · DIO · 40 MHz · PSRAM Enabled · Huge APP (3MB No OTA/1MB SPIFFS) · 240 MHz · 115200 · COM11 · Erase: Disabled`

### 9.2 Resultado de compilación

```
Compilado
El Sketch usa 372749 bytes (11%) del espacio de almacenamiento de programa.
El máximo es 3145728 bytes.
Las variables Globales usan 34092 bytes (10%) de la memoria dinámica,
dejando 293588 bytes para las variables locales. El máximo es 327680 bytes.
```

### 9.3 Artefactos

| Archivo | Bytes | Ubicación |
|---|---|---|
| `esp32cam_diag.ino.bin` | 372 896 | `evidence/compilation/arduino_ide_build_2026-11-07/` |
| `esp32cam_diag.ino.bootloader.bin` | 23 520 | ídem |
| `esp32cam_diag.ino.partitions.bin` | 3 072 | ídem |
| `build.options.json` | 6 580 | ídem |
| SHA-256 del `.bin` | `8BF06B85996488607CDDB3F00AD3F899A8EA4B1BE5FD0E897F6595CCF9796126` | ídem |

Build temporal: `%LOCALAPPDATA%\Temp\arduino_build_134500` (el `.elf` y `.map` quedan allí, no en el repositorio).

### 9.4 Evidencia visual

| Captura | Contenido |
|---|---|
| `arduino_ide_before_2026-11-07.png` | Estado inicial de la IDE |
| `arduino_ide_diag_open_2026-11-07.png` | Sketch de diagnóstico abierto |
| `arduino_ide_tools_menu_2026-11-07.png` | Menú Herramientas y opciones |
| `arduino_ide_port_com11b_2026-11-07.png` | Puerto COM11 seleccionado |
| `arduino_ide_compile_success_2026-11-07.png` | “Compilado” + barra de configuración |

### 9.5 Nota importante

El primer `Ctrl+R` compiló `sketch_nov07a` porque había dos ventanas y el foco estaba en la otra. Se detectó por el nombre del binario (`sketch_nov07a.ino.bin` en `arduino_build_916913`). Se cerró esa ventana y el segundo intento compiló `esp32cam_diag.ino.bin` en `arduino_build_134500`. **Solo este último es válido.**
