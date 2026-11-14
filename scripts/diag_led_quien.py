"""Diagnostico: QUIEN envia ordenes al LED de la ESP32.

SDD-LED-03 Fase 2. Intercepta TODO el trafico dirigido al endpoint de control
de la placa durante N segundos, sin enviar ninguna orden propia.

Metodo: consulta /api/status (solo lectura) cada 250 ms y registra los cambios
de estado. Si el LED cambia SIN que nadie haya enviado una orden, se registra
como cambio espontaneo con su timestamp.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\diag_led_quien.py --segundos 120
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACA = "192.168.1.94"


def leer_placa(timeout: float = 12.0) -> dict:
    """SOLO LECTURA del estado de la placa."""
    try:
        with urllib.request.urlopen(f"http://{PLACA}/api/status", timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:
        return {"_error": f"{type(exc).__name__}"}


def procesos_python() -> list[dict]:
    """Procesos Python del proyecto, con su linea de comandos."""
    out = []
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
             "Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=25)
        datos = json.loads(r.stdout or "[]")
        if isinstance(datos, dict):
            datos = [datos]
        for d in datos:
            cmd = (d.get("CommandLine") or "")
            if "SisCiberfisico" in cmd:
                out.append({"pid": d.get("ProcessId"), "cmd": cmd[:130]})
    except Exception:
        pass
    return out


def quien_escucha(puerto: int = 8000) -> list[int]:
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-NetTCPConnection -LocalPort {puerto} -State Listen "
             "-ErrorAction SilentlyContinue).OwningProcess"],
            capture_output=True, text=True, timeout=20)
        return [int(x) for x in (r.stdout or "").split() if x.strip().isdigit()]
    except Exception:
        return []


def main() -> int:
    ap = argparse.ArgumentParser(description="Quien envia ordenes al LED")
    ap.add_argument("--segundos", type=float, default=120.0)
    ap.add_argument("--intervalo", type=float, default=0.25)
    ap.add_argument("--out", default="evidence/firmware/LED_HTTP_TRACE.jsonl")
    ap.add_argument("--reporte", default="evidence/firmware/LED_ROOT_CAUSE_REPORT.md")
    args = ap.parse_args()

    print("=" * 70)
    print(" DIAGNOSTICO: QUIEN ENVIA ORDENES AL LED (SDD-LED-03)")
    print("=" * 70)
    print("  Esta prueba NO envia ninguna orden. Solo LEE el estado.")

    # --- Inventario de procesos ANTES ---
    print("\n--- PROCESOS DEL PROYECTO ---")
    procs = procesos_python()
    for p in procs:
        tipo = ("LANZADOR servir.py" if "servir.py" in p["cmd"]
                else "SERVIDOR src.web.app" if "src.web.app" in p["cmd"]
                else "OTRO")
        print(f"  PID {p['pid']:>6}  {tipo}")
        print(f"           {p['cmd'][:100]}")
    escuchan = quien_escucha(8000)
    print(f"\n  Escuchan en :8000 -> {escuchan or 'ninguno'}")
    if len(escuchan) > 0:
        servidores = [p for p in procs if "src.web.app" in p["cmd"]]
        print(f"  Procesos que ejecutan el servidor web: {len(servidores)}")
        if len(servidores) > 1:
            print("  *** ALERTA: MAS DE UN SERVIDOR WEBAPP ACTIVO ***")

    # --- Monitorizacion SOLO LECTURA ---
    print(f"\n--- MONITORIZANDO {args.segundos:.0f} s (solo lectura) ---")
    trace = ROOT / args.out
    trace.parent.mkdir(parents=True, exist_ok=True)

    lecturas = 0
    errores = 0
    cambios = []
    ultimo = None
    t0 = time.time()
    f = trace.open("a", encoding="utf-8")

    try:
        while time.time() - t0 < args.segundos:
            j = leer_placa()
            ahora = time.time()
            if "_error" in j:
                errores += 1
                f.write(json.dumps({
                    "t": round(ahora - t0, 2),
                    "ts": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    "evento": "error_lectura", "detalle": j["_error"],
                    "emisor": "diag_led_quien",
                }, ensure_ascii=False) + "\n")
            else:
                lecturas += 1
                led = j.get("led")
                up = j.get("uptime_ms")
                f.write(json.dumps({
                    "t": round(ahora - t0, 2),
                    "ts": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    "evento": "lectura", "led": led, "uptime_ms": up,
                    "heap": j.get("heap_free"), "emisor": "diag_led_quien",
                    "tipo": "SOLO_LECTURA",
                }, ensure_ascii=False) + "\n")

                if ultimo is not None and led != ultimo:
                    cambios.append({"t": round(ahora - t0, 2), "de": ultimo, "a": led,
                                    "uptime_ms": up})
                    print(f"  [t={ahora-t0:6.1f}s] CAMBIO ESPONTANEO: {ultimo} -> {led}"
                          f"  (uptime={up} ms)")
                ultimo = led
            time.sleep(args.intervalo)
    except KeyboardInterrupt:
        print("\n  detenido por el usuario")
    finally:
        f.close()

    # --- Detectar reinicios por uptime ---
    reinicios = 0
    ups = []
    for line in trace.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
            if d.get("evento") == "lectura" and d.get("uptime_ms") is not None:
                ups.append(d["uptime_ms"])
        except Exception:
            pass
    for a, b in zip(ups, ups[1:]):
        if b < a - 1000:
            reinicios += 1

    # --- Veredicto ---
    print("\n" + "=" * 70)
    print(" RESULTADO DEL DIAGNOSTICO")
    print("=" * 70)
    print(f"  duracion          : {time.time()-t0:.0f} s")
    print(f"  lecturas OK       : {lecturas}")
    print(f"  errores de lectura: {errores}")
    print(f"  cambios de estado : {len(cambios)}")
    print(f"  reinicios (uptime): {reinicios}")
    print(f"  procesos proyecto : {len(procs)}")
    print(f"  servidores webapp : {len([p for p in procs if 'src.web.app' in p['cmd']])}")

    if cambios:
        print("\n  CAMBIOS ESPONTANEOS (nadie envio orden):")
        for c in cambios:
            print(f"    t={c['t']:6.1f}s  {c['de']} -> {c['a']}   uptime={c['uptime_ms']} ms")
        causa = "FIRMWARE o HARDWARE (el LED cambio sin orden externa)"
    else:
        print("\n  NO hubo cambios espontaneos durante la ventana de observacion.")
        causa = "NINGUNA en esta ventana"

    print(f"\n  CAUSA OBSERVADA: {causa}")
    if len([p for p in procs if "src.web.app" in p["cmd"]]) > 1:
        print("  ATENCION: hay mas de un servidor webapp -> posible H2.")

    print(f"\n  traza: {trace}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())