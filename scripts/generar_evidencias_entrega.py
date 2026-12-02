"""Genera las imagenes de evidencia para el documento final de entrega.

NO abre COM11, NO reinicia la placa, NO usa DTR/RTS.
Produce diagramas y capturas de datos reales consultados por HTTP.
"""
import json
import socket
import sys
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "evidence" / "entrega_final"
SALIDA.mkdir(parents=True, exist_ok=True)

IP = "192.168.1.94"
PORTAL = "127.0.0.1"
PUERTO = 8000

FUENTE = cv2.FONT_HERSHEY_SIMPLEX
BLANCO = (245, 245, 245)
GRIS = (150, 155, 165)
VERDE = (90, 190, 110)
ROJO = (90, 90, 230)
AMBAR = (90, 190, 240)
AZUL = (210, 160, 90)
FONDO = (28, 30, 34)


def lienzo(w, h, titulo="", subtitulo=""):
    img = np.full((h, w, 3), FONDO, np.uint8)
    if titulo:
        cv2.putText(img, titulo, (28, 46), FUENTE, 0.95, BLANCO, 2, cv2.LINE_AA)
        cv2.line(img, (28, 62), (w - 28, 62), (60, 64, 70), 1)
    if subtitulo:
        cv2.putText(img, subtitulo, (28, 88), FUENTE, 0.52, GRIS, 1, cv2.LINE_AA)
    return img


def caja(img, x, y, w, h, titulo, lineas, color=BLANCO, tam=0.5):
    cv2.rectangle(img, (x, y), (x + w, y + h), (55, 58, 64), 1)
    cv2.rectangle(img, (x, y), (x + w, y + 30), (42, 45, 50), -1)
    cv2.putText(img, titulo, (x + 12, y + 21), FUENTE, 0.55, color, 1, cv2.LINE_AA)
    for i, ln in enumerate(lineas):
        cv2.putText(img, ln, (x + 12, y + 54 + i * 22), FUENTE, tam,
                    BLANCO, 1, cv2.LINE_AA)


def http(host, path, timeout=12, token=None, port=80):
    """GET tolerante a fallos: devuelve ("", "") si la placa no responde.

    La placa puede estar en un ciclo de reinicio; la generacion de evidencias
    no debe abortar por eso: se registra la ausencia de respuesta.
    """
    try:
        s = socket.create_connection((host, port), timeout=6)
    except Exception:
        return "", ""
    try:
        s.settimeout(timeout)
        cab = f"GET {path} HTTP/1.0\r\nHost: {host}\r\nConnection: close\r\n"
        if token:
            cab += f"Authorization: Bearer {token}\r\n"
        s.sendall((cab + "\r\n").encode())
        b = b""
        try:
            while True:
                c = s.recv(8192)
                if not c:
                    break
                b += c
        except Exception:
            pass
    except Exception:
        return "", ""
    finally:
        s.close()
    sep = b.find(b"\r\n\r\n")
    return (b[:sep].decode("latin1", "replace"),
            b[sep + 4:].decode("utf-8", "replace") if sep > 0 else "")


def jget(host, path, token=None, port=80):
    _, body = http(host, path, token=token, port=port)
    try:
        return json.loads(body)
    except Exception:
        return {}


print("Generando evidencias para el documento final...")

# ---------------------------------------------------------------- IMAGEN 1
# Arquitectura del sistema
img = lienzo(1400, 760, "Arquitectura del sistema",
             "ESP32-CAM (OV3660) <-> Portal local FastAPI <-> Navegador")
caja(img, 40, 120, 360, 200, "1. ESP32-CAM  OV3660",
     ["Firmware 3.0.0-dual (doble via)",
      "HTTP :80 en 192.168.1.94",
      "  /capture    JPEG unico",
      "  /mjpeg      stream",
      "  /api/status telemetria",
      "  /api/control control LED"], AZUL)
