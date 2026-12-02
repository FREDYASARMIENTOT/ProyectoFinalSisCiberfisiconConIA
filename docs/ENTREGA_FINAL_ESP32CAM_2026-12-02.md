# Documento final de entrega — ESP32-CAM + Inferencia Facial

**Proyecto:** Sistemas Ciberfísicos con IA
**Integrante:** Fredy Alejandro Sarmiento Torres
**Hardware:** ESP32-D0WD-V3 · sensor OV3660 · FTDI FT232R
**Firmware:** `esp32cam_dual` 3.0.0-dual
**Software:** Python 3 · FastAPI · OpenCV · YuNet · LBPH
**Fecha:** 2 de diciembre de 2026
**Repositorio:** <https://github.com/FREDYASARMIENTOT/ProyectoFinalSisCiberfisiconConIA>

> Versión para pantalla de este documento. La versión imprimible y firmable es
> [ENTREGA_FINAL_ESP32CAM_2026-12-02.docx](ENTREGA_FINAL_ESP32CAM_2026-12-02.docx).

![Figura 1. Arquitectura del sistema](../evidence/entrega_final/02_arquitectura.png)

*Figura 1. Arquitectura general: ESP32-CAM (OV3660) ↔ portal local FastAPI ↔ navegador.*

---

## Lecciones aprendidas y agradecimiento

Este proyecto cerró un recorrido que empezó lejos de mi zona de confort. Soy
psicólogo y también ingeniero informático; aun así, buena parte de los campos que
atraviesa la asignatura —la electrónica del sensor, el bus SCCB, la gestión de
energía de un microcontrolador, el despliegue de un portal local y los gemelos
digitales— quedaba fuera de lo que dominaba. Eso terminó siendo, precisamente, el
mayor valor del curso: me obligó a aprender con método y a aceptar que un problema
real no se resuelve desde una sola disciplina.

Algunas lecciones concretas que me llevo:

- **Un síntoma no es una causa.** El error `0x20002` parecía un fallo de
  firmware, pero la evidencia mostró que el mismo binario funcionaba a veces y
  fallaba otras. Aprendí a separar hechos de hipótesis antes de tocar una línea
  de código.
- **La instrumentación vale más que la intuición.** Medir el `uptime`, leer
  `/api/status`, contar fotogramas corruptos: cada dato cambió el diagnóstico.
  Sin esa trazabilidad habría seguido corrigiendo el lugar equivocado.
- **El software no puede compensar el hardware.** Los reinicios de la placa no se
  resolvían con código: eran *brownout* por alimentación insuficiente. Reconocer
  el límite de lo que uno controla también es ingeniería.
- **Diseñar para la honestidad.** El portal ahora distingue «sin imagen» de «sin
  rostro», y «no verificado» de «apagado». Un sistema que no inventa estados es
  más útil que uno que siempre responde algo.
- **La documentación es parte del producto.** La bitácora, los scripts de prueba
  y este documento no son un trámite: son lo que permite que otro —o yo mismo
  dentro de un mes— entienda qué se probó y qué no.

En el plano académico, la asignatura me mostró áreas del conocimiento que no había
explorado y me dejó un interés concreto: los **gemelos digitales** como puente
entre un sistema físico y su representación viva. Es una línea que pienso seguir
explorando por mi cuenta.

**Agradecimiento.** Gracias al profesor por la exigencia y por el rigor. Un curso
que no se conforma con que el prototipo «más o menos funcione» es el que deja
aprendizaje, y esa exigencia se nota en cada decisión de este documento. Agradezco
también la paciencia frente a un proyecto que, como todo sistema ciberfísico real,
se resistió más de lo previsto. La asignatura fue reveladora y me dejó, además de
conocimiento, ganas de seguir.

El resto del documento recoge el estado real del hardware, las correcciones
aplicadas al software, la compilación del firmware y las pruebas ejecutadas, con
su evidencia. Se distingue en todo momento entre lo verificado y lo pendiente: el
software es correcto y la limitación que persiste es eléctrica.

---

## 1. Estado del portal local

El portal es una aplicación FastAPI que sirve una única página y arranca siempre
en reposo. No abre la cámara, no inicia inferencia y no activa el flash hasta que
el usuario lo pide.

![Figura 2. Portal local en reposo](../evidence/entrega_final/01_portal_principal.png)

