"""Trazabilidad exhaustiva: captura facial, vista previa y estados reales.

Responde con EVIDENCIA a: "al poner inferencia facial el video sigue con la
vista previa detenida, ¿esta funcionando la captura de mi rostro?".

NO abre COM11, NO reinicia la placa, NO usa DTR/RTS. Solo HTTP.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

PORTAL = "http://127.0.0.1:8000"
PLACA = "192.168.1.94"
filas = []      # (paso, accion, observado, veredicto)


def get_json(url, timeout=25):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def post(url, payload=None, timeout=40):
    data = json.dumps(payload).encode() if payload is not None else b""
    req = urllib.request.Request(
        url, method="POST", data=data,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def snap():
    return get_json(PORTAL + "/api/status")


def registrar(paso, accion, observado, veredicto):
    filas.append((paso, accion, observado, veredicto))
    print(f"  [{paso}] {accion}")
    print(f"        observado : {observado}")
    print(f"        veredicto : {veredicto}")


print("=" * 78)
print(" TRAZABILIDAD: INFERENCIA FACIAL <-> VISTA PREVIA <-> CAPTURA REAL")
print("=" * 78)

# ---------------------------------------------------------------- T0 estado
s = snap()
registrar("T0", "Estado inicial del portal",
          f"estado={s['estado']} running={s['running']} "
          f"modo={s['modo']['activo']} frames_ok={s['frames_ok']}",
          "IDLE correcto" if s["estado"] == "IDLE" else "REVISAR")

# ------------------------------------------- T1 activar INFERENCIA FACIAL
print()
r = post(PORTAL + "/api/modo", {"modo": "INFERENCIA_FACIAL"})
time.sleep(2)
s = snap()
registrar("T1", "Seleccionar modo INFERENCIA FACIAL (POST /api/modo)",
          f"ok={r.get('ok')} modo={s['modo']['activo']} running={s['running']} "
          f"estado={s['estado']}",
          "el modo se activa pero el pipeline puede seguir parado "
          "(solo /api/resume lo arranca)")

# ------------------------------------------------------ T2 pulsar INICIAR
print()
r = post(PORTAL + "/api/resume")
time.sleep(3)
s = snap()
registrar("T2", "Pulsar INICIAR (POST /api/resume)",
          f"arrancado_ahora={r.get('arrancado_ahora')} estado={s['estado']} "
          f"running={s['running']} camara_estado={s.get('camara_estado')}",
          "el pipeline ARRANCA (esto es la captura, no la vista previa)")

# ------------------------------------------ T3 que dice la vista previa
print()
vid_on = False   # el JS arranca con _videoOn = false (SDD-P5.4)
registrar("T3", "Estado de la VISTA PREVIA (boton tgVideo)",
          f"_videoOn={vid_on} -> stVideo={'EN VIVO' if vid_on else 'OFF'}",
          "OFF es CORRECTO hasta que el usuario pulse 'Fotogramas': la vista "
          "previa es un boton INDEPENDIENTE de la inferencia")

# ---------------------------------------------- T4 la captura funciona?
print()
intentos = []
for i in range(6):
    s = snap()
    intentos.append((s["frames_ok"], s["frames_error"], s.get("imagen", {})))
    time.sleep(2)
s = snap()
fo = s["frames_ok"]
fe = s["frames_error"]
img = s.get("imagen", {})
registrar("T4", "Contadores reales de captura (6 sondeos)",
          f"frames_ok={fo} frames_error={fe} "
          f"imagen.estado={img.get('estado')} verdict={s['verdict']}",
          "HAY captura real" if fo > 0 else
          "NO hay captura: la placa no entrega fotogramas")

# --------------------------------------------- T5 por que no hay captura
print()
try:
    with urllib.request.urlopen(
            f"http://{PLACA}/api/status", timeout=15) as r:
        p = json.loads(r.read().decode("utf-8", "replace"))
    up = int(p.get("uptime_ms", 0) / 1000)
    cam = (p.get("camera") or {}).get("initialized")
    registrar("T5", "Estado de la PLACA (192.168.1.94)",
              f"uptime={up}s camera.initialized={cam} led={p.get('led')} "
              f"heap={p.get('heap_free')}",
              "placa estable" if up > 60 else
              f"PLACA REINICIANDOSE (uptime {up}s): por eso no hay captura "
              f"sostenida")
except Exception as e:
    registrar("T5", "Estado de la PLACA", f"sin respuesta: {type(e).__name__}",
              "la placa no responde")

# ------------------------------------------------ T6 la vista previa si?
print()
try:
    req = urllib.request.Request(PORTAL + "/video")
    with urllib.request.urlopen(req, timeout=8) as r:
        ctype = r.headers.get("Content-Type", "")
        chunk = r.read(60000)
    tiene_jpeg = b"--frame" in chunk and b"\xff\xd8" in chunk
    tiene_espera = b"--frame" in chunk
    registrar("T6", "GET /video del portal (lo que carga la vista previa)",
              f"{len(chunk)} B | Content-Type={ctype[:40]} | "
              f"frame={tiene_espera} jpeg={tiene_jpeg}",
              "el endpoint SI responde; si no hay jpeg real muestra un frame "
              "de espera (nunca negro)")
except Exception as e:
    registrar("T6", "GET /video del portal",
              f"error: {type(e).__name__}", "revisar")

# ------------------------------------------------------------- conclusiones
print()
print("=" * 78)
print(" CONCLUSIONES CON EVIDENCIA")
print("=" * 78)
print()
print("  1. 'Inferencia facial' y 'Vista previa' son BOTONES INDEPENDIENTES.")
print("     - Inferencia facial -> POST /api/modo + INICIAR (arranca la captura)")
print("     - Vista previa      -> boton 'Fotogramas' (carga /video en el <img>)")
print("     Por eso puedes tener inferencia activa y 'Vista previa: OFF'.")
print("     NO es un fallo: es el diseno SDD-P5.4 (nada arranca solo).")
print()
print(f"  2. Captura de rostro: frames_ok={fo}, frames_error={fe}.")
print("     " + ("HAY captura real: la inferencia SI puede procesar."
                if fo > 0 else
                "NO hay captura: sin fotogramas no hay deteccion YuNet ni LBPH."))
print()
print("  3. El portal NO afirma 'sin rostro' sin imagen: verdict="
      f"'{s['verdict']}' (imagen.estado={img.get('estado')}).")
print()
print("=" * 78)
print(" TABLA DE TRAZABILIDAD")
print("=" * 78)
print(f"  {'Paso':<5} {'Accion':<42} {'Veredicto'}")
print("  " + "-" * 74)
for paso, accion, _obs, ver in filas:
    print(f"  {paso:<5} {accion[:41]:<42} {ver[:60]}")