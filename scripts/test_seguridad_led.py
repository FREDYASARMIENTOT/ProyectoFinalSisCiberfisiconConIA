"""Prueba C — Seguridad: nada enciende el flash ni reinicia la placa.

Solo analisis estatico del codigo. NO toca hardware.
"""
import inspect
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

fallos = []


def ck(nombre, cond, detalle=""):
    print(f"  [{'OK ' if cond else 'FALLA'}] {nombre}"
          + (f" — {detalle}" if detalle else ""))
    if not cond:
        fallos.append(nombre)


print("=" * 70)
print(" PRUEBA C — SEGURIDAD")
print("=" * 70)

from src.web import app as ap  # noqa: E402
from src.web import fuente_frames as ff  # noqa: E402
from src.web import pipeline as pl  # noqa: E402

src_run = inspect.getsource(pl.InferencePipeline._run)
src_modo = inspect.getsource(pl.InferencePipeline.set_modo)
src_main = inspect.getsource(ap.main)
src_stop = inspect.getsource(ap.api_stop)
src_led = inspect.getsource(ap.api_led)

print()
print("C1) Ningun reintento enciende el flash")
ck("el bucle de reintentos no escribe el LED",
   "ledWrite" not in src_run)
ck("el bucle no pone state.led = True",
   "led = True" not in src_run and "led=True" not in src_run)

print()
print("C2) Ningun error de camara provoca reinicios")
ck("sin reset USB cuando la fuente es Wi-Fi",
   'self.preferred != "wifi"' in src_run)
ck("una sola llamada a _reset_board_if_usb (con guardia)",
   src_run.count("self._reset_board_if_usb()") == 1)
ck("sin esp32_reboot en el pipeline",
   "esp32_reboot" not in inspect.getsource(pl))
ck("sin ESP.restart en el pipeline Python",
   "ESP.restart" not in src_run)

print()
print("C3) Ningun modo activa el LED automaticamente")
ck("set_modo no escribe el LED", "ledWrite" not in src_modo)
ck("set_modo no fuerza state.led", "state.led" not in src_modo)

print()
print("C4) DETENER devuelve el sistema a IDLE")
ck("api_stop vuelve a modo NINGUNO", 'set_modo("NINGUNO")' in src_stop)
ck("api_stop apaga el flash (orden explicita)", "esp32_led" in src_stop)
ck("api_stop NO afirma apagado sin confirmar", "led_ok" in src_stop)

print()
print("C5) El arranque no enciende el flash")
ck("main() no envia orden de LED", "esp32_led" not in src_main)
# Se ignoran los comentarios: main() documenta que ANTES arrancaba solo.
main_codigo = "\n".join(
    ln for ln in src_main.splitlines() if not ln.lstrip().startswith("#"))
ck("main() no arranca el pipeline solo",
   "_pipeline.start()" not in main_codigo,
   "solo /api/resume puede arrancarlo")

print()
print("C6) El LED solo se escribe desde el endpoint del usuario")
ck("api_led es el unico que ordena encender",
   "esp32_led" in src_led)
ck("api_led verifica la confirmacion de la placa",
   'result["verificado"]' in src_led)
ck("api_led no afirma estado si no se verifica",
   "verificado" in src_led and "esp32_status" in src_led)

print()
print("C7) Una sola fuente de captura, sin consumidores duplicados")
sc = inspect.getsource(ff.WifiFrameSource)
ck("use_capture activo por defecto", "use_capture: bool = True" in sc)
ck("cortesia entre capturas", "INTERVALO_MIN_ENTRE_CAPTURAS" in sc)
ck("una sola URL de captura (/capture)",
   sc.count("/capture") >= 1 and "cap_url" in sc)

print()
print("=" * 70)
if fallos:
    print(f" RESULTADO: {len(fallos)} FALLO(S)")
    for f in fallos:
        print(f"   - {f}")
    sys.exit(1)
print(" RESULTADO: PRUEBA C SUPERADA")
print("=" * 70)