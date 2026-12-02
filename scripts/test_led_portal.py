"""Prueba del endpoint /api/led del PORTAL (el que pulsa el boton).

Usa HTTP contra 127.0.0.1:8000. NO abre COM11 ni reinicia la placa.
"""
import json
import sys
import urllib.request
from pathlib import Path

PORTAL = "http://127.0.0.1:8000"
fallos = []


def check(nombre, cond, detalle=""):
    print(f"  [{'OK ' if cond else 'FALLA'}] {nombre}"
          + (f" — {detalle}" if detalle else ""))
    if not cond:
        fallos.append(nombre)


def post_led(on):
    req = urllib.request.Request(
        PORTAL + "/api/led", method="POST",
        data=json.dumps({"on": on}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, json.loads(r.read().decode())


def get_led():
    with urllib.request.urlopen(PORTAL + "/api/led", timeout=15) as r:
        return json.loads(r.read().decode())


print("=" * 70)
print(" BOTON LED DEL PORTAL — flujo completo")
print("=" * 70)
print(" Flujo: boton -> JS -> POST /api/led -> /api/control?led= -> GPIO4")
print()

print("1) APAGAR (lo que hace el boton cuando cree que esta encendido)")
code, j = post_led(False)
print(f"   HTTP {code} -> {json.dumps(j, ensure_ascii=False)}")
check("HTTP 200", code == 200)
check("ok=True", j.get("ok") is True)
check("led=False confirmado por la placa", j.get("led") is False)
check("verificado=True", j.get("verificado") is True, str(j.get("verificado")))
check("informa la IP usada", j.get("ip") == "192.168.1.94", str(j.get("ip")))

print()
print("2) ENCENDER (orden explicita del usuario)")
code, j = post_led(True)
print(f"   HTTP {code} -> {json.dumps(j, ensure_ascii=False)}")
check("HTTP 200", code == 200)
check("ok=True", j.get("ok") is True)
check("led=True confirmado", j.get("led") is True)
check("verificado=True", j.get("verificado") is True)

print()
print("3) APAGAR de nuevo (dejar el flash apagado)")
code, j = post_led(False)
print(f"   HTTP {code} -> {json.dumps(j, ensure_ascii=False)}")
check("flash queda apagado y confirmado",
      j.get("ok") and j.get("led") is False and j.get("verificado") is True)

print()
print("4) GET /api/led refleja el estado real de la placa")
g = get_led()
print(f"   {json.dumps(g, ensure_ascii=False)}")
check("led=False", g.get("led") is False)
check("verificado=True", g.get("verificado") is True)

print()
print("5) Peticion mal formada se rechaza")
try:
    req = urllib.request.Request(
        PORTAL + "/api/led", method="POST", data=b"{}",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        check("deberia haber dado 400", False, f"devolvio {r.status}")
except urllib.error.HTTPError as e:
    check("HTTP 400 al faltar 'on'", e.code == 400, str(e.code))

print()
print("=" * 70)
if fallos:
    print(f" RESULTADO: {len(fallos)} FALLO(S)")
    for f in fallos:
        print(f"   - {f}")
    sys.exit(1)
print(" RESULTADO: FLUJO COMPLETO DEL BOTON SUPERADO")
print("=" * 70)