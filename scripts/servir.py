#!/usr/bin/env python3
"""Lanzador robusto de la webapp (SDD-EMO-01, Fase R).

Problema que resuelve: la webapp murio y nada la reinicio, dejando la pagina
sin video y con botones muertos. Este lanzador:

  1. Comprueba dependencias ANTES de arrancar y lo dice claro.
  2. Libera COM11 si quedo un proceso zombi.
  3. Arranca uvicorn en un hilo y ESPERA a que responda de verdad.
  4. Vigila el proceso: si muere, informa y (opcionalmente) reinicia.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\servir.py
    .\\.venv\\Scripts\\python.exe scripts\\servir.py --watch
"""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def check_deps() -> bool:
    """Comprueba lo imprescindible antes de arrancar."""
    ok = True
    if not PY.exists():
        log(f"ERROR: no existe {PY}")
        return False

    checks = [
        ("modelo facial", ROOT / "modelos" / "lbph" / "modelo_lbph.yml"),
        ("detector YuNet", ROOT / "models" / "face_detection_yunet_2023mar.onnx"),
        ("manifiesto facial", ROOT / "Fotografias" / "dataset" / "dataset_manifest.csv"),
    ]
    for nombre, path in checks:
        if path.exists():
            log(f"  OK  {nombre}: {path.name}")
        else:
            log(f"  FALTA {nombre}: {path}")
            ok = False

    # Modulos Python
    import importlib.util
    for mod in ("cv2", "serial", "fastapi", "uvicorn"):
        if importlib.util.find_spec(mod):
            log(f"  OK  modulo {mod}")
        else:
            log(f"  FALTA modulo {mod}")
            ok = False
    return ok


def port_busy(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.6)
        return s.connect_ex(("127.0.0.1", port)) == 0


def free_com11(skip_pids: set[int] | None = None, quiet: bool = False) -> None:
    """Termina procesos Python de ESTE proyecto que puedan retener COM11.

    IMPORTANTE: por defecto NO libera nada, porque el proceso lanzador y el
    servidor comparten interprete y ruta; filtrar por ruta terminaba matando
    al propio lanzador (bug detectado el 2026-11-12). Solo se libera si se
    pide explicitamente con --free-com11.
    """
    if skip_pids is None:
        skip_pids = {os.getpid()}
    skip_pids = set(skip_pids) | {os.getpid()}

    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq python.exe",
                            "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, timeout=20)
    except Exception as exc:
        if not quiet:
            log(f"  aviso: no se pudo listar procesos ({exc})")
        return

    pids: list[int] = []
    for line in (r.stdout or "").splitlines():
        partes = [p.strip('" ') for p in line.split('","')]
        if len(partes) >= 2 and partes[1].strip('"').isdigit():
            pid = int(partes[1].strip('"'))
            if pid and pid not in skip_pids:
                pids.append(pid)

    if not pids:
        if not quiet:
            log("  no hay otros procesos python")
        return

    # Solo los que ejecutan el python del proyecto Y no son el lanzador
    # ni sus hijos directos.
    sitio = str(ROOT).lower()
    propios: list[int] = []
    for pid in pids:
        if pid in skip_pids:
            continue
        try:
            q = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"(Get-Process -Id {pid} -ErrorAction SilentlyContinue).Path"],
                capture_output=True, text=True, timeout=10)
            ruta = (q.stdout or "").strip().lower()
            if ruta and sitio in ruta:
                propios.append(pid)
        except Exception:
            continue

    if not propios:
        if not quiet:
            log("  no hay procesos del proyecto que liberar")
        return
    if not quiet:
        log(f"  terminando {len(propios)} proceso(s) previo(s) del proyecto")
    for pid in propios:
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, timeout=10)
        except Exception:
            pass
    time.sleep(2)


def wait_http(port: int, timeout: float = 60.0) -> bool:
    """Espera a que la web responda DE VERDAD (no solo a que el puerto abra)."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status",
                                        timeout=4) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1.0)
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Sirve la webapp con verificacion")
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--http-port", type=int, default=8000)
    ap.add_argument("--threshold", type=float, default=106.0)
    ap.add_argument("--wifi-ssid", default="Sarmiroa")
    ap.add_argument("--device-ip", default="")
    ap.add_argument("--max-attempts", type=int, default=10)
    ap.add_argument("--watch", action="store_true",
                    help="Reiniciar la webapp si el proceso muere")
    ap.add_argument("--no-free", action="store_true",
                    help="No terminar procesos previos (por defecto ya no lo hace)")
    ap.add_argument("--free-com11", action="store_true",
                    help="Terminar procesos previos del proyecto que retengan COM11")
    args = ap.parse_args()

    print("=" * 66)
    print(" SERVIDOR DE LA WEB — arranque verificado (SDD-EMO-01 Fase R)")
    print("=" * 66)

    log("1) Comprobando dependencias")
    if not check_deps():
        log("ERROR: faltan dependencias; no se arranca.")
        return 1

    log("2) Comprobando puertos")
    if port_busy(args.http_port):
        log(f"  El puerto {args.http_port} ya esta ocupado (¿webapp ya corriendo?)")
        if wait_http(args.http_port, 5):
            log("  Responde correctamente: no hace falta arrancar otra.")
            return 0
        log("  Ocupado pero sin responder: se liberara.")
    if not args.no_free:
        # Solo si el usuario lo pide: por defecto NO se toca ningun proceso
        # (el bug anterior mataba al propio lanzador).
        if args.free_com11:
            log("  liberando COM11 (peticion explicita)")
            free_com11(skip_pids={os.getpid()})
        else:
            log("  no se libera nada (usa --free-com11 si el puerto esta ocupado)")

    log("3) Arrancando la webapp")
    cmd = [str(PY), "-m", "src.web.app",
           "--port", args.port,
           "--http-port", str(args.http_port),
           "--threshold", str(args.threshold),
           "--wifi-ssid", args.wifi_ssid,
           "--max-attempts", str(args.max_attempts)]
    if args.device_ip:
        cmd += ["--device-ip", args.device_ip]

    while True:
        proc = subprocess.Popen(cmd, cwd=str(ROOT))
        log(f"  PID {proc.pid}; esperando a que responda…")

        log("4) Verificando que responde de verdad")
        if wait_http(args.http_port, 60):
            log(f"  LISTO -> http://127.0.0.1:{args.http_port}/")
            log("  (Ctrl+C para detener)")
        else:
            log("  AVISO: el puerto abre pero /api/status no responde.")
            log("         Revisa el log de arriba: puede ser la camara.")

        if not args.watch:
            try:
                proc.wait()
            except KeyboardInterrupt:
                log("detenido por el usuario")
                proc.terminate()
                break
            log(f"La webapp termino con codigo {proc.returncode}")
            return proc.returncode or 0

        # Modo vigilancia
        try:
            while proc.poll() is None:
                time.sleep(2)
        except KeyboardInterrupt:
            log("detenido por el usuario")
            proc.terminate()
            break
        log(f"La webapp murio (codigo {proc.returncode}); reiniciando en 5 s…")
        time.sleep(5)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())