*Figura 2. Portal local en reposo (IDLE): ningún modo activo, sin captura y con el flash apagado.*

### Comportamiento verificado del arranque

| Elemento | Estado observado | Resultado |
|---|---|---|
| Estado del proceso | IDLE | Correcto |
| Modo activo | NINGUNO | Correcto |
| Inferencia facial | Detenida | Correcto |
| Inferencia emocional | Detenida | Correcto |
| Consumidor de cámara | Ninguno | Correcto |
| Flash GPIO4 | Sin orden de encendido | Correcto |
| Reintentos de cámara | 0 | Correcto |

---

## 2. Estado real de la ESP32-CAM

La placa responde por Wi-Fi y su firmware reporta identidad, red, cámara y LED.
La figura recoge la última lectura válida del firmware junto con una medición en
vivo del momento de generar este documento.

![Figura 3. Última lectura válida y medición en vivo](../evidence/entrega_final/03_estado_placa.png)

*Figura 3. Última lectura válida del firmware y medición en vivo (ICMP responde, HTTP no).*

### Datos del firmware

| Campo | Valor | Interpretación |
|---|---|---|
| `device_id` | `esp32cam-fredy` | Identidad del dispositivo |
| `firmware` | `3.0.0-dual` | Firmware dual (USB + Wi-Fi) |
| `transport` | `dual` | Dos vías disponibles |
| `wifi.ip` | `192.168.1.94` | Dirección en la LAN |
| `wifi.rssi` | −68 dBm | Señal aceptable |
| `camera.resolution` | `640x480` | VGA |
| `led` | `false` | Flash apagado según el firmware |

> El campo `camera.initialized` alterna entre `True` y `False` según el momento
> del ciclo de reinicio. No es un fallo del firmware: es consecuencia de que la
> placa se reinicia.

---

## 3. Diagnóstico del flash GPIO4

El usuario reportó que la luz blanca junto a la lente no se apagaba:
permanecía encendida unos segundos, se apagaba y volvía a encenderse. Se auditó
el recorrido completo de la orden de apagado.

![Figura 4. Recorrido de la orden y causa raíz](../evidence/entrega_final/06_diagnostico_flash.png)

*Figura 4. Recorrido de la orden de apagado, lectura posterior y causa raíz medida.*

### 3.1 La orden de apagado funciona

Captura real de la petición y su respuesta:

```http
GET /api/control?led=0     Authorization: Bearer <token>     Connection: close

HTTP/1.1 200 OK
{"accepted":true,"applied":{"led":false},"device_id":"esp32cam-fredy","ts":272}
```

La lectura posterior de `/api/status` devolvió `led=false`, igual que antes de la
orden. El firmware aplica y publica el apagado: el software es coherente
(escenario **D** del protocolo de auditoría).

### 3.2 Por qué la luz sigue encendida

El **bootloader del ESP32 enciende el flash GPIO4 al arrancar**; es
comportamiento del chip, no del sketch. El firmware lo apaga en cuanto toma el
control, pero cada reinicio lo vuelve a encender. La secuencia observada
—encendida unos segundos, apagada, encendida de nuevo— es exactamente el ciclo de
reinicio.

Medición del `uptime` en el tiempo:

```text
uptime=7 s  ->  sin respuesta (12 s)  ->  sin respuesta (15 s)
            ->  sin respuesta (15 s)  ->  uptime=3 s  ->  uptime=21 s
```

El `uptime` no crece de forma monótona: la placa se reinicia cada pocos segundos
y, durante 12 a 15 segundos, no responde a nada.

> **No es un GPIO4 dañado.** La luz blanca es el flash del bootloader
> repitiéndose en cada reinicio.

---

## 4. Inferencia facial y vista previa

Al activar la inferencia facial la vista previa seguía detenida. No es un fallo:
son tres acciones distintas.

![Figura 5. Los tres botones y su efecto](../evidence/entrega_final/07_vista_previa.png)

*Figura 5. Los tres botones y su efecto; corrección del estado seleccionado.*

| Acción del usuario | Endpoint | Qué ocurre |
|---|---|---|
| Seleccionar Inferencia facial | `POST /api/modo` | Se elige el modo. Panel: `SELECCIONADO (sin iniciar)` |
| Pulsar INICIAR | `POST /api/resume` | Arranca el hilo de captura e inferencia. Panel: `ACTIVA` |
| Pulsar Fotogramas | `GET /video` | Enciende la vista previa (independiente de la inferencia) |

