"""Prueba funcional END-TO-END del boton de LED desde la webapp.

Simula exactamente lo que hace el navegador al pulsar el toggle:
  1. Lee el estado por /api/status (como hace tick() cada segundo)
  2. Pulsa -> POST /api/led {on:true}  (lo que hace toggleLed())
  3. Verifica en /api/status que el LED cambio de verdad en la placa
  4. Pulsa de nuevo -> POST /api/led {on:false}
  5. Verifica que volvio a apagarse
  6. Comprueba que se MANTIENE (sin parpadeo) durante N segundos

Falla si el estado no cambia o si vuelve solo.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_led_web.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = "http://127.0.0.1:8000"


def http(url: str, data: dict | None = None, timeout: float = 25.0):
    """Peticion HTTP. Devuelve (status, json_o_texto).

    OJO: no todo lo que devuelve la web es JSON (por ejemplo '/' es HTML).
    Antes se intentaba parsear siempre como JSON y W1 fallaba aunque la web
    respondiera perfectamente.
    """
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body)
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            try:
                return r.status, json.loads(raw)
            except Exception:
                # No es JSON (HTML de la pagina): devolver texto envuelto.
                return r.status, {"_texto": raw[:200], "_len": len(raw)}
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return e.code, {}
    except Exception as exc:
        return 0, {"error": f"{type(exc).__name__}: {exc}"}


def estado_web() -> dict:
    """Lo mismo que lee el navegador en /api/status."""
    st, j = http(f"{WEB}/api/status")
    return j if st == 200 else {}


def led_placa() -> dict:
    """Lo que reporta la placa directamente (fuente fisica de verdad).

    OJO: se consulta con reintentos porque la placa esta ocupada sirviendo
    camara + USB + HTTP y a veces tarda mas de lo normal en responder.
    """
    for _ in range(3):
        st, j = http("http://192.168.1.94/api/status", timeout=15)
        if st == 200 and isinstance(j, dict) and "led" in j:
            return {"led": j.get("led"), "heap": j.get("heap_free"),
                    "camara": (j.get("camera") or {}).get("initialized")}
        time.sleep(1.0)
    return {}


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle=""):
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle})
        c = "\033[92m" if ok else "\033[91m"
        print(f"  {c}{'PASS' if ok else 'FAIL'}\033[0m  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self):
        t = len(self.rows)
        p = sum(1 for r in self.rows if r["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "pruebas": self.rows}


def main() -> int:
    ap = argparse.ArgumentParser(description="Prueba E2E del boton LED (web)")
    ap.add_argument("--estabilidad", type=float, default=20.0,
                    help="Segundos a vigilar que el estado no cambie solo")
    ap.add_argument("--out", default="evidence/firmware/led_boton_web.json")
    args = ap.parse_args()

    print("=" * 68)
    print(" PRUEBA END-TO-END: BOTON DE LED DESDE LA WEBAPP")
    print("=" * 68)
    r = R()

    # --- W1: la web responde (con reintentos: el primer golpe puede caer
    #         mientras la webapp aun inicializa el pipeline) ---
    st = 0
    for intento in range(1, 6):
        st, _ = http(f"{WEB}/", timeout=20)
        if st == 200:
            break
        print(f"    esperando a la webapp… intento {intento} (HTTP {st})")
        time.sleep(3)
    r.add("W1", "La webapp responde", st == 200, f"HTTP {st}")

    # --- W2: el endpoint de LED existe y exige el parametro ---
    st, j = http(f"{WEB}/api/led", data={})
    r.add("W2", "/api/led valida el parametro", st == 400,
          f"HTTP {st} sin 'on' -> {j.get('error','')[:40]}")

    # --- W3: estado inicial legible ---
    s0 = estado_web()
    led_ini = s0.get("led")
    r.add("W3", "El estado del LED es legible", led_ini is not None,
          f"led={led_ini}")

    # --- Asegurar punto de partida APAGADO ---
    print("\n  >> Poniendo el LED en APAGADO como punto de partida")
    for _ in range(4):
        st, j = http(f"{WEB}/api/led", data={"on": False})
        if j.get("ok") and j.get("led") is False:
            break
        time.sleep(1.5)
    time.sleep(1)
    base = estado_web().get("led")
    fis = led_placa().get("led")
    r.add("W4", "Punto de partida apagado (web y placa)",
          base is False and fis is False, f"web={base} placa={fis}")

    # --- W5: ENCENDER desde la web ---
    print("\n  >> Pulsando ENCENDER en la web")
    ok_on = False
    det_on = ""
    for intento in range(1, 5):
        st, j = http(f"{WEB}/api/led", data={"on": True})
        det_on = f"HTTP {st} ok={j.get('ok')} led={j.get('led')} intentos={j.get('attempts')}"
        time.sleep(1.2)
        if estado_web().get("led") is True:
            ok_on = True
            break
        time.sleep(1.5)
    web_on = estado_web().get("led")
    fis_on = led_placa().get("led")
    r.add("W5", "Encender desde la web -> LED encendido",
          ok_on and web_on is True and fis_on is True,
          f"{det_on} | web={web_on} placa={fis_on}")

    # --- W6: APAGAR desde la web ---
    print("\n  >> Pulsando APAGAR en la web")
    ok_off = False
    det_off = ""
    for intento in range(1, 4):
        st, j = http(f"{WEB}/api/led", data={"on": False})
        det_off = f"HTTP {st} ok={j.get('ok')} led={j.get('led')} intentos={j.get('attempts')}"
        if j.get("ok") and j.get("led") is False:
            ok_off = True
            break
        time.sleep(2)
    time.sleep(1.5)
    web_off = estado_web().get("led")
    fis_off = led_placa().get("led")
    r.add("W6", "Apagar desde la web -> LED apagado",
          ok_off and web_off is False and fis_off is False,
          f"{det_off} | web={web_off} placa={fis_off}")

    # --- W7: SE MANTIENE APAGADO (sin parpadeo) ---
    print(f"\n  >> Vigilando {args.estabilidad:.0f} s que NO se encienda solo")
    cambios = 0
    lecturas = 0
    t0 = time.time()
    while time.time() - t0 < args.estabilidad:
        v = estado_web().get("led")
        if v is not None:
            lecturas += 1
            if v is not False:
                cambios += 1
                print(f"    t={time.time()-t0:5.1f}s  SE ENCENDIO SOLO -> led={v}")
        time.sleep(2)
    r.add("W7", "Se mantiene apagado (sin parpadeo)",
          cambios == 0 and lecturas > 0,
          f"lecturas={lecturas} encendidos_inesperados={cambios}")

    # --- W8: encender, mantener, y volver a apagar ---
    print(f"\n  >> Encender y vigilar {args.estabilidad:.0f} s que NO se apague solo")
    # Encender y CONFIRMAR antes de vigilar: si no se confirma, no tiene
    # sentido vigilar (seria un falso fallo por no haber encendido).
    encendido = False
    for intento in range(1, 6):
        st, j = http(f"{WEB}/api/led", data={"on": True})
        time.sleep(1.2)
        if estado_web().get("led") is True:
            encendido = True
            break
        print(f"    encendiendo… intento {intento} (ok={j.get('ok')})")
        time.sleep(1.5)
    if not encendido:
        r.add("W8", "Se mantiene encendido (sin parpadeo)", False,
              "no se pudo encender; no se vigila")
    else:
        cambios2 = 0
        lecturas2 = 0
        t0 = time.time()
        while time.time() - t0 < args.estabilidad:
            v = estado_web().get("led")
            if v is not None:
                lecturas2 += 1
                if v is not True:
                    cambios2 += 1
                    print(f"    t={time.time()-t0:5.1f}s  SE APAGO SOLO -> led={v}")
            time.sleep(2)
        r.add("W8", "Se mantiene encendido (sin parpadeo)",
              cambios2 == 0 and lecturas2 > 0,
              f"lecturas={lecturas2} apagados_inesperados={cambios2}")

    # --- Dejar APAGADO por seguridad termica ---
    print("\n  >> Dejando el LED APAGADO (seguridad termica)")
    for _ in range(5):
        st, j = http(f"{WEB}/api/led", data={"on": False})
        if j.get("led") is False:
            break
        time.sleep(1.5)
    time.sleep(1.5)
    final_web = estado_web().get("led")
    final_fis = led_placa().get("led")
    r.add("W9", "Estado final SEGURO (apagado en web y placa)",
          final_web is False and final_fis is False,
          f"web={final_web} placa={final_fis}")

    print("\n" + "=" * 68)
    res = r.resumen()
    print(f"  RESULTADO: {res['pass']}/{res['total']} PASS -> {res['resultado']}")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "web": WEB, "placa": "192.168.1.94",
        "estabilidad_s": args.estabilidad, **res,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {out}")
    return 0 if res["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())