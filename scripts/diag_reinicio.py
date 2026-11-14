"""Diagnostico del MOTIVO DE REINICIO de la ESP32 (SDD-LED-03).

Captura la salida serie filtrando SOLO las lineas de diagnostico del
bootloader y del sistema, para identificar por que se reinicia la placa.

NO escribe flash. NO cambia configuracion. Solo lee.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\diag_reinicio.py --segundos 120
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANSI = re.compile(r"\x1b\[[0-9;]*m")

# Motivos de reinicio que reporta el bootloader del ESP32
MOTIVOS = {
    "rst:0x1": "POWERON_RESET (encendido normal)",
    "rst:0x3": "SW_RESET (reset por software / ESP.restart)",
    "rst:0x4": "OWDT_RESET (watchdog de tarea)",
    "rst:0x5": "DEEPSLEEP_RESET",
    "rst:0x6": "SDIO_RESET",
    "rst:0x7": "TG0WDT_SYS_RESET (watchdog de timer)",
    "rst:0x8": "TG1WDT_SYS_RESET (watchdog de timer)",
    "rst:0x9": "RTCWDT_SYS_RESET (watchdog de RTC)",
    "rst:0xa": "INTRUSION_RESET",
    "rst:0xb": "TGWDT_CPU_RESET (watchdog de CPU)",
    "rst:0xc": "SW_CPU_RESET",
    "rst:0xe": "EXT_CPU_RESET",
    "rst:0xf": "RTCWDT_CPU_RESET",
    "rst:0x10": "EXT_CPU_RESET",
    "rst:0x11": "RTCWDT_BROWN_OUT_RESET  <-- FALTA DE ALIMENTACION",
    "rst:0x12": "RTCWDT_RTC_RESET",
    "rst:0x13": "TGWDT_CPU_RESET",
    "rst:0x14": "SUPER_WDT_RESET (watchdog del sistema)",
    "rst:0x15": "GLITCH_RTC_RESET (ruido electrico en el pin de reset)",
}

CLAVES = ("rst:0x", "Brownout", "brownout", "panic", "Guru Meditation",
          "abort()", "assert", "WDT", "wdt", "watchdog", "Backtrace",
          "Rebooting", "CPU halted", "load:0x", "entry 0x", "=== ESP32-CAM",
          "configsip", "clk_drv", "mode:DIO", "boot: ")


def main() -> int:
    ap = argparse.ArgumentParser(description="Motivo de reinicio ESP32")
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--segundos", type=float, default=120.0)
    ap.add_argument("--out", default="evidence/firmware/diag_reinicio.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" DIAGNOSTICO DEL MOTIVO DE REINICIO (SDD-LED-03)")
    print("=" * 70)

    try:
        import serial
    except ImportError:
        print("  ERROR: falta pyserial")
        return 1

    try:
        s = serial.Serial(args.port, 115200, timeout=0.5, write_timeout=5.0)
    except Exception as exc:
        print(f"  ERROR: no se pudo abrir {args.port}: {exc}")
        print("  ¿Esta la webapp corriendo? Deténla para liberar el puerto.")
        return 2

    print(f"  puerto {args.port} abierto. Leyendo {args.segundos:.0f} s...")
    print("  (filtrando solo lineas de diagnostico; se ignoran los bucles)")
    print()

    t0 = time.time()
    motivos: Counter = Counter()
    eventos: list[dict] = []
    arranques = 0
    ultimo_print = 0.0
    # Evitar inundacion: solo guardar lineas relevantes, max 3 iguales seguidas
    repetidas: Counter = Counter()

    try:
        while time.time() - t0 < args.segundos:
            raw = s.readline()
            if not raw:
                continue
            txt = ANSI.sub("", raw.decode("utf-8", "replace")).rstrip()
            if not txt:
                continue
            if not any(k in txt for k in CLAVES):
                continue

            t = round(time.time() - t0, 2)

            # Detectar motivo de reinicio
            for clave, desc in MOTIVOS.items():
                if clave in txt:
                    motivos[desc] += 1
                    if motivos[desc] <= 3:
                        print(f"   t={t:6.1f}s  REINICIO: {desc}")
                        print(f"            {txt[:100]}")
                    eventos.append({"t": t, "tipo": "motivo", "clave": clave,
                                    "desc": desc, "linea": txt[:200]})

            # Contar arranques
            if "=== ESP32-CAM" in txt:
                arranques += 1
                print(f"   t={t:6.1f}s  *** ARRANQUE #{arranques} ***")
                eventos.append({"t": t, "tipo": "arranque", "linea": txt[:120]})

            # Otros eventos graves
            for grave in ("Brownout", "brownout", "Guru Meditation", "panic",
                          "abort()", "assert", "Backtrace", "CPU halted"):
                if grave in txt:
                    repetidas[grave] += 1
                    if repetidas[grave] <= 3:
                        print(f"   t={t:6.1f}s  [{grave}] {txt[:95]}")
                    eventos.append({"t": t, "tipo": grave, "linea": txt[:200]})
    except KeyboardInterrupt:
        print("\n  detenido por el usuario")
    finally:
        s.close()

    dur = time.time() - t0
    print()
    print("=" * 70)
    print(" RESUMEN DEL DIAGNOSTICO")
    print("=" * 70)
    print(f"  duracion        : {dur:.0f} s")
    print(f"  ARRANQUES       : {arranques}")
    if dur > 0:
        print(f"  intervalo medio : {dur/max(1,arranques):.1f} s entre arranques")
    print()
    if motivos:
        print("  MOTIVOS DE REINICIO DETECTADOS:")
        for desc, n in motivos.most_common():
            print(f"    {n:3}x  {desc}")
    else:
        print("  No se capturo la linea 'rst:0x' (el monitor empezo despues")
        print("  del reinicio). Los arranques detectados indican reinicios.")

    # Veredicto
    print()
    if arranques >= 2:
        print("  VEREDICTO: LA PLACA SE REINICIA REPETIDAMENTE")
        print("  -> El reinicio enciende el flash GPIO4 en cada arranque:")
        print("     eso produce el ciclo encendido/apagado que ve el usuario.")
        if any("BROWN" in d.upper() or "GLITCH" in d.upper()
               for d in motivos):
            print("  -> CAUSA: problema de ALIMENTACION (brownout/glitch).")
        elif any("WDT" in d.upper() for d in motivos):
            print("  -> CAUSA: WATCHDOG (el firmware se bloquea y no lo alimenta).")
    elif arranques == 1:
        print("  VEREDICTO: 1 arranque (normal o un unico reinicio).")
    else:
        print("  VEREDICTO: sin reinicios en la ventana observada.")

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "puerto": args.port, "duracion_s": round(dur, 1),
        "arranques": arranques,
        "motivos": dict(motivos),
        "eventos": eventos[:200],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  reporte: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())