### 4.1 Corrección aplicada

Antes, si el pipeline no estaba en marcha, el backend forzaba el modo a
`NINGUNO`: el usuario elegía «Inferencia facial» y el panel seguía diciendo
«Ninguno», como si su clic no hiciera nada. Ahora se distinguen tres estados
—`ACTIVA`, `SELECCIONADO (sin iniciar)` e `INACTIVA`— mediante el nuevo campo
`modo.ejecutando`.

### 4.2 Regla del veredicto

Sin fotograma válido el portal **nunca** afirma «sin rostro». Publica el motivo
real: «Esperando imagen de cámara», «Fotograma inválido» o «Cámara no
disponible».

---

## 5. Mapa de entrenamiento emocional

El sistema contempla un segundo modelo, independiente del reconocimiento
facial: el clasificador de emociones. El siguiente mapa de clases y métodos
documenta cómo se relacionan el firmware, el backend y el frontend para
capturar un dataset emocional, entrenarlo y cargarlo después.

![Figura 6. Mapa de clases y métodos del entrenamiento emocional](../evidence/entrega_final/08_mapa_entrenamiento_emocional.png)

*Figura 6. Mapa de clases y métodos del entrenamiento emocional: captura, dataset, entrenamiento y modelo.*

El mapa se organiza en **tres capas** y una columna de salidas:

| Capa | Responsabilidad | Elementos principales |
|---|---|---|
| **Firmware ESP32-CAM** | Capturar y entregar fotogramas. No entrena. | Sensor OV3660, captura JPEG, framebuffer, transporte USB/serie, GPIO4 para iluminación |
| **Backend Python/FastAPI** | Procesar, capturar, organizar y entrenar. | Endpoint de captura, `pipeline.ultimo_frame()`, `capturar_emociones.py`, validación del frame, dataset, `manifest.csv`, `lanzar_entrenamiento()`, `recargar_emociones()` |
| **Frontend web (HTML/JS)** | Interfaz de usuario y control del proceso. | Selección de emoción (+20), progreso de captura, vista previa, entrenar, recargar modelo |
| **Salidas** | Resultados del proceso. | JPEG por clase, `manifest.csv`, modelo en `modelos/emociones/`, métricas de entrenamiento |

> El mapa marca varios puntos como «por verificar en código fuente»: la ruta
> exacta del endpoint de captura y algunos nombres internos de métodos. Se
> presentan como **diseño documentado**, no como funcionalidad confirmada. El
> modelo emocional todavía **no está entrenado**: el sistema lo informa así y no
> simula resultados.

El mapa confirma dos decisiones de arquitectura del proyecto:

- **Separación de responsabilidades:** el firmware solo captura y entrega
  fotogramas; nunca entrena.
- **Independencia de modelos:** el modelo emocional es independiente y no altera
  el LBPH facial existente.

---

## 6. Compilación del firmware

El firmware se compiló con el toolchain real de Arduino instalado en el equipo.
No se reprodujo con un compilador genérico: se usó `xtensa-esp32-elf-g++` del
core ESP32 3.3.12, con las rutas y `defines` reales del SDK.

![Figura 6. Configuración y resultado de la compilación](../evidence/entrega_final/04_compilacion.png)

*Figura 7. Configuración y resultado de la compilación.*

| Métrica | Resultado |
|---|---|
| Compilador | `xtensa-esp32-elf-g++` (core ESP32 3.3.12) |
| Sketch | `firmware/esp32cam_dual/esp32cam_dual.ino` |
| Errores | **0** |
| Avisos | 28 (27 de `httpd_uri_t`, normales en ESP-IDF) |
| Flasheo | **NO realizado** (requiere autorización) |

> El script reproduce el comportamiento del IDE: inyecta `Arduino.h`, genera los
> prototipos automáticos que el IDE añade al concatenar los `.ino`, y respeta la
> configuración de placa y PSRAM.

---

## 7. Pruebas ejecutadas

Todas las pruebas se ejecutaron sin abrir el puerto serie, sin reiniciar la placa
y sin usar DTR/RTS. Son reproducibles con los scripts incluidos.

![Figura 7. Resumen de las pruebas](../evidence/entrega_final/05_pruebas.png)

*Figura 8. Resumen de las pruebas y su resultado.*

### 7.1 Scripts de prueba

