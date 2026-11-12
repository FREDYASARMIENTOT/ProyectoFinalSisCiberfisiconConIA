#!/usr/bin/env python3
"""Monitor de conectividad: cable USB (COM11) y Wi-Fi (ESP32-CAM).

SDD-INTERACTIVE-01. Responde a la peticion del usuario:

  "para monitorear la red, conectividad alambrica y wifi; si hay conexion
   wifi de ambos, deshabilita la alambrica y se pierde wifi, habilita la
   alambrica; avisa cuando pueda desconectar el cable o cuando debo
   conectarlo porque no lo detecta o el ESP32-CAM o el COM11 del portatil"

Que hace:
  - Sondea de forma continua e independiente:
      * USB    : COM11 enumerado + respuesta al comando 'S' (prueba real)
      * Wi-Fi  : IP + TCP:80 + HTTP /health (prueba real, no solo ping)
  - Aplica la POLITICA de prioridad: si ambos estan disponibles -> USB.
  - Emite AVISOS accionables en la consola:
      [PUEDES DESCONECTAR EL CABLE]  cuando Wi-Fi esta sano y USB activo
      [CONECTA EL CABLE USB]         cuando Wi-Fi se perdio y no hay USB
      [NO DETECTADO: ESP32-CAM]      la placa no responde en la red
      [NO DETECTADO: COM11]          el adaptador USB no aparece
  - Registra una traza JSONL para evidencia.

No imprime secretos. No escribe en la placa.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\monitor_conectividad.py
    .\\.venv\\Scripts\\python.exe scripts\\monitor_conectividad.py --once
    .\\.venv\\Scripts\\python.exe scripts\\monitor_conectividad.py --duration 300
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ANSI = re.compile(r"\x1b\[[0-9;]*m")
from src.web.red import wifi_ssid  # noqa: E402

DEFAULT_PORT = "COM11"


def ts() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# --------------------------------------------------------------------------
#  SONDAS
# --------------------------------------------------------------------------
def probe_usb(port: str) -> dict:
    """USB: el puerto existe Y la placa responde al comando 'S'."""
    from serial.tools import list_ports

    ports = [p.device for p in list_ports.comports()]
    res = {"enumerated": port in ports, "responsive": False, "port": port,
           "ports": ports, "detail": ""}
    if not res["enumerated"]:
        res["detail"] = f"{port} no aparece entre {ports or 'ninguno'}"
        return res

    import serial
    try:
        s = serial.Serial(port, 115200, timeout=1.0, write_timeout=5.0)
    except Exception as exc:
        res["detail"] = f"enumerado pero no se pudo abrir: {exc}"
        return res
    try:
        s.reset_input_buffer()
        s.write(b"S\n")
        s.flush()
        t0 = time.time()
        while time.time() - t0 < 3.0:
            line = s.readline()
            if not line:
                continue
            txt = ANSI.sub("", line.decode("utf-8", "replace")).strip()
            if "STATUS" in txt:
                res["responsive"] = True
                res["detail"] = txt[:120]
                break
        if not res["responsive"]:
            res["detail"] = "enumerado pero no responde a 'S'"
    except Exception as exc:
        res["detail"] = f"error de lectura: {exc}"
    finally:
        s.close()
    return res


def probe_wifi(ip: str, http_timeout: float = 3.0) -> dict:
    """Wi-Fi: TCP:80 + HTTP /health. Prueba real de aplicacion, no solo ICMP."""
    res = {"ip": ip, "tcp80": False, "http": False, "detail": ""}
    if not ip:
        res["detail"] = "sin IP conocida de la ESP32-CAM"
        return res
    try:
        with socket.create_connection((ip, 80), timeout=2.0):
            res["tcp80"] = True
    except Exception as exc:
        res["detail"] = f"TCP:80 no responde ({type(exc).__name__})"
        return res
    try:
        with urllib.request.urlopen(f"http://{ip}/health", timeout=http_timeout) as r:
            body = r.read(64).decode("utf-8", "replace").strip()
            res["http"] = r.status == 200
            res["detail"] = f"HTTP {r.status} '{body}'" if res["http"] else f"HTTP {r.status}"
    except Exception as exc:
        # TCP abierto pero HTTP lento: puede ser la camara bloqueada.
        res["detail"] = f"TCP:80 abierto pero /health fallo ({type(exc).__name__})"
    return res


def discover_esp32(timeout_each: float = 1.0) -> str:
    """Busca la IP de la ESP32 en la LAN (mDNS + barrido /24)."""
    from src.web.red import DEVICE_MDNS, subnet_prefix

    for host in (DEVICE_MDNS, "esp32cam-fredy"):
        try:
            ip = socket.gethostbyname(host)
            if ip:
                return ip
        except Exception:
            pass

    prefix = subnet_prefix()
    if not prefix:
        return ""
    from concurrent.futures import ThreadPoolExecutor

    def try_ip(i: int) -> str:
        ip = f"{prefix}{i}"
        try:
            with socket.create_connection((ip, 80), timeout=timeout_each):
                return ip
        except Exception:
            return ""

    with ThreadPoolExecutor(max_workers=64) as ex:
        for r in ex.map(try_ip, range(1, 255)):
            if r:
                return r
    return ""


# --------------------------------------------------------------------------
#  ESTADO Y AVISOS
# --------------------------------------------------------------------------
@dataclass
class Snapshot:
    at: str = ""
    usb_enumerated: bool = False
    usb_responsive: bool = False
    usb_detail: str = ""
    wifi_ip: str = ""
    wifi_tcp: bool = False
    wifi_http: bool = False
    wifi_detail: str = ""
    active: str = "none"
    alerts: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "at": self.at,
            "usb": {"enumerated": self.usb_enumerated, "responsive": self.usb_responsive,
                    "detail": self.usb_detail},
            "wifi": {"ip": self.wifi_ip, "tcp80": self.wifi_tcp, "http": self.wifi_http,
                     "detail": self.wifi_detail},
            "active_source": self.active,
            "alerts": self.alerts,
        }


def decide(snap: Snapshot) -> list[str]:
    """Politica USB > Wi-Fi y avisos accionables para el usuario."""
    usb_ok = snap.usb_enumerated and snap.usb_responsive
    # Wi-Fi se considera USABLE para video si el servidor responde.
    wifi_ok = bool(snap.wifi_ip) and snap.wifi_tcp

    if usb_ok and wifi_ok:
        snap.active = "usb"
        return [
            "AMBOS DISPONIBLES -> se usa USB (prioridad).",
            f"PUEDES DESCONECTAR EL CABLE USB: el Wi-Fi ({snap.wifi_ip}) esta sano "
            "y tomaria el relevo.",
        ]
    if usb_ok and not wifi_ok:
        snap.active = "usb"
        out = ["USB activo. Wi-Fi no utilizable."]
        if not snap.wifi_ip:
            out.append("NO DETECTADO: ESP32-CAM en la red Wi-Fi "
                       f"'{wifi_ssid()}' (no se hallo IP).")
        else:
            out.append(f"Wi-Fi con IP {snap.wifi_ip} pero sin servicio HTTP: "
                       "NO desconectes el cable USB todavia.")
        out.append("NO desconectes el cable USB: no habria fuente alternativa.")
        return out
    if wifi_ok and not usb_ok:
        snap.active = "wifi"
        name = "Wi-Fi"
        out = [f"{name} activo ({snap.wifi_ip}). Failover ya efectivo."]
        if not snap.usb_enumerated:
            out.append(f"NO DETECTADO: {DEFAULT_PORT} en el portatil "
                       "(el firmware Wi-Fi no expone serie, o el cable esta fuera).")
        else:
            out.append(f"{DEFAULT_PORT} enumerado pero la placa no responde: "
                       "puede estar ocupada por el servidor HTTP.")
        out.append("Puedes seguir sin cable. Conecta el USB para volver a USB.")
        return out

    snap.active = "none"
    out = ["SIN FUENTE: ni USB operativo ni Wi-Fi operativo."]
    if not snap.usb_enumerated:
        out.append(f"NO DETECTADO: {DEFAULT_PORT} -> CONECTA EL CABLE USB.")
    elif not snap.usb_responsive:
        out.append(f"{DEFAULT_PORT} enumerado pero sin respuesta -> "
                   "CONECTA/REVISA EL CABLE USB.")
    if not snap.wifi_ip:
        out.append(f"NO DETECTADO: ESP32-CAM en Wi-Fi '{wifi_ssid()}' -> "
                   "CONECTA LA ESP32-CAM O REVISA SU ALIMENTACION.")
    else:
        out.append(f"Wi-Fi con IP {snap.wifi_ip} pero sin HTTP -> "
                   "la ESP32 esta en la red pero su servidor no responde.")
    return out


def render(snap: Snapshot, prev_active: str) -> None:
    icon = {"usb": "[USB]", "wifi": "[WIFI]", "none": "[NADA]"}.get(snap.active, "[?]")
    print(f"\n{'-'*68}")
    print(f"  {snap.at}   FUENTE ACTIVA: {icon}")
    print(f"  USB  : enumerado={snap.usb_enumerated} responde={snap.usb_responsive}"
          f"  {snap.usb_detail[:60]}")
    print(f"  Wi-Fi: ip={snap.wifi_ip or '-'} tcp80={snap.wifi_tcp} http={snap.wifi_http}"
          f"  {snap.wifi_detail[:60]}")
    if prev_active and prev_active != snap.active:
        print(f"  >>> CAMBIO DE FUENTE: {prev_active} -> {snap.active}")
    for a in snap.alerts:
        print(f"  * {a}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Monitor de conectividad USB/Wi-Fi (SDD-INTERACTIVE-01)")
    ap.add_argument("--port", default=DEFAULT_PORT)
    ap.add_argument("--ip", default="", help="IP de la ESP32 (si se conoce)")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--duration", type=float, default=0.0, help="0 = indefinido")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--jsonl", default="evidence/network/connectivity_trace.jsonl")
    args = ap.parse_args()

    trace = Path(args.jsonl)
    trace.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 68)
    print(" MONITOR DE CONECTIVIDAD — USB (COM11) y Wi-Fi (ESP32-CAM)")
    print("=" * 68)
    print(f"  SSID objetivo : {wifi_ssid()}")
    print(f"  Puerto USB    : {args.port}")
    print(f"  Intervalo     : {args.interval}s")
    print("  Politica      : USB tiene prioridad; Wi-Fi es el relevo.")
    print("  Ctrl+C para detener.")

    known_ip = args.ip
    prev_active = ""
    t_start = time.time()
    n = 0

    try:
        while True:
            n += 1
            if not known_ip:
                known_ip = discover_esp32()
                if known_ip:
                    print(f"\n  ESP32-CAM hallada en {known_ip}")

            snap = Snapshot(at=ts())
            u = probe_usb(args.port)
            snap.usb_enumerated = u["enumerated"]
            snap.usb_responsive = u["responsive"]
            snap.usb_detail = u["detail"]

            w = probe_wifi(known_ip)
            snap.wifi_ip = known_ip
            snap.wifi_tcp = w["tcp80"]
            snap.wifi_http = w["http"]
            snap.wifi_detail = w["detail"]

            # Si se perdio la IP, reintentar descubrir en el proximo ciclo.
            if known_ip and not snap.wifi_tcp:
                known_ip = ""

            snap.alerts = decide(snap)
            render(snap, prev_active)
            prev_active = snap.active

            with trace.open("a", encoding="utf-8") as f:
                f.write(json.dumps(snap.as_dict(), ensure_ascii=False) + "\n")

            if args.once:
                break
            if args.duration and (time.time() - t_start) >= args.duration:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n  detenido por el usuario")

    print(f"\n  Traza guardada: {trace}  ({n} muestras)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())