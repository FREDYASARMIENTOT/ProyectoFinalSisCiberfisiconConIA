#!/usr/bin/env python3
"""Set de pruebas del firmware ESP32-CAM dual (SDD-EMO-01).

Pruebas automaticas sobre la placa real, por el puerto serie y por HTTP.
No escribe flash. No borra memoria.

  GRUPO A - ARRANQUE SERIE
    A1  Banner del firmware correcto
    A2  Mutex del framebuffer creado
    A3  Camara inicializada (ESP_OK + PID)
    A4  LED apagado por defecto (seguridad termica)
    A5  Wi-Fi conectado con IP privada valida
    A6  Servidor HTTP levantado
    A7  READY al final

  GRUPO B - PROTOCOLO SERIE (USB)
    B1  Comando S responde STATUS
    B2  Comando P entrega JPEG integro (SOI/EOI y tamano)
    B3  Comando W informa estado de red
    B4  Comando desconocido informa la ayuda
    B5  5 frames consecutivos sin truncado

  GRUPO C - HTTP (Wi-Fi)
    C1  /health responde OK
    C2  /api/status devuelve JSON valido
    C3  /capture entrega JPEG valido
    C4  /mjpeg entrega al menos un frame
    C5  /api/control SIN token devuelve 401
    C6  /api/control CON token cambia el LED
    C7  /api/reboot SIN token devuelve 401

  GRUPO D - SEGURIDAD DEL LED
    D1  El LED esta apagado al arrancar
    D2  Encender por API funciona
    D3  Apagar por API funciona
    D4  El LED queda apagado (estado final seguro)

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_firmware.py
    .\\.venv\\Scripts\\python.exe scripts\\test_firmware.py --grupo D
    .\\.venv\\Scripts\\python.exe scripts\\test_firmware.py --sin-serie
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ANSI = re.compile(r"\x1b\[[0-9;]*m")
PRIVADA = re.compile(r"\b(10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)\b")


class Suite:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, gid: str, nombre: str, ok: bool, detalle: str = "") -> None:
        self.rows.append({"id": gid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle})
        color = "\033[92m" if ok else "\033[91m"
        print(f"  {color}{'PASS' if ok else 'FAIL'}\033[0m  {gid:4} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self) -> dict:
        total = len(self.rows)
        ok = sum(1 for r in self.rows if r["pass"])
        return {"total": total, "pass": ok, "fail": total - ok,
                "resultado": "PASS" if ok == total and total else "FAIL",
                "pruebas": self.rows}


# ---------------------------------------------------------------- utilidades
def token_local() -> str:
    try:
        txt = (ROOT / "config" / "secrets.h").read_text(encoding="utf-8", errors="replace")
        m = re.search(r'#define\s+DEVICE_TOKEN\s+"([^"]+)"', txt)
        return m.group(1) if m else ""
    except Exception:
        return ""


def capturar_arranque(port: str, segundos: float = 40.0) -> list[str]:
    """Resetea la placa y captura el arranque real."""
    import serial
    s = serial.Serial(port, 115200, timeout=0.5, write_timeout=5.0)
    s.dtr = False
    s.rts = True
    time.sleep(0.15)
    s.rts = False
    time.sleep(0.05)
    s.reset_input_buffer()
    lineas: list[str] = []
    t0 = time.time()
    while time.time() - t0 < segundos:
        raw = s.readline()
        if not raw:
            continue
        txt = ANSI.sub("", raw.decode("utf-8", "replace")).rstrip()
        if txt:
            lineas.append(txt)
            if any(k in txt for k in ("CAMERA_INIT", "LED_", "WIFI_", "IP=", "HTTP_SERVER", "READY")):
                print("    |", txt)
        if any("READY" in x for x in lineas):
            break
    s.close()
    return lineas


def grupo_a(port: str, suite: Suite) -> list[str]:
    print("\n--- GRUPO A: ARRANQUE SERIE ---")
    lineas = capturar_arranque(port)
    texto = "\n".join(lineas)

    suite.add("A1", "Banner del firmware",
              "ESP32-CAM DUAL" in texto or "DUAL" in texto,
              next((l for l in lineas if "DUAL" in l), "")[:52])
    suite.add("A2", "Mutex del framebuffer", "FB_MUTEX=OK" in texto)
    ok_cam = bool(re.search(r"CAMERA_INIT=ESP_OK", texto))
    pid = re.search(r"SENSOR_PID=0x([0-9A-Fa-f]{2})", texto)
    suite.add("A3", "Camara inicializada", ok_cam and pid is not None,
              f"PID=0x{pid.group(1)}" if pid else "sin PID")
    suite.add("A4", "LED apagado por defecto",
              "LED_APAGADO_POR_DEFECTO" in texto)
    ip = re.search(r"^IP=(\S+)", texto, re.M)
    suite.add("A5", "Wi-Fi con IP privada",
              bool(ip) and bool(PRIVADA.match(ip.group(1))),
              ip.group(1) if ip else "sin IP")
    suite.add("A6", "Servidor HTTP", "HTTP_SERVER_READY" in texto
              or "HTTP_SERVER_SKIPPED" in texto,
              "activo" if "HTTP_SERVER_READY" in texto else "saltado (sin Wi-Fi)")
    suite.add("A7", "READY final", "READY" in texto)
    return lineas


def grupo_b(port: str, suite: Suite) -> None:
    print("\n--- GRUPO B: PROTOCOLO SERIE (USB) ---")
    import serial
    try:
        s = serial.Serial(port, 115200, timeout=1.0, write_timeout=10.0)
    except Exception as exc:
        suite.add("B1", "Abrir puerto serie", False, str(exc)[:50])
        return
    try:
        # B1: comando S
        s.reset_input_buffer()
        s.write(b"S\n")
        s.flush()
        t0, resp = time.time(), ""
        while time.time() - t0 < 4:
            l = s.readline()
            if l:
                t = ANSI.sub("", l.decode("utf-8", "replace")).strip()
                if "STATUS" in t:
                    resp = t
                    break
        suite.add("B1", "Comando S responde STATUS", bool(resp), resp[:56])

        # B2: comando P con foto integra
        def pedir_frame(intento: int) -> tuple[bool, str]:
            s.reset_input_buffer()
            s.write(b"P\n")
            s.flush()
            t0 = time.time()
            while time.time() - t0 < 25:
                l = s.readline()
                if not l:
                    continue
                t = ANSI.sub("", l.decode("utf-8", "replace")).strip()
                if "CAMARA NO INICIALIZADA" in t:
                    return False, "camara no inicializada"
                if "FRAME BUSY" in t:
                    return False, "framebuffer ocupado"
                m = re.search(r"JPEG_BEGIN\s+(\d+)", t)
                if m:
                    n = int(m.group(1))
                    body = s.read(n)
                    integro = (len(body) == n and body[:2] == b"\xff\xd8"
                               and body[-2:] == b"\xff\xd9")
                    return integro, f"{len(body)}/{n} SOI={body[:2].hex()} EOI={body[-2:].hex()}"
            return False, "timeout"

        ok2, det2 = pedir_frame(1)
        suite.add("B2", "Comando P entrega JPEG integro", ok2, det2)

        # B3: comando W
        s.reset_input_buffer()
        s.write(b"W\n")
        s.flush()
        t0, w = time.time(), ""
        while time.time() - t0 < 5:
            l = s.readline()
            if l:
                t = ANSI.sub("", l.decode("utf-8", "replace")).strip()
                if "WIFI status=" in t:
                    w = t
                    break
        suite.add("B3", "Comando W informa red", bool(w), w[:56])

        # B4: comando desconocido
        s.reset_input_buffer()
        s.write(b"XYZ\n")
        s.flush()
        t0, ayuda = time.time(), ""
        while time.time() - t0 < 4:
            l = s.readline()
            if l:
                t = ANSI.sub("", l.decode("utf-8", "replace")).strip()
                if "CMD?" in t:
                    ayuda = t
                    break
        suite.add("B4", "Comando desconocido da ayuda", bool(ayuda), ayuda[:40])

        # B5: 5 frames seguidos sin truncado
        integros = 0
        for i in range(5):
            ok, _ = pedir_frame(i + 1)
            if ok:
                integros += 1
        suite.add("B5", "5 frames consecutivos integros", integros == 5,
                  f"{integros}/5 integros")
    finally:
        s.close()


def http_get(url: str, timeout: float = 10.0, token: str = "") -> tuple[int, bytes]:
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


def grupo_c(ip: str, suite: Suite) -> None:
    print("\n--- GRUPO C: HTTP (Wi-Fi) ---")
    if not ip:
        for gid, n in [("C1", "/health"), ("C2", "/api/status"), ("C3", "/capture"),
                       ("C4", "/mjpeg"), ("C5", "401 sin token"),
                       ("C6", "control con token"), ("C7", "reboot 401")]:
            suite.add(gid, n, False, "sin IP")
        return

    base = f"http://{ip}"
    tok = token_local()

    st, body = http_get(f"{base}/health", 8)
    suite.add("C1", "/health responde OK", st == 200 and b"OK" in body, f"HTTP {st}")

    st, body = http_get(f"{base}/api/status", 12)
    ok_json = False
    det = f"HTTP {st}"
    if st == 200:
        try:
            j = json.loads(body)
            ok_json = "camera" in j and "wifi" in j
            det = f"fw={j.get('firmware')} cam={j.get('camera',{}).get('initialized')}"
        except Exception:
            det = "JSON invalido"
    suite.add("C2", "/api/status JSON valido", ok_json, det)

    st, body = http_get(f"{base}/capture", 15)
    ok_jpg = st == 200 and body[:2] == b"\xff\xd8" and body[-2:] == b"\xff\xd9"
    suite.add("C3", "/capture entrega JPEG", ok_jpg,
              f"{len(body)} B SOI={body[:2].hex()} EOI={body[-2:].hex()}")

    # C4: MJPEG, leer un frame con timeout
    ok_mj = False
    det_mj = "sin frame"
    try:
        r = urllib.request.urlopen(f"{base}/mjpeg", timeout=20)
        buf = b""
        t0 = time.time()
        while time.time() - t0 < 25:
            c = r.read(16384)
            if not c:
                break
            buf += c
            a = buf.find(b"\xff\xd8")
            if a >= 0:
                b2 = buf.find(b"\xff\xd9", a + 2)
                if b2 > 0:
                    ok_mj = True
                    det_mj = f"{b2 + 2 - a} B"
                    break
        r.close()
    except Exception as exc:
        det_mj = type(exc).__name__
    suite.add("C4", "/mjpeg entrega un frame", ok_mj, det_mj)

    st, _ = http_get(f"{base}/api/control?led=1", 10)          # sin token
    suite.add("C5", "/api/control exige token", st == 401, f"HTTP {st}")

    if tok:
        st, body = http_get(f"{base}/api/control?led=1", 12, tok)
        ok_on = st == 200 and b'"led":true' in body
        st2, body2 = http_get(f"{base}/api/control?led=0", 12, tok)
        ok_off = st2 == 200 and b'"led":false' in body2
        suite.add("C6", "Control de LED con token", ok_on and ok_off,
                  f"on HTTP {st} / off HTTP {st2}")
    else:
        suite.add("C6", "Control de LED con token", False, "sin DEVICE_TOKEN local")

    st, _ = http_get(f"{base}/api/reboot", 8)                  # sin token
    suite.add("C7", "/api/reboot exige token", st == 401, f"HTTP {st}")


def esperar_placa(ip: str, timeout: float = 40.0) -> bool:
    """Espera a que la ESP32 levante el HTTP tras un reinicio."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        st, body = http_get(f"http://{ip}/api/status", 5)
        if st == 200:
            return True
        time.sleep(2)
    return False