| Script | Qué verifica |
|---|---|
| `test_aceptacion_demo.py` | Pruebas A–E: IDLE, modos, sin-rostro, sin resets |
| `test_led_boton.py` | Orden al hardware real y timeout → NO VERIFICADO |
| `test_led_portal.py` | Flujo completo del botón contra el portal |
| `test_seguridad_led.py` | Nada enciende el flash ni reinicia la placa |
| `trazabilidad_captura_facial.py` | Modo → INICIAR → vista previa → captura → placa |
| `detectar_reinicios.py` | Reinicios por `uptime` no monótono |
| `auditar_apagado_led.py` | Recorrido APAGAR y escenarios A–E |

### 7.2 Regresión

El modelo LBPH, el detector YuNet y el dataset facial **no se modificaron**. Git
no reporta cambios en esos archivos y las fechas de modificación siguen siendo
del 8 y 10 de noviembre.

---

## 8. Correcciones aplicadas

| Archivo | Líneas añadidas | Líneas quitadas |
|---|---|---|
| `src/web/app.py` | +485 | −62 |
| `src/web/pipeline.py` | +100 | −3 |
| `src/web/fuente_frames.py` | +65 | −5 |
| `src/web/network_state.py` | +32 | −1 |
| `firmware/esp32cam_dual/esp32cam_dual.ino` | +13 | −2 |
| `.gitignore` | +4 | — |

### 8.1 Detalle de las correcciones

| Área | Problema | Corrección |
|---|---|---|
| **Arranque** | El modo interno nacía como `INFERENCIA_FACIAL` y el panel mostraba inferencia activa desde el inicio | Modo inicial `NINGUNO`; el panel deriva del estado real |
| **Reinicios** | Se pulsaba RESET por DTR/RTS en cada reintento, incluso con fuente Wi-Fi | El reset solo ocurre si la fuente no es Wi-Fi |
| **Reintentos** | El lector de stream podía girar millones de veces por segundo | Tope de iteraciones, corte si el stream se cierra y espera de cortesía |
| **Veredicto** | El portal podía decir «sin rostro» sin fotograma | Estado de imagen explícito: `sin_imagen`, `frame_invalido`, `camara_no_disp` |
| **Botón LED** | La orden se derivaba de una variable interna, no de lo que el botón mostraba | La intención se decide por la etiqueta visible; el apagado nunca se convierte en encendido |
| **Estado del LED** | Se afirmaba «apagado» sin confirmación de la placa | Se relee `/api/status` y se muestra `NO VERIFICADO` si no se confirma |
| **HTTP a la placa** | El keep-alive contra un HTTPD mono-tarea perdía la confirmación | `Connection: close` explícito |
| **IP de la placa** | Con el pipeline en IDLE no se resolvía la IP y el botón fallaba | Resolución robusta: IP conocida, URL Wi-Fi o `--device-ip` |

---

## 9. Pendientes y causa raíz

### 9.1 Causa raíz del bloqueo

La ESP32-CAM se alimenta de los **5 V del adaptador FTDI**. Ese puerto no
sostiene el pico de corriente del Wi-Fi y la cámara, lo que provoca una caída de
tensión (*brownout*) y el reinicio de la placa. Es coherente con el heap estable,
con que `camera.initialized` alterne y con que la placa entregue un fotograma
bueno y luego se caiga.

| Escenario de alimentación | Resultado esperado |
|---|---|
| 5 V desde el FTDI (actual) | Reinicios por brownout; sin captura sostenida |
| Fuente de 5 V / 2 A dedicada | Uptime creciente; captura estable |
| Condensador de 470–1000 µF entre 5 V y GND | Amortigua el pico; reduce reinicios |

> **No existe corrección de software para un brownout.** El software ya hace todo
> lo que puede: apaga el flash, evita resets innecesarios y no satura la placa.

### 9.2 Qué queda pendiente de verificación física

- **Flash GPIO4:** la luz blanca junto a la lente no se apagó. El software hace
  todo lo posible, pero la placa se reinicia antes de que el apagado sea estable.
- **Captura de rostro:** no se ha confirmado visualmente, porque la placa no
  entrega fotogramas de forma sostenida.
- **Verificación definitiva:** no se ha verificado físicamente el apagado tras
  estabilizar la alimentación.

---

## 10. Cómo ejecutar y demostrar

### 10.1 Comando del portal

