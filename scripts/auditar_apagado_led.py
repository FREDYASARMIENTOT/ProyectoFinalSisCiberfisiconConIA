"""Auditoria del recorrido APAGAR + prueba controlada (1 orden, 1 lectura).

NO abre COM11, NO reinicia la placa, NO usa DTR/RTS.
"""
import json
import socket
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

IP = "192.168.1.94"
TOKEN = None
from src.web.secrets_local import device_token  # noqa: E402
TOKEN = device_token()

print("=" * 72)
print(" AUDITORIA 1 — Que envia el boton segun la logica ACTUAL")
print("=" * 72)
print(" Logica real en app.py L853:  const orden = !_ledOn;")
print(" El boton NO usa la etiqueta visible: usa la variable _ledOn.")
print()
print(f"  {'_ledOn':<8} {'boton muestra':<18} {'envia':<10} efecto")
for led_on, etiq in [(False, "LED: ENCENDIDO"), (True, "LED: ENCENDIDO"),
                     (False, "LED: APAGADO"), (True, "LED: APAGADO")]:
    env = not led_on
    efecto = "ENCENDER" if env else "apagar"
    marca = "   <-- CASO REPORTADO" if (led_on is False and "ENCENDIDO" in etiq) else ""
    print(f"  {str(led_on):<8} {etiq:<18} on={str(env):<7} {efecto}{marca}")
print()
print("  CONCLUSION: con _ledOn=false y el boton mostrando ENCENDIDO,")
print("  el clic envia on=true -> ENCIENDE. El boton parece apagar y enciende.")


def raw_get(path, timeout=15.0):
    """GET crudo con Connection: close (el HTTPD es mono-tarea)."""
    s = socket.create_connection((IP, 80), timeout=6.0)
    s.settimeout(timeout)
    s.sendall(f"GET {path} HTTP/1.0\r\nHost: {IP}\r\n"
              f"Connection: close\r\n\r\n".encode())
    buf = b""
    try:
        while True:
            ch = s.recv(4096)
            if not ch:
                break
            buf += ch
    except Exception:
        pass
    s.close()
    return buf


def raw_get_auth(path, timeout=15.0):
    s = socket.create_connection((IP, 80), timeout=6.0)
    s.settimeout(timeout)
    s.sendall(f"GET {path} HTTP/1.0\r\nHost: {IP}\r\n"
              f"Authorization: Bearer {TOKEN}\r\n"
              f"Connection: close\r\n\r\n".encode())
    buf = b""
    try:
        while True:
            ch = s.recv(4096)
            if not ch:
                break
            buf += ch
    except Exception:
        pass
    s.close()
    return buf


def cuerpo(raw):
    i = raw.find(b"\r\n\r\n")
    return (raw[:i].decode("latin1"), raw[i + 4:].decode("utf-8", "replace")) if i > 0 else ("", "")


print()
print("=" * 72)
print(" AUDITORIA 2 — Estado ANTES (una sola lectura)")
print("=" * 72)
raw = raw_get("/api/status")
cab, body = cuerpo(raw)
print(f"  {cab.splitlines()[0] if cab else '(sin cabecera)'}")
if body:
    j = json.loads(body)
    led_antes = j.get("led")
    print(f"  led={led_antes}  camera.initialized={(j.get('camera') or {}).get('initialized')}"
          f"  uptime={int(j.get('uptime_ms', 0) / 1000)}s")
else:
    led_antes = None
    print("  (0 bytes: la placa no respondio)")

print()
print("=" * 72)
print(" AUDITORIA 3 — PRUEBA CONTROLADA: UNA orden led=0")
print("=" * 72)
url = "/api/control?led=0"
t0 = time.time()
raw = raw_get_auth(url)
ms = (time.time() - t0) * 1000
cab, body = cuerpo(raw)
print(f"  GET {url}")
print(f"  cabecera : {cab.splitlines()[0] if cab else '(vacia)'}")
print(f"  tiempo   : {ms:.0f} ms")
print(f"  JSON     : {body}")
try:
    r = json.loads(body)
    accepted = r.get("accepted")
    applied = (r.get("applied") or {}).get("led")
    print()
    print(f"  accepted   = {accepted}")
    print(f"  applied.led= {applied}")
except Exception as e:
    accepted = applied = None
    print(f"  no se pudo interpretar el JSON: {e}")

print()
print("=" * 72)
print(" AUDITORIA 4 — Estado DESPUES (una sola lectura)")
print("=" * 72)
time.sleep(0.5)
raw = raw_get("/api/status")
cab, body = cuerpo(raw)
led_despues = None
if body:
    j = json.loads(body)
    led_despues = j.get("led")
    print(f"  led={led_despues}  uptime={int(j.get('uptime_ms', 0) / 1000)}s")
else:
    print("  (0 bytes)")

print()
print("=" * 72)
print(" INTERPRETACION OBLIGATORIA")
print("=" * 72)
if accepted is False:
    esc = "A — la orden fue RECHAZADA (accepted=false). Revisar token/endpoint."
elif accepted is True and applied is True:
    esc = "B — la placa NO aplico el apagado (applied.led=true)."
elif applied is False and led_despues is True:
    esc = "C — INCONSISTENCIA: applied.led=false pero /api/status dice led=true."
elif applied is False and led_despues is False:
    esc = ("D — firmware y estado coherentes en APAGADO. Si el flash blanco SIGUE "
           "encendido, el problema es FISICO/ELECTRICO (GPIO4, polaridad, carga "
           "externa), NO de software.")
else:
    esc = f"Indeterminado (accepted={accepted}, applied={applied}, status={led_despues})"
print(f"  ESCENARIO: {esc}")
print()
print(f"  Resumen: antes={led_antes} | applied={applied} | despues={led_despues}")