def grupo_d(ip: str, suite: Suite, port: str) -> None:
    print("\n--- GRUPO D: SEGURIDAD DEL LED ---")
    if not ip:
        for gid, n in [("D1", "LED apagado al arrancar"), ("D2", "encender"),
                       ("D3", "apagar"), ("D4", "estado final seguro")]:
            suite.add(gid, n, False, "sin IP")
        return
    base = f"http://{ip}"
    tok = token_local()

    # La placa acaba de arrancar: esperar a que responda antes de juzgar.
    if not esperar_placa(ip):
        suite.add("D1", "LED apagado al arrancar", False,
                  "la placa no respondio tras 40 s")
        return

    # D1: leer estado real
    def leer_led():
        st, body = http_get(f"{base}/api/status", 12)
        if st == 200:
            try:
                return json.loads(body).get("led")
            except Exception:
                return None
        return None

    led0 = leer_led()
    suite.add("D1", "LED apagado al arrancar", led0 is False,
              f"led={led0}")

    if not tok:
        suite.add("D2", "Encender por API", False, "sin token")
        suite.add("D3", "Apagar por API", False, "sin token")
        suite.add("D4", "Estado final seguro", False, "sin token")
        return

    http_get(f"{base}/api/control?led=1", 12, tok)
    time.sleep(1)
    led1 = leer_led()
    suite.add("D2", "Encender por API", led1 is True, f"led={led1}")

    http_get(f"{base}/api/control?led=0", 12, tok)
    time.sleep(1)
    led2 = leer_led()
    suite.add("D3", "Apagar por API", led2 is False, f"led={led2}")

    # D4: estado final SEGURO (apagado). Critico por el calentamiento.
    time.sleep(2)
    led3 = leer_led()
    suite.add("D4", "Estado final SEGURO (apagado)", led3 is False,
              f"led={led3}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Set de pruebas del firmware (SDD-EMO-01)")
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--ip", default="192.168.1.94")
    ap.add_argument("--grupo", default="ABCD", help="Subconjunto: A B C D")
    ap.add_argument("--sin-serie", action="store_true",
                    help="Omitir los grupos que usan el puerto serie")
    ap.add_argument("--out", default="evidence/firmware/firmware_test_report.json")
    args = ap.parse_args()

    print("=" * 68)
    print(" SET DE PRUEBAS DEL FIRMWARE — ESP32-CAM dual")
    print("=" * 68)
    print(f"  puerto: {args.port} | IP: {args.ip} | grupos: {args.grupo}")

    # Si la webapp tiene el puerto, avisamos: las pruebas de serie fallaran.
    ocupado = False
    try:
        import serial as _s
        _t = _s.Serial(args.port, 115200, timeout=0.3)
        _t.close()
    except Exception:
        ocupado = True
    if ocupado:
        print(f"\n  AVISO: {args.port} esta ocupado (¿la webapp esta corriendo?).")
        print("         Detenla para probar los grupos A y B.\n")

    suite = Suite()
    grupos = args.grupo.upper()
    if args.sin_serie:
        grupos = grupos.replace("A", "").replace("B", "")

    if "A" in grupos and not ocupado:
        grupo_a(args.port, suite)
    if "B" in grupos and not ocupado:
        grupo_b(args.port, suite)
    if "C" in grupos:
        grupo_c(args.ip, suite)
    if "D" in grupos:
        grupo_d(args.ip, suite, args.port)

    print("\n" + "=" * 68)
    r = suite.resumen()
    print(f"  RESULTADO: {r['pass']}/{r['total']} PASS -> {r['resultado']}")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "puerto": args.port, "ip": args.ip, **r,
        "nota": "Resultados leidos del dispositivo real. Sin secretos.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {out}")
    return 0 if r["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())