```powershell
.venv\Scripts\python.exe -m src.web.app --http-port 8000 --preferred wifi `
  --wifi-url http://192.168.1.94/mjpeg --wifi-ssid <SSID> --max-attempts 3
```

### 10.2 Comandos de prueba

```powershell
# Pruebas A-E de aceptacion (sin tocar la camara)
.venv\Scripts\python.exe scripts\test_aceptacion_demo.py

# Flujo del boton LED contra el portal
.venv\Scripts\python.exe scripts\test_led_portal.py

# Trazabilidad de la captura facial
.venv\Scripts\python.exe scripts\trazabilidad_captura_facial.py

# Deteccion de ciclos de reinicio
.venv\Scripts\python.exe scripts\detectar_reinicios.py

# Compilacion del firmware (no flashea)
.venv\Scripts\python.exe scripts\_compilar_firmware.py
```

### 10.3 Guion para la demostración

1. **Alimentar** la placa con una fuente de 5 V / 2 A dedicada. Es la condición
   previa: sin ella la captura no es estable.
2. **Abrir** una sola pestaña en `http://127.0.0.1:8000/`. El portal debe mostrar
   *EN ESPERA*, sin modo y con el flash apagado.
3. **Seleccionar** Inferencia facial. El panel mostrará `SELECCIONADO (sin iniciar)`.
4. **Pulsar** INICIAR. El modo pasa a `ACTIVA`.
5. **Pulsar** Fotogramas para encender la vista previa.
6. **Verificar** la imagen: si la placa entrega, se verá el rostro con el recuadro
   de YuNet y la distancia de LBPH. Si no, el portal dirá «Esperando imagen de cámara».
7. **Pulsar** DETENER: el sistema vuelve a IDLE y solicita el apagado del flash.

### 10.4 Clonar el proyecto desde GitHub

El repositorio es público y contiene el código, los scripts de prueba, la
evidencia y este documento.

```powershell
git clone https://github.com/FREDYASARMIENTOT/ProyectoFinalSisCiberfisiconConIA.git
cd ProyectoFinalSisCiberfisiconConIA
```

**Los secretos NO están en el repositorio:**

- `config/secrets.h` y `firmware/*/secrets.h` están excluidos por `.gitignore` y
  nunca se versionaron.
- Para ejecutar hay que copiar `config/secrets.example.h` a `config/secrets.h` y
  rellenar `WIFI_SSID`, `WIFI_PASSWORD` y `DEVICE_TOKEN`.
- El directorio `models/` contiene el detector YuNet; el modelo LBPH entrenado se
  genera con el flujo de entrenamiento facial.

---

## Anexo A. Evidencia y trazabilidad

| Documento / archivo | Contenido |
|---|---|
| [TRAZABILIDAD_CAPTURA_FACIAL.md](TRAZABILIDAD_CAPTURA_FACIAL.md) | Trazabilidad paso a paso (T0–T6) con evidencia |
| [CAMERA_ERROR_0x20002.md](CAMERA_ERROR_0x20002.md) | Diagnóstico causal del error de cámara y plan por etapas |
| [DISCREPANCIA_ENDPOINTS_FIRMWARE_SERVIDOR.md](DISCREPANCIA_ENDPOINTS_FIRMWARE_SERVIDOR.md) | Rutas reales del firmware frente a las del servidor |
| [`evidence/entrega_final/`](../evidence/entrega_final/) | Las ocho figuras de este documento |
| [`logs/camera/camera_activity.jsonl`](../logs/camera/camera_activity.jsonl) | Bitácora de actividad de la cámara |
| [Repositorio GitHub](https://github.com/FREDYASARMIENTOT/ProyectoFinalSisCiberfisiconConIA) | Código, evidencia y documento completos |

## Anexo B. Glosario técnico

| Término | Significado |
|---|---|
| **GPIO4** | Pin del ESP32 que controla el flash blanco; activo en LOW |
| **Brownout** | Caída de tensión que reinicia el microcontrolador |
| **SCCB / I2C** | Bus de control del sensor de cámara |
| **YuNet** | Detector de rostros basado en red neuronal |
| **LBPH** | Reconocimiento facial por patrones binarios locales |
| **IDLE** | Estado de reposo: sin captura ni inferencia |
| **Uptime** | Tiempo desde el último arranque; si baja, hubo reinicio |

---

*— Fin del documento —*
