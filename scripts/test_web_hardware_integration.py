"""Pruebas de integracion web + hardware desacoplado (SDD-P4.2 Fase E).

Origen: SOFTWARE_ONLY / SIMULATED. Sin hardware.

Comprueba que la app arranca SIN placa, que los endpoints responden, que los
procesos exigen hardware con mensaje claro, y que no se generan errores
repetitivos.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_web_hardware_integration.py
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WEB = "http://127.0.0.1:8000"


def http(url, data=None, timeout=25.0):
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
                return r.status, {"_texto": raw[:120], "_len": len(raw)}
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return e.code, {}
    except Exception as exc:
        return 0, {"error": f"{type(exc).__name__}"}


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SOFTWARE_ONLY"):
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle, "origen": origen})
        c = "\033[92m" if ok else "\033[91m"
        print(f"  {c}{'PASS' if ok else 'FAIL'}\033[0m  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self):
        t = len(self.rows)
        p = sum(1 for r in self.rows if r["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "pruebas": self.rows}


def puerto_ocupado(puerto=8000) -> bool:
    with socket.socket() as s:
        s.settimeout(0.6)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def quien_escucha(puerto=8000) -> list[int]:
    """PIDs que ESCUCHAN en el puerto. Esto es lo que define un duplicado.

    Leccion L3 del SDD-P4.1: contar procesos `python` NO sirve. Un lanzador
    y su servidor relanzado son padre-hijo y solo uno escucha. Lo que hay que
    medir es cuantos sockets hay en escucha.
    """
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-NetTCPConnection -LocalPort {puerto} -State Listen "
             "-ErrorAction SilentlyContinue).OwningProcess"],
            capture_output=True, text=True, timeout=25)
        return [int(x) for x in (r.stdout or "").split() if x.strip().isdigit()]
    except Exception:
        return []


def procesos_web() -> list[int]:
    """PIDs que ejecutan src.web.app (solo informativo, no define duplicado)."""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
             "Where-Object { $_.CommandLine -like '*src.web.app*' } | "
             "Select-Object -ExpandProperty ProcessId"],
            capture_output=True, text=True, timeout=25)
        return [int(x) for x in (r.stdout or "").split() if x.strip().isdigit()]
    except Exception:
        return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_web_hardware_integration.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" INTEGRACION WEB + HARDWARE DESACOPLADO (sin placa)")
    print("=" * 70)
    r = R()

    # --- W1: sin hardware, la app arranca sola ---
    if not puerto_ocupado(8000):
        print("  (arrancando la webapp para la prueba...)")
        py = ROOT / ".venv" / "Scripts" / "python.exe"
        subprocess.Popen([str(py), "-m", "src.web.app", "--http-port", "8000"],
                         cwd=str(ROOT),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(40):
            time.sleep(1)
            if puerto_ocupado(8000):
                break

    st, _ = http(f"{WEB}/", timeout=20)
    r.add("W1", "La app arranca SIN ESP32-CAM conectada", st == 200, f"HTTP {st}")

    # --- PUNTO DE PARTIDA LIMPIO ---
    # La prueba debe ser idempotente: si una ejecucion anterior dejo el
    # simulador activo o un proceso en curso, se limpia primero. Sin esto,
    # W3/W7/W8 medirian estado simulado en vez de "sin hardware".
    http(f"{WEB}/api/hardware/desconectar", data={})
    time.sleep(1)
    print("  (estado limpiado: sin dispositivo, sin procesos)")

    # --- W2: /api/hardware informa el estado real ---
    st, hw = http(f"{WEB}/api/hardware")
    ok2 = (st == 200 and "dispositivo" in hw and "usb" in hw)
    r.add("W2", "/api/hardware responde", ok2,
          f"modo={hw.get('modo_operacion','?')}" if ok2 else f"HTTP {st}")

    # --- W3: sin placa, el LED NO se declara apagado (no confirmado) ---
    disp = hw.get("dispositivo", {}) if isinstance(hw, dict) else {}
    led = disp.get("led", {})
    r.add("W3", "Sin placa el LED queda NO confirmado",
          led.get("confirmado") is False,
          f"confirmado={led.get('confirmado')}")

    # --- W4: el modo es ESPERA_DE_HARDWARE (no simulado por defecto) ---
    r.add("W4", "Modo inicial honesto (ESPERA_DE_HARDWARE o SIMULADO)",
          hw.get("modo_operacion") in ("ESPERA_DE_HARDWARE", "SIMULADO",
                                       "HARDWARE"),
          hw.get("modo_operacion", "?"))

    # --- W5: la camara NO esta activa en reposo ---
    cam = hw.get("camara", {})
    r.add("W5", "Camara INACTIVA en reposo",
          cam.get("activa") is False, f"activa={cam.get('activa')}")

    # --- W6: ningun proceso activo al abrir ---
    procs = hw.get("procesos", {})
    r.add("W6", "Ningun proceso activo al abrir",
          procs.get("activo") == "NINGUNO", procs.get("activo", "?"))

    # --- W7: iniciar un proceso SIN hardware da mensaje claro, no error 500 ---
    st, res = http(f"{WEB}/api/proceso/iniciar", data={"proceso": "INFERENCIA_FACIAL"})
    ok7 = st in (503, 409) and isinstance(res, dict) and res.get("error")
    msg = res.get("mensaje", res.get("error", ""))
    r.add("W7", "Sin hardware, iniciar proceso informa (no error 500)",
          ok7, f"HTTP {st}: {str(msg)[:55]}")

    # --- W8: el mensaje menciona la ESP32-CAM ---
    r.add("W8", "El mensaje indica que hace falta la ESP32-CAM",
          "ESP32-CAM" in str(msg) or "simulado" in str(msg).lower(),
          str(msg)[:60])

    # --- W9: proceso invalido se rechaza ---
    st, res = http(f"{WEB}/api/proceso/iniciar", data={"proceso": "NO_EXISTE"})
    r.add("W9", "Proceso invalido rechazado", st == 400, f"HTTP {st}")

    # --- W10: activar el simulador desde la web ---
    st, sim = http(f"{WEB}/api/hardware/simulador", data={"presente": True})
    r.add("W10", "Se puede activar el dispositivo SIMULADO",
          st == 200 and "NO ES HARDWARE REAL" in str(sim.get("aviso", "")),
          str(sim.get("aviso", ""))[:50])

    # --- W11: con simulador, iniciar un proceso funciona ---
    st, res = http(f"{WEB}/api/proceso/iniciar", data={"proceso": "INFERENCIA_FACIAL"})
    r.add("W11", "Con simulador, el proceso se inicia",
          st == 200 and res.get("ok") is True,
          f"HTTP {st} proceso={res.get('proceso','?')}")

    # --- W12: exclusion mutua (segundo proceso bloqueado) ---
    st2, res2 = http(f"{WEB}/api/proceso/iniciar", data={"proceso": "ENTRENAMIENTO_EMOCIONAL"})
    r.add("W12", "Exclusion mutua: el 2do proceso se bloquea",
          st2 == 409 and "activo" in str(res2.get("error", "")),
          f"HTTP {st2}: {str(res2.get('error',''))[:50]}")

    # --- W13: el LED del simulador no se declara HARDWARE ---
    st, hw2 = http(f"{WEB}/api/hardware")
    led2 = hw2.get("dispositivo", {}).get("led", {})
    r.add("W13", "El LED del simulador se marca SIMULATED (no hardware)",
          led2.get("origen") == "SIMULATED", f"origen={led2.get('origen')}")

    # --- W14: detener el proceso apaga el LED y libera la camara ---
    st, res = http(f"{WEB}/api/proceso/detener", data={"proceso": "INFERENCIA_FACIAL"})
    st2, hw3 = http(f"{WEB}/api/hardware")
    led3 = hw3.get("dispositivo", {}).get("led", {})
    cam3 = hw3.get("camara", {})
    r.add("W14", "Detener apaga el LED y libera la camara",
          led3.get("encendido") is False and cam3.get("activa") is False,
          f"led={led3.get('encendido')} camara_activa={cam3.get('activa')}")

    # --- W15: el endpoint de emociones v2 responde con 3 clases ---
    st, emo = http(f"{WEB}/api/emociones/v2/resumen")
    r.add("W15", "Backend emocional v2 expone 3 clases",
          st == 200 and len(emo.get("clases", {})) == 3,
          f"clases={list(emo.get('clases', {}))}")

    # --- W16: un solo servidor ESCUCHANDO (no contar procesos) ---
    escuchan = quien_escucha(8000)
    creados = procesos_web()
    r.add("W16", "Un solo socket en escucha en :8000",
          len(escuchan) == 1,
          f"escuchan={len(escuchan)} pid={escuchan} "
          f"(procesos src.web.app={len(creados)}, pueden ser padre-hijo)")

    # --- W17: abrir la pagina NO activa la camara ---
    http(f"{WEB}/")            # simula recarga
    http(f"{WEB}/api/status")  # simula polling
    st, hw4 = http(f"{WEB}/api/hardware")
    cam4 = hw4.get("camara", {})
    r.add("W17", "Refrescar la pagina NO activa la camara",
          cam4.get("activa") is False, f"activa={cam4.get('activa')}")

    # --- W18: consultar estado NO enciende el LED ---
    led_antes = hw4.get("dispositivo", {}).get("led", {}).get("encendido")
    for _ in range(5):
        http(f"{WEB}/api/status")
    st, hw5 = http(f"{WEB}/api/hardware")
    led_desp = hw5.get("dispositivo", {}).get("led", {}).get("encendido")
    r.add("W18", "Consultar estado NO cambia el LED",
          led_antes == led_desp, f"{led_antes} -> {led_desp}")

    print()
    print("=" * 70)
    res_ = r.resumen()
    print(f"  RESULTADO: {res_['pass']}/{res_['total']} PASS -> {res_['resultado']}")
    print("  ORIGEN: SOFTWARE_ONLY / SIMULATED (no acredita hardware real)")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res_, "nota": "Integracion web sin placa. Criterios fisicos NOT TESTED.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {out}")
    return 0 if res_["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())