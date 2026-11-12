"""Test de estabilidad del LED: comprueba que NO parpadea (SDD-EMO-02).

El usuario reporto: "cada vez que apago el led desde la web al segundo vuelve
y se enciende, se prende y apaga a intervalos de 5 a 10 segundos".

Esta prueba:
  1. Apaga el LED.
  2. Vigila su estado durante N segundos, consultando cada ~2 s.
  3. Falla si el estado cambia sin que nadie lo pida.
  4. Repite con el LED encendido para comprobar que tampoco parpadea.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_led_estable.py --segundos 90
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def token_local() -> str:
    try:
        txt = (ROOT / "config" / "secrets.h").read_text(encoding="utf-8", errors="replace")
        m = re.search(r'#define\s+DEVICE_TOKEN\s+"([^"]+)"', txt)
        return m.group(1) if m else ""
    except Exception:
        return ""


def http(url: str, token: str = "", timeout: float = 10.0):
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception:
        return 0, b""


def leer_led(ip: str):
    st, body = http(f"http://{ip}/api/status")
    if st == 200:
        try:
            return json.loads(body).get("led")
        except Exception:
            return None
    return None


def poner_led(ip: str, tok: str, on: bool):
    st, body = http(f"http://{ip}/api/control?led={1 if on else 0}", tok)
    if st == 200:
        try:
            return json.loads(body).get("applied")
        except Exception:
            return None
    return None


def vigilar(ip: str, esperado: bool, segundos: float, etiqueta: str) -> dict:
    """Vigila que el LED mantenga `esperado`. Cuenta cambios inesperados."""
    print(f"\n  [{etiqueta}] vigilando {segundos:.0f} s con LED="
          f"{'ENCENDIDO' if esperado else 'APAGADO'}")
    cambios = 0
    lecturas = 0
    perdidas = 0
    t0 = time.time()
    ultimo = esperado
    while time.time() - t0 < segundos:
        v = leer_led(ip)
        if v is None:
            perdidas += 1
        else:
            lecturas += 1
            if v != esperado:
                cambios += 1
                print(f"    t={time.time()-t0:5.1f}s  CAMBIO INESPERADO -> led={v}")
            ultimo = v
        time.sleep(2.0)
    print(f"    lecturas={lecturas} perdidas={perdidas} cambios_inesperados={cambios}")
    return {"esperado": esperado, "lecturas": lecturas, "perdidas": perdidas,
            "cambios": cambios, "estable": cambios == 0 and lecturas > 0}


def main() -> int:
    ap = argparse.ArgumentParser(description="Estabilidad del LED (SDD-EMO-02)")
    ap.add_argument("--ip", default="192.168.1.94")
    ap.add_argument("--segundos", type=float, default=90.0)
    ap.add_argument("--out", default="evidence/firmware/led_estabilidad.json")
    args = ap.parse_args()

    print("=" * 66)
    print(" PRUEBA DE ESTABILIDAD DEL LED — debe NO parpadear")
    print("=" * 66)
    tok = token_local()
    if not tok:
        print("  ERROR: falta DEVICE_TOKEN en config/secrets.h")
        return 1

    led0 = leer_led(args.ip)
    print(f"  estado inicial: led={led0}")

    # --- Fase 1: LED APAGADO ---
    print("\n  >> APAGANDO el LED")
    for i in range(1, 5):
        if poner_led(args.ip, tok, False) is False:
            break
        time.sleep(1.5)
    time.sleep(1)
    print(f"  tras apagar: led={leer_led(args.ip)}")
    r_off = vigilar(args.ip, False, args.segundos, "APAGADO")

    # --- Fase 2: LED ENCENDIDO ---
    print("\n  >> ENCENDIENDO el LED")
    for i in range(1, 5):
        if poner_led(args.ip, tok, True) is True:
            break
        time.sleep(1.5)
    time.sleep(1)
    print(f"  tras encender: led={leer_led(args.ip)}")
    r_on = vigilar(args.ip, True, args.segundos, "ENCENDIDO")

    # --- Dejar el LED APAGADO (seguridad termica) ---
    print("\n  >> Dejando el LED APAGADO por seguridad")
    for i in range(1, 6):
        if poner_led(args.ip, tok, False) is False:
            break
        time.sleep(1.5)
    time.sleep(1)
    final = leer_led(args.ip)

    ok = r_off["estable"] and r_on["estable"] and final is False
    reporte = {
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ip": args.ip,
        "segundos_por_fase": args.segundos,
        "fase_apagado": r_off,
        "fase_encendido": r_on,
        "estado_final": final,
        "resultado": "PASS" if ok else "FAIL",
        "criterio": ("El LED mantiene su estado sin cambios inesperados en "
                     "ambas fases, y queda apagado al terminar."),
    }
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n" + "=" * 66)
    print(f"  APAGADO   : {'ESTABLE' if r_off['estable'] else 'PARPADEO'}"
          f"  (cambios={r_off['cambios']})")
    print(f"  ENCENDIDO : {'ESTABLE' if r_on['estable'] else 'PARPADEO'}"
          f"  (cambios={r_on['cambios']})")
    print(f"  estado final: led={final}")
    print(f"  RESULTADO: {reporte['resultado']}")
    print(f"  reporte: {out}")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())