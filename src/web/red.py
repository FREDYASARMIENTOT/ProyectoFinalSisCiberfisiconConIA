"""Configuracion de red del proyecto — SSID y descubrimiento de la ESP32-CAM.

El nombre de la Wi-Fi se define AQUI, en una sola variable, y se reutiliza en:
  - el banner de inicio (scripts/start_local.ps1)
  - la webapp (notificacion "conecta la ESP32-CAM")
  - el firmware (config/secrets.h debe usar el MISMO SSID)

El SSID se puede sobrescribir con la variable de entorno WIFI_SSID o con
`--wifi-ssid`, sin tocar el codigo.
"""

from __future__ import annotations

import os
import re
import socket
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# --- LA VARIABLE DE LA WIFI -------------------------------------------------
WIFI_SSID_DEFAULT = "Sarmiroa"

# Nombre de host que el firmware se asigna (WiFi.setHostname(DEVICE_ID)).
DEVICE_HOSTNAME = "esp32cam-fredy"
DEVICE_MDNS = "esp32cam-fredy.local"

# Puertos donde buscar el stream de la ESP32.
PROBE_PATHS = ("/health", "/api/status")
STREAM_PATH = "/mjpeg"


def wifi_ssid() -> str:
    """SSID activo: variable de entorno > secrets.h > valor por defecto."""
    env = os.environ.get("WIFI_SSID", "").strip()
    if env:
        return env
    from_secrets = read_ssid_from_secrets()
    return from_secrets or WIFI_SSID_DEFAULT


def read_ssid_from_secrets() -> str:
    """Lee WIFI_SSID de config/secrets.h si existe."""
    p = ROOT / "config" / "secrets.h"
    if not p.exists():
        return ""
    try:
        m = re.search(r'#define\s+WIFI_SSID\s+"([^"]*)"', p.read_text(encoding="utf-8", errors="replace"))
        return m.group(1).strip() if m else ""
    except Exception:
        return ""


def local_ips() -> list[str]:
    """IPv4 de este PC en la LAN, para deducir la subred."""
    ips: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip.startswith(("192.168.", "10.", "172.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return ips


def subnet_prefix() -> str:
    """Prefijo /24 mas probable, p.ej. '192.168.1.'."""
    ips = local_ips()
    if not ips:
        return ""
    return ips[0].rsplit(".", 1)[0] + "."


@dataclass
class DeviceProbe:
    """Resultado de buscar la ESP32-CAM en la red."""

    found: bool
    ip: str = ""
    url: str = ""
    rtsp_or_mjpeg: str = ""
    detail: str = ""
    candidates_tried: int = 0
    how: str = ""

    def as_dict(self) -> dict:
        return {
            "found": self.found,
            "ip": self.ip,
            "url": self.url,
            "detail": self.detail,
            "candidates_tried": self.candidates_tried,
            "how": self.how,
        }


def _probe_host(ip: str, timeout: float = 0.9) -> DeviceProbe | None:
    """Comprueba si en `ip` hay una ESP32-CAM sirviendo /health o /api/status."""
    for path in PROBE_PATHS:
        url = f"http://{ip}{path}"
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                body = r.read(400).decode("utf-8", "replace")
                if r.status == 200 and ("OK" in body or "device_id" in body or "esp32" in body.lower()):
                    return DeviceProbe(True, ip=ip, url=f"http://{ip}{STREAM_PATH}",
                                       detail=body.strip()[:200], how=f"HTTP {path}")
        except Exception:
            continue
    return None


def discover_device(extra_hosts: list[str] | None = None, sweep: bool = True,
                    max_wait_s: float = 8.0) -> DeviceProbe:
    """Busca la ESP32-CAM en la LAN.

    Orden de intentos (de mas rapido a mas lento):
      1. mDNS  (esp32cam-fredy.local)
      2. Hosts indicados por el usuario (p.ej. IP fija)
      3. Barrido del /24 local en paralelo
    """
    t0 = time.time()
    tried = 0
    hosts: list[str] = []

    # 1. mDNS
    for host in (DEVICE_MDNS, DEVICE_HOSTNAME):
        tried += 1
        try:
            ip = socket.gethostbyname(host)
            if ip:
                hosts.append(ip)
        except Exception:
            pass

    # 2. Hosts explicitos
    for h in (extra_hosts or []):
        if h and h not in hosts:
            hosts.append(h)

    for ip in hosts:
        tried += 1
        p = _probe_host(ip)
        if p:
            p.candidates_tried = tried
            p.how = p.how or "mDNS"
            return p

    # 3. Barrido del /24
    if sweep:
        prefix = subnet_prefix()
        if prefix:
            from concurrent.futures import ThreadPoolExecutor
            ips = [f"{prefix}{i}" for i in range(1, 255)]
            with ThreadPoolExecutor(max_workers=64) as ex:
                for res in ex.map(lambda i: _probe_host(i, 0.6), ips):
                    tried += 1
                    if res:
                        res.candidates_tried = tried
                        res.how = "barrido /24"
                        return res

    return DeviceProbe(
        False,
        detail=(f"No se encontro la ESP32-CAM en la red. SSID configurado: "
                f"'{wifi_ssid()}'. Verifica que la placa este encendida y en la "
                f"misma red."),
        candidates_tried=tried,
    )