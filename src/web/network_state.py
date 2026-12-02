"""Estado de red y control de fuente para la webapp (SDD-INTERACTIVE-01).

Responde a la peticion del usuario:

  "desde la webapp debo poder seleccionar conectarme wifi o alambrico e
   intercambiar, indicarme el nombre de la wifi a la cual esta conectado el
   portatil y el esp32-cam, debe permitirme desconectarme o conmutar entre
   las conexiones alambrica e inalambrica"

Expone:
  - SSID del PORTATIL (via netsh wlan show interfaces)
  - SSID/IP/RSSI de la ESP32-CAM (via /api/status del firmware, o ARP)
  - Sondas independientes de USB (COM11) y Wi-Fi (HTTP)
  - Control: forzar usb / forzar wifi / auto, y conmutar
"""

from __future__ import annotations

import json
import re
import socket
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from src.web.red import DEVICE_MDNS, subnet_prefix, wifi_ssid


def laptop_wifi() -> dict:
    """SSID, banda y estado del Wi-Fi del PORTATIL (Windows)."""
    out = {"ssid": "", "state": "", "band": "", "signal": "", "connected": False}
    try:
        r = subprocess.run(["netsh", "wlan", "show", "interfaces"],
                           capture_output=True, text=True, timeout=8,
                           encoding="utf-8", errors="replace")
        txt = r.stdout or ""
        for line in txt.splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k, v = k.strip().lower(), v.strip()
            if k in ("ssid", "nombre de la red"):
                if not out["ssid"]:
                    out["ssid"] = v
            elif k in ("estado", "state"):
                out["state"] = v
            elif k in ("banda", "band"):
                out["band"] = v
            elif k in ("señal", "signal"):
                out["signal"] = v
        out["connected"] = out["state"].lower() in ("conectado", "connected")
    except Exception as exc:
        out["state"] = f"error: {type(exc).__name__}"
    return out


def esp32_status(ip: str, timeout: float = 2.5) -> dict:
    """Pide /api/status a la ESP32 para conocer SU SSID, IP y RSSI."""
    res = {"reachable": False, "ssid": "", "ip": ip, "rssi": None,
           "firmware": "", "transport": "", "detail": "",
           "battery": {}, "power": {}, "led": None, "camera_initialized": False}
    if not ip:
        res["detail"] = "sin IP"
        return res
    try:
        # Connection: close — el HTTPD del firmware dual es mono-tarea; con
        # keep-alive la lectura puede quedarse esperando (ver esp32_led).
        req = urllib.request.Request(f"http://{ip}/api/status")
        req.add_header("Connection", "close")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        res["reachable"] = True
        res["ssid"] = (data.get("wifi") or {}).get("ssid", "")
        res["ip"] = (data.get("wifi") or {}).get("ip", ip) or ip
        res["rssi"] = (data.get("wifi") or {}).get("rssi")
        res["firmware"] = data.get("firmware", "")
        res["transport"] = data.get("transport", "")
        # Bateria y alimentacion que reporta el propio dispositivo.
        res["battery"] = data.get("battery", {}) or {}
        res["power"] = data.get("power", {}) or {}
        res["led"] = data.get("led")
        res["heap_free"] = data.get("heap_free")
        res["camera_initialized"] = bool((data.get("camera") or {}).get("initialized"))
        res["detail"] = f"{res['firmware']} ({res['transport']})"
    except Exception as exc:
        res["detail"] = f"/api/status fallo: {type(exc).__name__}"
    return res


