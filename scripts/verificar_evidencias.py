"""Verifica las imagenes generadas y captura el estado real de la placa.

Reintenta la lectura de /api/status porque la placa se reinicia: se insiste
hasta obtener una respuesta valida o agotar el plazo.
"""
import glob
import json
import os
import socket
import time
from pathlib import Path

import cv2

RAIZ = Path(__file__).resolve().parents[1]
CARPETA = RAIZ / "evidence" / "entrega_final"

print("=" * 74)
print(" VERIFICACION DE IMAGENES")
print("=" * 74)
for p in sorted(CARPETA.glob("*.png")):
    img = cv2.imread(str(p))
    if img is None:
        print(f"  {p.name:<30} NO SE PUDO LEER")
        continue
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(g, 50, 150)
    estado = "OK" if img.std() > 10 else "SOSPECHOSA"
    print(f"  {p.name:<30} {img.shape[1]}x{img.shape[0]}  "
          f"std={img.std():5.1f}  bordes={e.mean():5.2f}  {estado}")

print()
print("=" * 74)
print(" ESTADO REAL DE LA PLACA (reintentos)")
print("=" * 74)


def leer_placa(timeout=8):
    s = socket.create_connection(("192.168.1.94", 80), timeout=5)
    s.settimeout(timeout)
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
    i = b.find(b"\r\n\r\n")
    if i <= 0:
        raise ValueError("sin cuerpo")
    return json.loads(b[i + 4:].decode("utf-8", "replace"))


datos = None
for intento in range(1, 9):
    try:
        t0 = time.time()
        d = leer_placa()
        dt = (time.time() - t0) * 1000
        cam = (d.get("camera") or {}).get("initialized")
        up = int(d.get("uptime_ms", 0) / 1000)
        print(f"  intento {intento}: OK  uptime={up}s  cam_init={cam}  "
              f"led={d.get('led')}  ({dt:.0f} ms)")
        datos = d
        break
    except Exception as e:
        print(f"  intento {intento}: {type(e).__name__}")
        time.sleep(4)

if datos:
    print()
    print("  Lectura valida obtenida para el documento:")
    print(f"    firmware : {datos.get('firmware')}")
    print(f"    uptime   : {int(datos.get('uptime_ms', 0) / 1000)} s")
    print(f"    camara   : {(datos.get('camera') or {}).get('initialized')}")
    print(f"    sensor   : {(datos.get('camera') or {}).get('sensor_pid')}")
    print(f"    led      : {datos.get('led')}")
    print(f"    heap     : {datos.get('heap_free')}")
    (CARPETA / "estado_placa_ultimo.json").write_text(
        json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"    guardado en: {CARPETA / 'estado_placa_ultimo.json'}")
else:
    print()
    print("  La placa no respondio en ningún intento: se documenta como")
    print("  'sin respuesta en el momento de la captura'.")