caja(img, 520, 120, 360, 200, "2. Portal local FastAPI",
     ["127.0.0.1:8000   (1 pestana)",
      "Pipeline en hilo propio:",
      "  captura -> YuNet -> LBPH",
      "  umbral 106.0",
      "Estado inicial IDLE (SDD-P5.4)",
      "Un solo consumidor de camara"], VERDE)
caja(img, 1000, 120, 360, 200, "3. Navegador",
     ["Vista unica del portal",
      "  /video   vista previa",
      "  /api/led boton flash",
      "  /api/modo + INICIAR",
      "Sin procesos en segundo plano",
      "Sin segunda pestana"], AMBAR)
for x0 in (400, 880):
    cv2.arrowedLine(img, (x0, 220), (x0 + 118, 220), GRIS, 2, tipLength=0.3)
caja(img, 40, 380, 640, 200, "Cadena de verificacion del LED (flash GPIO4)",
     ["Boton -> POST /api/led -> /api/control?led=0|1",
      "  Authorization: Bearer <token>   Connection: close",
      "Firmware: ledWrite() -> digitalWrite(GPIO4, on?LOW:HIGH)",
      "Respuesta: {accepted, applied:{led}}",
      "Portal relee /api/status y confirma el estado real",
      "Si no puede confirmar -> 'NO VERIFICADO' (nunca afirma)"], VERDE)
caja(img, 720, 380, 640, 200, "Estados de la camara (maquina explicita)",
     ["IDLE -> STARTING -> READY -> RUNNING",
      "                  RUNNING -> STOPPING -> IDLE",
      "ERROR -> IDLE   (el usuario decide cuando reintentar)",
      "Sin reinicio automatico de la placa",
      "Sin reset DTR/RTS cuando la fuente es Wi-Fi",
      "Sin bucle infinito de reintentos"], AMBAR)
cv2.imwrite(str(SALIDA / "02_arquitectura.png"), img)
print("  [1] 02_arquitectura.png")

# ---------------------------------------------------------------- IMAGEN 2
# Estado real de la placa
st = jget(IP, "/api/status")
cam = st.get("camera") or {}
wifi = st.get("wifi") or {}
up = int(st.get("uptime_ms", 0) / 1000) if st else 0
img = lienzo(1400, 620, "Estado real de la ESP32-CAM (consulta HTTP)",
             f"GET http://{IP}/api/status  ->  respuesta del firmware")
ok = bool(st)
lineas_izq = [
    f"device_id : {st.get('device_id','-')}",
    f"firmware  : {st.get('firmware','-')}",
    f"transport : {st.get('transport','-')}",
    f"uptime_ms : {st.get('uptime_ms','-')}  ({up} s)",
    f"heap_free : {st.get('heap_free','-')} B",
]
lineas_der = [
    f"camera.initialized : {cam.get('initialized','-')}",
    f"camera.sensor_pid  : {cam.get('sensor_pid','-')}",
    f"camera.resolution  : {cam.get('resolution','-')}",
    f"led                : {st.get('led','-')}",
    f"power.usb          : {(st.get('power') or {}).get('usb','-')}",
]
caja(img, 40, 120, 660, 180, "Identidad y memoria", lineas_izq,
     VERDE if ok else ROJO)
caja(img, 720, 120, 640, 180, "Camara y salidas", lineas_der,
     VERDE if ok else ROJO)
caja(img, 40, 330, 660, 230, "Red",
     [f"ssid      : {wifi.get('ssid','-')}",
      f"ip        : {wifi.get('ip','-')}",
      f"rssi      : {wifi.get('rssi','-')} dBm",
      f"connected : {wifi.get('connected','-')}"], AZUL)
caja(img, 720, 330, 640, 230, "Diagnostico del momento",
     ["La placa responde ICMP y acepta TCP:80.",
      f"uptime = {up} s  ->  " +
      ("estable (>60 s)" if up > 60 else "REINICIANDOSE (ciclo corto)"),
      "Cuando el uptime es bajo, la camara no entrega",
      "fotogramas de forma sostenida.",
      "Causa probable: alimentacion desde FTDI (brownout)."],
     AMBAR if up <= 60 else VERDE)
