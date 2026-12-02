"""Prueba B — Boton LED: orden, endpoint, respuesta y NO VERIFICADO.

NO abre COM11, NO reinicia la placa. Solo usa HTTP GET/POST contra la placa
y contra el portal local.
"""
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

fallos = []


def check(nombre, cond, detalle=""):
    print(f"  [{'OK ' if cond else 'FALLA'}] {nombre}"
          + (f" — {detalle}" if detalle else ""))
    if not cond:
       fallos.append(nombre)


print("=" * 70)
print(" PRUEBA B — BOTON LED (flash GPIO4)")
print("=" * 70)

from src.web.network_state import esp32_led, esp32_status  # noqa: E402

IP = "192.168.1.94"

# ---------------------------------------------------------------- B1 orden
print()
print("B1) La orden llega a la placa y el firmware la confirma")
for pedir in (True, False):
    t0 = time.time()
    r = esp32_led(IP, pedir, timeout=8.0, retries=2)
    ms = (time.time() - t0) * 1000
    print(f"    pedir={str(pedir):<5} -> ok={str(r['ok']):<5} "
          f"led={str(r['led']):<5} {r['detail']} ({ms:.0f} ms)")
    check(f"orden {'ENCENDER' if pedir else 'APAGAR'} confirmada por la placa",
          r["ok"] and r["led"] == pedir, r["detail"])

# ------------------------------------------------------- B2 estado real
print()
print("B2) El estado se lee de la PLACA, no del estado interno")
st = esp32_status(IP, timeout=6.0)
check("la placa responde en /api/status", st.get("reachable") is True,
      st.get("detail", ""))
check("informa el campo led", st.get("led") in (True, False), str(st.get("led")))
check("tras APAGAR el estado es False", st.get("led") is False, str(st.get("led")))

# ------------------------------------------------- B3 timeout -> NO VERIF
print()
print("B3) Sin respuesta de la placa el portal NO afirma estado")
# IP inexistente: simula placa caida sin tocar la real.
r_malo = esp32_led("192.0.2.1", False, timeout=1.0, retries=1)
check("ok=False cuando no hay respuesta", r_malo["ok"] is False)
check("led=None (desconocido, no False)", r_malo["led"] is None,
      str(r_malo["led"]))
# Al APAGAR el mensaje indica que no se confirmo el apagado (accion segura
# que se reintenta); al ENCENDER indica que la placa no respondio.
check("detalle explica el fallo al apagar",
      "no confirmo el apagado" in r_malo["detail"], r_malo["detail"])
r_malo_on = esp32_led("192.0.2.1", True, timeout=1.0, retries=1)
check("detalle explica el fallo al encender",
      "no respondio" in r_malo_on["detail"], r_malo_on["detail"])
st_malo = esp32_status("192.0.2.1", timeout=1.0)
check("status reachable=False", st_malo["reachable"] is False)
check("status led=None", st_malo["led"] is None, str(st_malo["led"]))

# ---------------------------------------- B4 endpoint correcto del firmware
print()
print("B4) El portal usa el endpoint REAL del firmware (/api/control)")
import inspect  # noqa: E402
from src.web import network_state as ns  # noqa: E402
src_led = inspect.getsource(ns.esp32_led)
check("usa /api/control?led=", "/api/control?led=" in src_led)
check("envia Authorization: Bearer", 'Authorization", "Bearer ' in src_led)
check("cierra la conexion (Connection: close)", 'Connection", "close"' in src_led)
check("interpreta applied.led de la respuesta", '"applied"' in src_led)
check("NO inventa /api/led en la placa", "api/led" not in src_led)

print()
print("=" * 70)
if fallos:
    print(f" RESULTADO: {len(fallos)} FALLO(S)")
    for f in fallos:
        print(f"   - {f}")
    sys.exit(1)
print(" RESULTADO: PRUEBA B SUPERADA")
print("=" * 70)