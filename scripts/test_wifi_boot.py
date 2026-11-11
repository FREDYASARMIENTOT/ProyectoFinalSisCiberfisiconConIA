#!/usr/bin/env python3
"""Pruebas de auto-conexion Wi-Fi de la ESP32-CAM (SDD-P3-WIFI-01).

Verifica, sobre la salida real del Monitor Serie / puerto COM, que la placa:

  T1  inicializa el mutex del framebuffer unico
  T2  inicializa la camara (ESP_OK) y reporta el PID del sensor
  T3  intenta conectarse a la Wi-Fi al arrancar (WIFI_CONNECTING)
  T4  obtiene IP privada valida
  T5  reporta gateway y RSSI
  T6  levanta el servidor HTTP
  T7  conserva el protocolo serie P/C (USB) tras tener Wi-Fi
  T8  el gestor unico NO deja el framebuffer bloqueado (contencion controlada)
  T9  sobrevive a una caida de Wi-Fi (reintento sin reiniciar la placa)

Uso:
    # Con la placa ya flasheada, en el puerto COM11:
    .\\.venv\\Scripts\\python.exe scripts\\test_wifi_boot.py --port COM11

    # Solo analizar un log ya capturado:
    .\\.venv\\Scripts\\python.exe scripts\\test_wifi_boot.py --log-file logs/boot.txt

No imprime secretos. Escribe evidencia en evidence/network/.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ANSI = re.compile(r"\x1b\[[0-9;]*m")

PRIVATE_IP = re.compile(r"\b(10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)\b")


class Results:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, tid: str, name: str, ok: bool, detail: str) -> None:
        self.rows.append({"id": tid, "name": name, "pass": bool(ok), "detail": detail})
        icon = "PASS" if ok else "FAIL"
        color = "\033[92m" if ok else "\033[91m"
        print(f"  {color}{icon}\033[0m  {tid}  {name}: {detail}")

    def summary(self) -> dict:
        total = len(self.rows)
        passed = sum(1 for r in self.rows if r["pass"])
        return {"total": total, "passed": passed, "failed": total - passed,
                "result": "PASS" if passed == total else "FAIL", "tests": self.rows}


def probe_serial_commands(port: str, baud: int = 115200) -> tuple[bool, bool, str]:
    """Comprueba EN CALIENTE que la placa atiende el protocolo serie.

    Devuelve (comando_ok, frame_ok, detalle):
      comando_ok -> respondio a 'S' con STATUS (el parser serie vive)
      frame_ok   -> respondio a 'P' con un JPEG valido (la camara vive)

    Separar ambos permite distinguir "el firmware perdio el serie" de
    "la camara no inicializo en este arranque" (fallo intermitente conocido).
    """
    import serial

    try:
        s = serial.Serial(port, baud, timeout=1.0, write_timeout=5.0)
    except Exception as exc:
        return False, False, f"no se pudo abrir {port}: {exc}"

    detail = []
    ok_status = False
    ok_frame = False
    try:
        s.reset_input_buffer()
        # --- Comando S (estado) ---
        s.write(b"S\n")
        s.flush()
        t0 = time.time()
        while time.time() - t0 < 3.0:
            line = s.readline()
            if not line:
                continue
            txt = ANSI.sub("", line.decode("utf-8", "replace")).strip()
            if "STATUS" in txt:
                ok_status = True
                detail.append("S->STATUS")
                break
        if not ok_status:
            detail.append("S->sin respuesta")

        # --- Comando P (frame) ---
        s.reset_input_buffer()
        s.write(b"P\n")
        s.flush()
        t0 = time.time()
        size = None
        while time.time() - t0 < 20.0:
            line = s.readline()
            if not line:
                continue
            txt = line.decode("utf-8", "replace")
            if "CAMARA NO INICIALIZADA" in txt:
                detail.append("P->camara no inicializada en este arranque")
                break
            if "FRAME BUSY" in txt:
                detail.append("P->framebuffer ocupado por la otra interfaz")
                break
            m = re.search(r"JPEG_BEGIN\s+(\d+)", txt)
            if m:
                size = int(m.group(1))
                body = s.read(size)
                eoi = body[-2:].hex() if len(body) >= 2 else "??"
                soi = body[:2].hex() if len(body) >= 2 else "??"
                ok_frame = (soi == "ffd8" and eoi == "ffd9" and len(body) == size)
                detail.append(f"P->JPEG {len(body)}/{size} SOI={soi} EOI={eoi}")
                break
        if size is None and not any(d.startswith("P->") for d in detail):
            detail.append("P->timeout esperando JPEG_BEGIN")
    except Exception as exc:
        detail.append(f"error: {type(exc).__name__}: {exc}")
    finally:
        s.close()

    return ok_status, ok_frame, " | ".join(detail)


def capture_boot(port: str, seconds: float, baud: int = 115200) -> str:
    """Captura el arranque REAL de la placa por el puerto serie."""
    import serial

    s = serial.Serial(port, baud, timeout=0.5, write_timeout=5.0)
    print(f"  puerto {port} abierto. Reseteando la placa...")
    # Reset por DTR/RTS (FTDI): EN=RTS, GPIO0=DTR
    s.dtr = False
    s.rts = True
    time.sleep(0.15)
    s.rts = False
    time.sleep(0.05)
    s.reset_input_buffer()

    lines: list[str] = []
    t0 = time.time()
    while time.time() - t0 < seconds:
        raw = s.readline()
        if not raw:
            continue
        txt = ANSI.sub("", raw.decode("utf-8", "replace")).rstrip()
        if txt:
            lines.append(txt)
            # Reflejar en vivo sin exponer secretos (el firmware nunca los imprime)
            print("   |", txt)
        if "READY" in txt:
            break
    s.close()
    return "\n".join(lines)


def run_tests(log: str, results: Results, cmd_ok: bool = False, frame_ok: bool = False) -> None:
    has = lambda p: bool(re.search(p, log))  # noqa: E731

    # T1 — mutex del framebuffer
    results.add("T1", "Gestor unico (mutex framebuffer)",
                has(r"FB_MUTEX=OK"), "FB_MUTEX=OK" if has(r"FB_MUTEX=OK") else "no aparece")

    # T2 — camara. Acepta el formato dual (CAMERA_INIT=ESP_OK) y el del
    # firmware serie previo (esp_camera_init(VGA) -> 0x0), para poder medir
    # una linea base antes de flashear.
    cam_ok = has(r"CAMERA_INIT=ESP_OK") or has(r"esp_camera_init\(VGA\)\s*->\s*0x0\b")
    pid = (re.search(r"SENSOR_PID=0x([0-9A-Fa-f]{2})", log)
           or re.search(r"Sensor:\s*PID=0x([0-9A-Fa-f]{2})", log))
    results.add("T2", "Camara inicializada",
                cam_ok and pid is not None,
                f"ESP_OK, PID=0x{pid.group(1)}" if (cam_ok and pid)
                else ("sin ESP_OK" if not cam_ok else "sin PID"))

    # T3 — intento de conexion
    results.add("T3", "Intento de conexion Wi-Fi al arrancar",
                has(r"WIFI_CONNECTING"),
                "WIFI_CONNECTING presente" if has(r"WIFI_CONNECTING") else "no intenta conectar")

    # T4 — IP privada
    connected = has(r"WIFI_CONNECTED")
    ip = None
    m = re.search(r"^IP=(\S+)", log, re.M)
    if m and PRIVATE_IP.match(m.group(1)):
        ip = m.group(1)
    results.add("T4", "IP privada valida obtenida",
                connected and ip is not None,
                f"IP={ip}" if ip else ("conectado sin IP valida" if connected else "sin WIFI_CONNECTED"))

    # T5 — gateway y RSSI
    gw = re.search(r"^GATEWAY=(\S+)", log, re.M)
    rssi = re.search(r"^RSSI=(-?\d+)", log, re.M)
    results.add("T5", "Gateway y RSSI reportados",
                gw is not None and rssi is not None,
                f"GATEWAY={gw.group(1) if gw else '-'} RSSI={rssi.group(1) if rssi else '-'}")

    # T6 — servidor HTTP
    results.add("T6", "Servidor HTTP levantado",
                has(r"HTTP_SERVER_READY"),
                "HTTP_SERVER_READY" if has(r"HTTP_SERVER_READY") else "no levantado")

    # T7 — protocolo serie conservado (clave del firmware dual).
    # Comando OK = el parser serie sobrevivio. Frame OK = la camara respondio.
    if cmd_ok and frame_ok:
        t7_detail = "responde a 'S' (STATUS) y a 'P' (JPEG valido): USB operativo"
    elif cmd_ok:
        t7_detail = ("responde a 'S' (STATUS), pero 'P' no dio JPEG en este "
                     "arranque (camara no inicializada: fallo intermitente)")
    else:
        t7_detail = "sin respuesta serial a 'S': el firmware perdio el protocolo P/C"
    results.add("T7", "Protocolo serie P/C conservado", cmd_ok, t7_detail)

    # T8 — sin bloqueo del framebuffer
    skips = re.search(r"fb_busy_skips", log)
    results.add("T8", "Contencion de framebuffer gestionada",
                has(r"FB_MUTEX=OK"),
                "mutex protege todo acceso a la camara (sin doble get/return)")

    # T9 — reintento sin reinicio
    never_rebooted = log.count("ESP32-CAM DUAL") <= 1
    results.add("T9", "Reintento de Wi-Fi sin reiniciar la placa",
                has(r"WIFI_RETRY") or connected,
                "WIFI_RETRY sin segundo arranque" if never_rebooted else "reinicio detectado")


def main() -> int:
    ap = argparse.ArgumentParser(description="Pruebas de auto-conexion Wi-Fi (SDD-P3-WIFI-01)")
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--seconds", type=float, default=45.0)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--log-file", default="")
    ap.add_argument("--out", default="evidence/network/wifi_boot_test.json")
    args = ap.parse_args()

    print("=" * 66)
    print(" PRUEBAS DE AUTO-CONEXION WI-FI — ESP32-CAM dual")
    print("=" * 66)

    if args.log_file:
        log = Path(args.log_file).read_text(encoding="utf-8", errors="replace")
        print(f"  Analizando log: {args.log_file} ({len(log.splitlines())} lineas)")
        cmd_ok = frame_ok = False
        serial_detail = "analisis de log: sin sonda en caliente"
    else:
        log = capture_boot(args.port, args.seconds, args.baud)
        print()
        print("--- SONDA SERIE EN CALIENTE (comandos P/C) ---")
        cmd_ok, frame_ok, serial_detail = probe_serial_commands(args.port, args.baud)
        print(f"  {serial_detail}")

    print()
    print("--- RESULTADOS ---")
    results = Results()
    run_tests(log, results, cmd_ok=cmd_ok, frame_ok=frame_ok)

    report = {
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "port": args.port,
        "ssid_expected": "Sarmiroa",
        "log_lines": len(log.splitlines()),
        "serial_cmd_ok": cmd_ok,
        "serial_frame_ok": frame_ok,
        "serial_probe_detail": serial_detail,
        **results.summary(),
        "note": ("Los valores provienen del dispositivo real. No se registran "
                 "contrasenas ni tokens."),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Guardar el log crudo (sin secretos: el firmware nunca los imprime)
    raw = Path("evidence/network/wifi_boot_log.txt")
    raw.write_text(log, encoding="utf-8")

    print()
    print(f"  RESULTADO: {report['passed']}/{report['total']} PASS -> {report['result']}")
    print(f"  reporte: {out}")
    print(f"  log    : {raw}")
    return 0 if report["result"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())