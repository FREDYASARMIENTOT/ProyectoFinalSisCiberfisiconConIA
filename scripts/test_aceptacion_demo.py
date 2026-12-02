"""Pruebas de aceptacion A-E (2026-11-14). NO abre la camara ni COM11.

Se instancia el pipeline SIN arrancar su hilo, de modo que se verifica la
maquina de estados y las reglas de presentacion sin consumir hardware.
"""
import sys
from pathlib import Path

# La raiz del proyecto debe estar en sys.path para importar src.web.*
RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src.web.pipeline import (
    InferencePipeline, MODO_INICIAL, ESTADO_IDLE, ESTADO_ERROR, MODOS,
)

fallos = []
def check(nombre, cond, detalle=""):
    print(f"  [{'OK ' if cond else 'FALLA'}] {nombre}" + (f" — {detalle}" if detalle else ""))
    if not cond:
        fallos.append(nombre)

print("=" * 68)
print(" PRUEBA A — Arranque en IDLE")
print("=" * 68)
p = InferencePipeline(preferred="wifi")
d = p.state.as_dict()
check("el pipeline NO arranca su hilo", not (p._thread and p._thread.is_alive()))
check("running = False", d["running"] is False)
check("camara_estado = IDLE", d["camara_estado"] == ESTADO_IDLE, d["camara_estado"])
check("modo = NINGUNO", d["modo"]["activo"] == MODO_INICIAL, d["modo"]["activo"])
check("0 fotogramas", d["frames_ok"] == 0 and d["frames_error"] == 0)
check("sin fuente abierta", p._source is None)
check("LED sin orden de encendido", d["led"] in (None, False), str(d["led"]))
check("sin inferencia emocional", d["emociones"]["activas"] is False)

print()
print("=" * 68)
print(" PRUEBA C — Sin imagen no se afirma 'sin rostro'")
print("=" * 68)
# La app decide el mensaje con _estado_imagen(); se replica su logica aqui
# sobre el estado real del pipeline detenido.
import src.web.app as appmod
appmod._pipeline = p
img = appmod._estado_imagen(d)
check("estado de imagen = sin_imagen", img["estado"] == "sin_imagen", img["estado"])
check("detalle presente", bool(img["detalle"]), img["detalle"])
check("no hay fotograma valido", d["frames_ok"] == 0)

print()
print("=" * 68)
print(" PRUEBA D — Modos mutuamente excluyentes y DETENER -> IDLE")
print("=" * 68)
r1 = p.set_modo("INFERENCIA_FACIAL")
check("activa INFERENCIA_FACIAL", r1["ok"] and r1["facial_activo"])
check("emociones OFF al entrar en facial", r1["emociones_activas"] is False)
r2 = p.set_modo("INFERENCIA_EMOCIONAL")
check("activar emocional desactiva facial", r2["ok"] and not r2["facial_activo"])
check("emociones ON", r2["emociones_activas"] is True)
r3 = p.set_modo("ENTRENAMIENTO_FACIAL")
check("solo un modo activo a la vez", r3["ok"] and not r3["facial_activo"]
      and not r3["emociones_activas"])
r4 = p.set_modo("NINGUNO")
d2 = p.state.as_dict()
check("DETENER vuelve a NINGUNO", r4["ok"] and d2["modo"]["activo"] == MODO_INICIAL)
check("veredicto 'detenido'", d2["verdict"] == "detenido", d2["verdict"])
check("rostro no afirmado", d2["face_detected"] is False and d2["known"] is False)
check("distancia limpiada", d2["distance"] is None)
r5 = p.set_modo("INVENTADO")
check("modo invalido rechazado", r5["ok"] is False)
check("los 4 modos siguen existiendo", len(MODOS) == 4, str(list(MODOS)))

print()
print("=" * 68)
print(" PRUEBA E — Sin reinicios automaticos ni resets")
print("=" * 68)
import inspect
from src.web import pipeline as pl
src = inspect.getsource(pl.InferencePipeline._run)
check("reset USB guardado por 'preferred != wifi'",
      'self.preferred != "wifi"' in src)
check("_reset_board_if_usb NO se llama sin guardia",
      src.count("self._reset_board_if_usb()") == 1)
check("limite de intentos aplicado", "self._attempts >= self.max_attempts" in src)
check("espera entre reintentos presente", "self._stop.wait(8.0)" in src)

from src.web import fuente_frames as ff
sf = inspect.getsource(ff.WifiFrameSource._read_one_jpeg)
check("tope de iteraciones en el lector", "max_iter" in sf)
check("corte si el stream se cierra", "return None     # el stream se cerro" in sf)
sc = inspect.getsource(ff.WifiFrameSource._capture_once)
check("cortesia entre capturas", "INTERVALO_MIN_ENTRE_CAPTURAS" in sc)
check("una sola estrategia: /capture", "cap_url" in sc and "mjpeg" not in sc.split("cap_url")[1][:80])

from src.web import app as ap
sj = inspect.getsource(ap)
check("auto-refresco ya no fuerza 'auto' con fuente fija", "__prefFija" in sj)
check("panel deriva del estado REAL", "estadoReal" in sj)

print()
print("=" * 68)
if fallos:
    print(f" RESULTADO: {len(fallos)} PRUEBA(S) FALLIDA(S)")
    for f in fallos:
        print(f"   - {f}")
    sys.exit(1)
print(" RESULTADO: TODAS LAS PRUEBAS PASAN")
print("=" * 68)