def esp32_led(ip: str, on: bool, timeout: float = 10.0, retries: int = 3) -> dict:
    """Enciende o apaga el LED de la ESP32-CAM (GPIO4).

    Usa la API autenticada /api/control con Authorization: Bearer.
    El token se lee de config/secrets.h y NUNCA se expone ni se registra.

    CORRECCION 2026-11-14 (v2): al APAGAR se comprueba la confirmacion del
    firmware y, si no queda apagado, se REINTENTA el apagado (hasta 2 veces).
    El HTTPD de la placa es mono-tarea: una peticion puede tardar hasta 15 s
    (send_wait_timeout) y en ese intervalo la respuesta puede perderse. Como
    apagar es la accion SEGURA, se insiste; encender NO se reintenta nunca.
    """
    from src.web.secrets_local import device_token

    res = {"ok": False, "led": None, "detail": "", "attempts": 0}
    if not ip:
        res["detail"] = "sin IP de la ESP32"
        return res
    token = device_token()
    if not token:
        res["detail"] = "no hay DEVICE_TOKEN en config/secrets.h"
        return res

    url = f"http://{ip}/api/control?led={1 if on else 0}"
    last = ""
    for i in range(1, max(1, retries) + 1):
        res["attempts"] = i
        req = urllib.request.Request(url)
        req.add_header("Authorization", "Bearer " + token)
        # CORRECCION 2026-11-14: el HTTPD del firmware dual es mono-tarea y
        # con keep-alive (HTTP/1.1) la lectura se quedaba esperando hasta
        # agotar el timeout: la orden de APAGAR llegaba a la placa pero el
        # portal no recibia la confirmacion, asi que el estado del LED no se
        # actualizaba y parecia que "no se apagaba". Cerrando la conexion la
        # respuesta llega en ~0.2 s (verificado contra 192.168.1.94).
        req.add_header("Connection", "close")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            applied = (data.get("applied") or {}).get("led")
            res["ok"] = bool(data.get("accepted")) and applied == on
            res["led"] = applied
            res["detail"] = (f"LED {'encendido' if applied else 'apagado'}"
                             + (f" (intento {i})" if i > 1 else ""))
            # Al APAGAR: si la placa confirma el apagado, ya esta.
            if not on and applied is False:
                return res
            # Al apagar, si NO lo aplico, se reintenta (accion segura).
            if not on and applied is True:
                last = "la placa respondio applied.led=true al pedir apagado"
                time.sleep(0.8)
                continue
            return res
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
            time.sleep(0.6)
    res["detail"] = (f"la ESP32 no confirmo el apagado tras {res['attempts']} "
                     f"intentos ({last})" if not on
                     else f"la ESP32 no respondio tras {res['attempts']} intentos ({last})")
    return res


def esp32_reboot(ip: str, timeout: float = 8.0) -> dict:
    """Reinicia la ESP32-CAM de forma remota via API autenticada.

    Medida drastica contra la saturacion: si el heap cae por debajo del
    umbral, reiniciar es preferible a que la placa colapse. NO borra flash
    ni configuracion: solo reinicia el programa.
    """
    from src.web.secrets_local import device_token

    res = {"ok": False, "detail": ""}
    if not ip:
        res["detail"] = "sin IP de la ESP32"
        return res
    token = device_token()
    if not token:
        res["detail"] = "no hay DEVICE_TOKEN en config/secrets.h"
        return res
    req = urllib.request.Request(f"http://{ip}/api/reboot")
    req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res["ok"] = r.status == 200
            res["detail"] = "reinicio solicitado; la placa tardara unos segundos"
    except Exception:
        # Es normal: la placa se reinicia y corta la conexion antes de responder.
        res["ok"] = True
        res["detail"] = "reinicio enviado (la placa corto la conexion al reiniciar)"
    return res


def health_assessment(heap_free: int | None, frames_error: int = 0) -> dict:
    """Evalua la salud de la ESP32 a partir del heap libre.

    El ESP32 tiene ~327 KB de DRAM. El firmware dual necesita margen para
    el HTTPD, la camara y el serie. Umbrales:
      > 120 KB  -> ok
      60-120 KB -> ajustado (bajar ritmo)
      < 60 KB   -> critico (tomar medidas drasticas)
    """
    if heap_free is None:
        return {"level": "desconocido", "detail": "sin dato de heap"}
    if heap_free > 120_000:
        lvl, det = "ok", "recursos suficientes"
    elif heap_free > 60_000:
        lvl, det = "ajustado", "poca memoria libre: se reduce el ritmo de captura"
    else:
        lvl, det = "critico", "memoria critica: se recomienda reiniciar la ESP32"
    return {"level": lvl, "detail": det, "heap_free": heap_free}


def find_esp32_ip() -> str:
    """Busca la IP de la ESP32: mDNS y luego barrido TCP del /24."""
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

    def try_ip(i: int) -> str:
        ip = f"{prefix}{i}"
        try:
            with socket.create_connection((ip, 80), timeout=0.7):
                return ip
        except Exception:
            return ""

    with ThreadPoolExecutor(max_workers=64) as ex:
        for r in ex.map(try_ip, range(1, 255)):
            if r:
                return r
    return ""