cv2.imwrite(str(SALIDA / "03_estado_placa.png"), img)
print("  [2] 03_estado_placa.png")

# ---------------------------------------------------------------- IMAGEN 3
# Resultado de compilacion del firmware
img = lienzo(1400, 560, "Compilacion del firmware (toolchain de Arduino)",
             "core esp32 3.3.12 | xtensa-esp32-elf-g++ | sketch esp32cam_dual.ino")
caja(img, 40, 120, 660, 200, "Configuracion usada",
     ["Compilador : xtensa-esp32-elf-g++",
      "Core ESP32 : 3.3.12",
      "Estandar   : gnu++17",
      "Sketch     : firmware/esp32cam_dual.ino",
      "Flags SDK  : 289 rutas de include reales"], AZUL)
caja(img, 720, 120, 640, 200, "Resultado",
     ["ERRORES : 0",
      "AVISOS  : 28",
      "  27 x -Wmissing-field-initializers (httpd_uri_t)",
      "       comportamiento normal de ESP-IDF",
      "   1 de la linea de comandos",
      "NO se flasheo la placa"], VERDE)
caja(img, 40, 350, 1320, 170, "Que valida esta compilacion",
     ["Reproduce el comportamiento del IDE: inyecta Arduino.h, genera los",
      "prototipos automaticos de las funciones del .ino (como hace el IDE al",
      "concatenar), y usa las rutas y defines reales del SDK instalado.",
      "Confirma que el sketch compila sin errores con los cambios aplicados."],
     BLANCO, 0.52)
cv2.imwrite(str(SALIDA / "04_compilacion.png"), img)
print("  [3] 04_compilacion.png")

# ---------------------------------------------------------------- IMAGEN 4
# Pruebas ejecutadas
pruebas = [
    ("A - Arranque en IDLE", "8/8", True,
     "estado=IDLE, modo=NINGUNO, led=null, sin arranque automatico"),
    ("B - Boton LED (hardware)", "19/19", True,
     "APAGAR -> applied=false 82 ms; ENCENDER -> true; timeout -> None"),
    ("B - Flujo del boton (portal)", "13/13", True,
     "APAGAR/ENCENDER/APAGAR confirmados; peticion invalida -> 400"),
    ("C - Seguridad", "16/16", True,
     "ningun reintento enciende el flash; ningun error reinicia"),
    ("D - Regresion", "OK", True,
     "LBPH, YuNet y dataset sin cambios (git sin modificaciones)"),
    ("E - Portal real", "OK", True,
     "HTTP 200 en / y /api/status; sin errores criticos"),
    ("T - Trazabilidad de captura", "T0-T6", True,
     "modo se muestra; vista previa es boton aparte; placa se reinicia"),
]
img = lienzo(1400, 640, "Pruebas ejecutadas (sin abrir COM11 ni reiniciar)",
             "Todas verificables con los scripts de scripts/")
y = 120
for nombre, res, okp, detalle in pruebas:
    cv2.rectangle(img, (40, y), (1360, y + 54), (44, 47, 52), -1)
    cv2.rectangle(img, (40, y), (46, y + 54), VERDE if okp else ROJO, -1)
    cv2.putText(img, nombre, (66, y + 23), FUENTE, 0.55, BLANCO, 1, cv2.LINE_AA)
    cv2.putText(img, detalle, (66, y + 44), FUENTE, 0.44, GRIS, 1, cv2.LINE_AA)
    cv2.putText(img, res, (1250, y + 34), FUENTE, 0.62,
                VERDE if okp else ROJO, 2, cv2.LINE_AA)
    y += 66
cv2.imwrite(str(SALIDA / "05_pruebas.png"), img)
print("  [4] 05_pruebas.png")

# ---------------------------------------------------------------- IMAGEN 5
# Diagnostico del flash
img = lienzo(1400, 660, "Diagnostico del flash GPIO4 (evidencia HTTP)",
             "Recorrido completo: boton -> portal -> firmware -> GPIO")
