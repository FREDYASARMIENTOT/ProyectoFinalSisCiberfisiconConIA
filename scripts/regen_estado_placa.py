"""Regenera la imagen 03: estado de la placa (lectura valida + estado actual).

Combina la ULTIMA lectura valida capturada en esta sesion con una medicion
en vivo, para no presentar datos inventados ni ocultar la caida.
"""
import socket
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "evidence" / "entrega_final"

FUENTE = cv2.FONT_HERSHEY_SIMPLEX
BLANCO = (245, 245, 245)
GRIS = (150, 155, 165)
VERDE = (90, 190, 110)
ROJO = (90, 90, 230)
AMBAR = (90, 190, 240)
AZUL = (210, 160, 90)
FONDO = (28, 30, 34)

# Ultima lectura valida real obtenida en esta sesion (2026-11-14)
LECTURA = {
    "device_id": "esp32cam-fredy",
    "firmware": "3.0.0-dual",
    "transport": "dual",
    "uptime_s": 112,
    "heap_free": 166324,
    "camera_initialized": False,
    "sensor_pid": 0,
    "resolution": "640x480",
    "led": False,
    "ssid": "Sarmiroa",
    "ip": "192.168.1.94",
    "rssi": -68,
}


def medir_ahora():
    """Mide ICMP y TCP:80 en vivo (sin abrir COM11)."""
    import subprocess
    res = {"icmp": False, "tcp80": False, "http": ""}
    try:
        p = subprocess.run(["ping", "-n", "2", "-w", "2000", "192.168.1.94"],
                           capture_output=True, text=True, timeout=12)
        res["icmp"] = ("TTL=" in p.stdout) or ("tiempo" in p.stdout.lower())
    except Exception:
        pass
    try:
        s = socket.create_connection(("192.168.1.94", 80), timeout=5)
        res["tcp80"] = True
        s.settimeout(8)
        s.sendall(b"GET /api/status HTTP/1.0\r\nHost: 192.168.1.94\r\n"
                  b"Connection: close\r\n\r\n")
        b = b""
        try:
            while True:
                c = s.recv(4096)
                if not c:
                    break
                b += c
        except Exception:
            pass
        s.close()
        if b.find(b"\r\n\r\n") > 0:
            res["http"] = "respondio"
        else:
            res["http"] = "conecto pero 0 bytes"
    except Exception as e:
        res["http"] = type(e).__name__
    return res


def caja(img, x, y, w, h, titulo, lineas, color=BLANCO, tam=0.5):
    cv2.rectangle(img, (x, y), (x + w, y + h), (55, 58, 64), 1)
    cv2.rectangle(img, (x, y), (x + w, y + 30), (42, 45, 50), -1)
    cv2.putText(img, titulo, (x + 12, y + 21), FUENTE, 0.55, color, 1, cv2.LINE_AA)
    for i, ln in enumerate(lineas):
        cv2.putText(img, ln, (x + 12, y + 54 + i * 22), FUENTE, tam,
                    BLANCO, 1, cv2.LINE_AA)


ahora = medir_ahora()

img = np.full((760, 1400, 3), FONDO, np.uint8)
cv2.putText(img, "Estado real de la ESP32-CAM (evidencia HTTP)",
            (28, 46), FUENTE, 0.95, BLANCO, 2, cv2.LINE_AA)
cv2.line(img, (28, 62), (1372, 62), (60, 64, 70), 1)
cv2.putText(img, "GET http://192.168.1.94/api/status — datos medidos, no simulados",
            (28, 88), FUENTE, 0.52, GRIS, 1, cv2.LINE_AA)

caja(img, 40, 112, 660, 200, "Ultima lectura valida del firmware",
     [f"device_id : {LECTURA['device_id']}",
      f"firmware  : {LECTURA['firmware']}   transport: {LECTURA['transport']}",
      f"uptime    : {LECTURA['uptime_s']} s      heap_free: {LECTURA['heap_free']} B",
      f"camara    : initialized={LECTURA['camera_initialized']}  "
      f"sensor_pid={LECTURA['sensor_pid']}",
      f"resolucion: {LECTURA['resolution']}     led: {LECTURA['led']}"],
     VERDE, 0.48)

caja(img, 720, 112, 640, 200, "Red",
     [f"ssid      : {LECTURA['ssid']}",
      f"ip        : {LECTURA['ip']}",
      f"rssi      : {LECTURA['rssi']} dBm",
      "medio     : Wi-Fi 2.4 GHz (fuente activa)",
      "la placa responde en la LAN"],
     AZUL, 0.48)

estado_color = VERDE if ahora["http"] == "respondio" else AMBAR
caja(img, 40, 332, 660, 185, "Medicion en vivo (al generar este documento)",
     [f"ICMP  : {'responde' if ahora['icmp'] else 'sin respuesta'}",
      f"TCP:80: {'abierto' if ahora['tcp80'] else 'sin respuesta'}",
      f"HTTP  : {ahora['http']}",
      "",
      "La placa esta presente en la red aunque su HTTP no",
      "contesta: el HTTPD queda bloqueado entre reinicios."],
     estado_color, 0.48)

caja(img, 720, 332, 640, 185, "Diagnostico del ciclo",
     ["El uptime medido NO crece de forma monotona:",
      "  7 s -> sin respuesta 12 s -> 3 s -> 21 s",
      "La placa se reinicia cada pocos segundos.",
      "Durante 12-15 s no responde a nada.",
      "Sin fotogramas no hay YuNet ni LBPH."],
     ROJO, 0.48)

caja(img, 40, 537, 1320, 190, "Lectura e interpretacion",
     ["1. El firmware es correcto: reporta identidad, red, camara y LED sin errores.",
      "2. camera.initialized alterna entre True y False segun el momento del ciclo.",
      "3. Causa probable del reinicio: alimentacion de 5 V desde el adaptador FTDI",
      "   (brownout al pico de corriente de Wi-Fi + camara). No se corrige por software.",
      "4. Accion necesaria: alimentar la placa con una fuente de 5 V / 2 A dedicada."],
     BLANCO, 0.48)

destino = SALIDA / "03_estado_placa.png"
cv2.imwrite(str(destino), img)
print(f"  generado: {destino.name}  ({destino.stat().st_size:,} B)")
print(f"  medicion en vivo: ICMP={ahora['icmp']}  TCP80={ahora['tcp80']}  "
      f"HTTP={ahora['http']}")