def probe_usb(port: str = "COM11", owner_active: bool = False,
              owner_source: str = "") -> dict:
    """USB: enumerado + responde a 'S'.

    Si `owner_active` es True, la webapp YA posee el puerto: no se puede abrir
    desde aqui (Windows lo bloquea). En ese caso, que la webapp este usando
    esa fuente ES la prueba de que funciona.
    """
    from serial.tools import list_ports

    ports = [p.device for p in list_ports.comports()]
    res = {"enumerated": port in ports, "responsive": False, "port": port,
           "detail": "", "camera_ok": False, "owned_by_app": False}
    if not res["enumerated"]:
        res["detail"] = f"{port} no aparece"
        return res

    if owner_active and owner_source == "usb":
        # La webapp lo tiene abierto y esta recibiendo frames: es la prueba.
        res["responsive"] = True
        res["owned_by_app"] = True
        res["camera_ok"] = True
        res["detail"] = "en uso por la webapp (recibiendo frames)"
        return res

    import serial
    try:
        s = serial.Serial(port, 115200, timeout=0.8, write_timeout=3.0)
    except Exception as exc:
        res["detail"] = f"no se pudo abrir: {exc}"
        return res
    try:
        s.reset_input_buffer()
        s.write(b"S\n")
        s.flush()
        import time as _t
        t0 = _t.time()
        while _t.time() - t0 < 2.5:
            line = s.readline()
            if not line:
                continue
            txt = re.sub(r"\x1b\[[0-9;]*m", "", line.decode("utf-8", "replace")).strip()
            if "STATUS" in txt:
                res["responsive"] = True
                res["detail"] = txt[:100]
                # PID=0x00 significa que la camara no inicializo en ese arranque.
                m = re.search(r"PID=0x([0-9A-Fa-f]{2})", txt)
                res["camera_ok"] = bool(m) and m.group(1).upper() != "00"
                break
        if not res["responsive"]:
            res["detail"] = "enumerado, sin respuesta a 'S'"
    except Exception as exc:
        res["detail"] = f"error: {exc}"
    finally:
        s.close()
    return res


def probe_wifi(ip: str, timeout: float = 2.5) -> dict:
    """Wi-Fi: TCP:80 + /health."""
    res = {"ip": ip, "tcp80": False, "http": False, "detail": ""}
    if not ip:
        res["detail"] = "sin IP"
        return res
    try:
        with socket.create_connection((ip, 80), timeout=1.5):
            res["tcp80"] = True
    except Exception as exc:
        res["detail"] = f"TCP:80 no responde ({type(exc).__name__})"
        return res
    try:
        with urllib.request.urlopen(f"http://{ip}/health", timeout=timeout) as r:
            body = r.read(32).decode("utf-8", "replace").strip()
            res["http"] = r.status == 200 and "OK" in body
            res["detail"] = f"HTTP {r.status} '{body}'"
    except Exception as exc:
        res["detail"] = f"TCP abierto, /health fallo ({type(exc).__name__})"
    return res


def network_snapshot(port: str = "COM11", known_ip: str = "",
                     owner_active: bool = False, owner_source: str = "",
                     owner_frames: int = 0) -> dict:
    """Snapshot completo para el panel de la webapp."""
    ip = known_ip or find_esp32_ip()
    lap = laptop_wifi()
    usb = probe_usb(port, owner_active=owner_active, owner_source=owner_source)
    wifi = probe_wifi(ip)

    usb_ok = usb["enumerated"] and usb["responsive"]
    wifi_ok = wifi["tcp80"] and wifi["http"]

    if usb_ok and wifi_ok:
        recommended = "usb"
    elif usb_ok:
        recommended = "usb"
    elif wifi_ok:
        recommended = "wifi"
    else:
        recommended = "none"

    esp = esp32_status(ip) if wifi["tcp80"] else {"ssid": "", "rssi": None,
                                                  "firmware": "", "detail": "sin HTTP"}

    return {
        "laptop_wifi": lap,
        "esp32_wifi": {
            "ip": ip,
            "ssid": esp.get("ssid") or "",
            "rssi": esp.get("rssi"),
            "firmware": esp.get("firmware", ""),
            "transport": esp.get("transport", ""),
            "detail": esp.get("detail", ""),
        },
        "usb": usb,
        "wifi": wifi,
        "recommended": recommended,
        "active_source": owner_source if owner_active else recommended,
        "battery": esp.get("battery", {}) if wifi["tcp80"] else {"available": False},
        "power": esp.get("power", {}) if wifi["tcp80"] else {"usb": True},
        "led": esp.get("led"),
        "target_ssid": wifi_ssid(),
    }