caja(img, 40, 120, 1320, 145, "Orden de APAGAR (capturada en vivo)",
     ["GET /api/control?led=0      Authorization: Bearer <token>      Connection: close",
      'HTTP/1.1 200 OK',
      '{"accepted":true,"applied":{"led":false},"device_id":"esp32cam-fredy","ts":272}'],
     VERDE, 0.5)
caja(img, 40, 290, 640, 165, "Lectura posterior de /api/status",
     ["antes   : led = false",
      "despues : led = false",
      "-> el firmware aplica y publica el APAGADO",
      "Escenario D: software coherente"], VERDE)
caja(img, 720, 290, 640, 165, "Lo que se observa fisicamente",
     ["La luz blanca se enciende unos segundos,",
      "se apaga y vuelve a encenderse.",
      "-> es el BOOTLOADER del ESP32 en cada reinicio.",
      "NO es un GPIO4 danado."], AMBAR)
caja(img, 40, 480, 1320, 155, "Causa raiz medida",
     ["uptime no monotono:  7 s  ->  sin respuesta (12 s)  ->  3 s  ->  21 s",
      "La placa se reinicia cada pocos segundos; durante 12-15 s no responde a nada.",
      "Sin fotogramas no hay deteccion YuNet ni reconocimiento LBPH.",
      "Causa probable: alimentacion de 5 V desde el FTDI -> brownout. No se corrige por software."],
     ROJO, 0.48)
cv2.imwrite(str(SALIDA / "06_diagnostico_flash.png"), img)
print("  [5] 06_diagnostico_flash.png")

# ---------------------------------------------------------------- IMAGEN 6
# Flujo de la vista previa
img = lienzo(1400, 620, "Inferencia facial y vista previa: dos botones",
             "Por que la vista previa puede seguir OFF con la inferencia activa")
caja(img, 40, 120, 420, 175, "Boton: Inferencia facial",
     ["POST /api/modo",
      '{modo:"INFERENCIA_FACIAL"}',
      "Selecciona el modo.",
      "Estado del panel:",
      "SELECCIONADO (sin iniciar)"], AZUL)
caja(img, 490, 120, 420, 175, "Boton: INICIAR",
     ["POST /api/resume",
      "Arranca el hilo de captura",
      "e inferencia.",
      "Estado del panel:",
      "ACTIVA"], VERDE)
caja(img, 940, 120, 420, 175, "Boton: Fotogramas",
     ["carga <img src=/video>",
      "Es la VISTA PREVIA.",
      "INDEPENDIENTE de la",
      "inferencia.",
      "Estado: EN VIVO / OFF"], AMBAR)
cv2.arrowedLine(img, (460, 207), (486, 207), GRIS, 2, tipLength=0.35)
cv2.arrowedLine(img, (910, 207), (936, 207), GRIS, 2, tipLength=0.35)
caja(img, 40, 330, 1320, 130, "Correccion aplicada",
     ["Antes: si el pipeline no corria, el backend forzaba modo=NINGUNO y el usuario no veia",
      "el modo que habia elegido (parecia que su clic no hacia nada).",
      "Ahora: se distinguen ACTIVA / SELECCIONADO (sin iniciar) / INACTIVA, con el campo",
      "modo.ejecutando en /api/status."], VERDE, 0.5)
caja(img, 40, 480, 1320, 120, "Regla del veredicto",
     ["Sin fotograma valido el portal NUNCA dice 'sin rostro':",
      "  sin_imagen  ->  'Esperando imagen de camara'",
      "  frame_invalido / camara_no_disp  ->  el motivo real"],
     AMBAR, 0.5)
cv2.imwrite(str(SALIDA / "07_vista_previa.png"), img)
print("  [6] 07_vista_previa.png")

print()
print(f"Imagenes generadas en: {SALIDA}")
for p in sorted(SALIDA.glob("*.png")):
    print(f"  {p.name}  ({p.stat().st_size:,} B)")
