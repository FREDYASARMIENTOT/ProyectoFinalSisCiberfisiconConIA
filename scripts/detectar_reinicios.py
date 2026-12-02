"""Mide el uptime de la placa varias veces para detectar ciclos de reinicio.

Solo HTTP GET. NO abre COM11, NO reinicia, NO usa DTR/RTS.
"""
import json
import socket
import time

IP = "192.168.1.94"


def get(path, timeout=12):
    s = socket.create_connection((IP, 80), timeout=6)
    s.settimeout(timeout)
    s.sendall(f"GET {path} HTTP/1.0\r\nHost: {IP}\r\n"
              f"Connection: close\r\n\r\n".encode())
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
    return b


print("=" * 70)
print(" DETECCION DE CICLOS DE REINICIO (uptime en el tiempo)")
print("=" * 70)
print(" Si el uptime NO crece de forma monotona, la placa se esta reiniciando.")
print()
prev = None
reinicios = 0
for i in range(6):
    t0 = time.time()
    raw = get("/api/status")
    dt = (time.time() - t0) * 1000
    sep = raw.find(b"\r\n\r\n")
    if sep > 0:
        try:
            d = json.loads(raw[sep + 4:].decode("utf-8", "replace"))
            up = int(d.get("uptime_ms", 0) / 1000)
            cam = (d.get("camera") or {}).get("initialized")
            led = d.get("led")
            heap = d.get("heap_free")
            marca = ""
            if prev is not None and up < prev:
                reinicios += 1
                marca = "  <-- REINICIO DETECTADO"
            print(f"  [{i+1}] uptime={up:>5}s  led={str(led):<5} "
                  f"cam_init={str(cam):<5} heap={heap}  ({dt:.0f} ms){marca}")
            prev = up
        except Exception as e:
            print(f"  [{i+1}] JSON invalido: {e}")
    else:
        print(f"  [{i+1}] sin respuesta ({len(raw)} B, {dt:.0f} ms)")
    time.sleep(5)

print()
print(f"  REINICIOS OBSERVADOS: {reinicios}")
print()
print("  NOTA: el flash GPIO4 se enciende durante el arranque del bootloader.")
print("  Si la placa se reinicia cada pocos segundos, la luz blanca parpadea")
print("  sola: encendida unos segundos, apagada, y otra vez encendida.")
print("  Eso NO es un GPIO4 danado: es el ciclo de reinicio.")