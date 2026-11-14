"""Diagnostico USB de SOLO LECTURA (SDD-P4 Fase 1).

NO abre ningun puerto COM. No envia comandos. No reinicia nada.

Distingue los CUATRO niveles de validacion, sin confundirlos:
  N1 FTDI_DETECTADO       Windows enumera VID 0403 / PID 6001
  N2 COM_DISPONIBLE       existe un puerto COM asociado
  N3 DISPOSITIVO_VALIDADO el firmware responde (requiere abrir; opcional)
  N4 CAMARA_VALIDADA      camera.initialized=true + JPEG decodificable

Inspecciona ademas:
  - Adaptadores USB y estado PnP.
  - Controlador asociado.
  - Eventos recientes de conexion/desconexion (si el diario esta accesible).
  - Procesos que podrian ocupar el puerto (SIN terminarlos).
  - Estado del servidor local en el puerto 8000.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\diag_usb.py
    .\\.venv\\Scripts\\python.exe scripts\\diag_usb.py --nivel3 --ip 192.168.1.94
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.hardware import usb_detector  # noqa: E402


def ps(cmd: str, timeout: int = 25) -> str:
    """Ejecuta PowerShell de solo lectura y devuelve la salida."""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                           capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception as exc:
        return f"(error: {type(exc).__name__})"


def dispositivos_usb() -> list[dict]:
    """Adaptadores USB-serie presentes, con su estado PnP."""
    out = ""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance Win32_PnPEntity | "
             "Where-Object { $_.Name -match '\\(COM\\d+\\)' -or "
             "$_.DeviceID -match 'VID_0403' } | "
             "Select-Object Name,Status,DeviceID,Service | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=30)
        out = r.stdout or ""
        datos = json.loads(out) if out.strip() else []
        if isinstance(datos, dict):
            datos = [datos]
        return datos
    except Exception:
        return []


def eventos_recientes() -> list[str]:
    """Eventos PnP recientes de conexion/desconexion (solo lectura).

    Si el diario no es accesible sin privilegios, se informa sin fallar.
    """
    salida = ps(
        "Get-WinEvent -LogName 'Microsoft-Windows-Kernel-PnP/Configuration' "
        "-MaxEvents 12 -ErrorAction SilentlyContinue | "
        "Where-Object { $_.Message -match 'FTDI|USB Serial|0403' } | "
        "Select-Object -First 6 -ExpandProperty TimeCreated", timeout=30)
    if not salida or "error" in salida.lower():
        return []
    return [l.strip() for l in salida.splitlines() if l.strip()]


def procesos_relevantes() -> list[dict]:
    """Procesos que podrian ocupar COM o el puerto 8000. NO se terminan."""
    salida = ps(
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'python|javaw|arduino' } | "
        "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress",
        timeout=30)
    try:
        datos = json.loads(salida) if salida and not salida.startswith("(") else []
        if isinstance(datos, dict):
            datos = [datos]
    except Exception:
        datos = []
    out = []
    for d in datos:
        cmd = (d.get("CommandLine") or "")
        etiqueta = "otro"
        if "SisCiberfisico" in cmd and "src.web.app" in cmd:
            etiqueta = "SERVIDOR_WEB"
        elif "SisCiberfisico" in cmd:
            etiqueta = "PROYECTO_OTRO"
        elif "javaw" in (d.get("Name") or "").lower():
            etiqueta = "ARDUINO_IDE"
        out.append({"pid": d.get("ProcessId"), "nombre": d.get("Name"),
                    "tipo": etiqueta})
    return out


def puerto_8000() -> dict:
    escuchan = []
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-NetTCPConnection -LocalPort 8000 -State Listen "
             "-ErrorAction SilentlyContinue).OwningProcess"],
            capture_output=True, text=True, timeout=20)
        escuchan = [int(x) for x in (r.stdout or "").split() if x.strip().isdigit()]
    except Exception:
        pass
    responde = False
    if escuchan:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/api/status",
                                        timeout=8) as r:
                responde = r.status == 200
        except Exception:
            responde = False
    return {"escuchan": escuchan, "responde_http200": responde,
            "sockets": len(escuchan)}


def nivel3_protocolo(ip: str) -> dict:
    """N3: el firmware responde. SOLO por HTTP (no abre COM)."""
    res = {"intentado": True, "ok": False, "detalle": ""}
    if not ip:
        res["detalle"] = "sin IP"
        return res
    try:
        with urllib.request.urlopen(f"http://{ip}/api/status", timeout=10) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
        res["ok"] = True
        res["firmware"] = j.get("firmware")
        res["camara_inicializada"] = bool((j.get("camera") or {}).get("initialized"))
        res["sensor_pid"] = (j.get("camera") or {}).get("sensor_pid")
        res["ip"] = (j.get("wifi") or {}).get("ip")
        res["rssi"] = (j.get("wifi") or {}).get("rssi")
        res["uptime_ms"] = j.get("uptime_ms")
        res["led"] = j.get("led")
        res["detalle"] = f"FW {res['firmware']}, camara={res['camara_inicializada']}"
    except Exception as exc:
        res["detalle"] = f"{type(exc).__name__}: no responde por HTTP"
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Diagnostico USB solo lectura")
    ap.add_argument("--ip", default="192.168.1.94")
    ap.add_argument("--nivel3", action="store_true",
                    help="Comprobar N3 por HTTP (no abre COM)")
    ap.add_argument("--out-dir", default="evidence/diagnostico")
    args = ap.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    lineas: list[str] = []

    def w(t=""):
        print(t)
        lineas.append(t)

    w("=" * 70)
    w(" DIAGNOSTICO USB — SOLO LECTURA (SDD-P4 Fase 1)")
    w("=" * 70)
    w(f" fecha: {datetime.now().astimezone().isoformat(timespec='seconds')}")
    w(" NO se abre ningun puerto COM. NO se envia ningun comando.")
    w()

    # --- N1 / N2: enumeracion ---
    info = usb_detector.resumen()
    w("--- NIVEL 1 y 2: ENUMERACION (sin abrir el puerto) ---")
    w(f"  puertos serie totales : {info['total_puertos']}")
    for p in info["puertos"]:
        w(f"    {p['device']}  vid={p['vid']} pid={p['pid']} "
          f"ftdi={p['es_ftdi']}  {p['description'][:40]}")
    w()

    n1 = info["placa_detectada"]
    w(f"  N1 FTDI_DETECTADO   : {'SI' if n1 else 'NO'}")
    w(f"  N2 COM_DISPONIBLE   : {'SI' if info['puerto_placa'] else 'NO'}"
      + (f"  ({info['puerto_placa']})" if info["puerto_placa"] else ""))
    w(f"  -> {info['detalle']}")
    w()

    # --- Dispositivos y estado PnP ---
    w("--- DISPOSITIVOS USB-SERIE Y ESTADO PnP ---")
    devs = dispositivos_usb()
    if devs:
        for d in devs:
            w(f"  {d.get('Name','?')[:38]:<38} [{d.get('Status','?')}]")
            w(f"      {d.get('DeviceID','')[:66]}")
    else:
        w("  (no se detecta ningun adaptador USB-serie)")
    w()

    # --- Eventos recientes ---
    w("--- EVENTOS PnP RECIENTES (conexion/desconexion) ---")
    ev = eventos_recientes()
    if ev:
        for e in ev:
            w(f"  {e}")
    else:
        w("  (sin eventos accesibles; requiere privilegios el diario)")
    w()

    # --- Procesos relevantes (NO se terminan) ---
    w("--- PROCESOS QUE PODRIAN OCUPAR RECURSOS (no se terminan) ---")
    procs = procesos_relevantes()
    for p in procs:
        w(f"  PID {str(p['pid']):>6}  {p['tipo']:<16} {p['nombre']}")
    if not procs:
        w("  (ninguno)")
    ard = [p for p in procs if p["tipo"] == "ARDUINO_IDE"]
    if ard and n1:
        w("  AVISO: Arduino IDE abierto. Si tienes el Monitor Serie activo,")
        w("         ocupara el COM y el servidor no podra usarlo.")
    w()

    # --- Servidor local ---
    w("--- SERVIDOR LOCAL (puerto 8000) ---")
    srv = puerto_8000()
    w(f"  sockets en escucha : {srv['sockets']}")
    w(f"  responde HTTP 200  : {'SI' if srv['responde_http200'] else 'NO'}")
    if srv["sockets"] > 1:
        w("  AVISO: mas de un socket en escucha -> posible servidor duplicado")
    w()

    # --- N3 opcional ---
    n3 = {"ok": False, "detalle": "no comprobado"}
    if args.nivel3:
        w("--- NIVEL 3: FIRMWARE RESPONDE (por HTTP, sin abrir COM) ---")
        n3 = nivel3_protocolo(args.ip)
        w(f"  {n3.get('detalle','')}")
        if n3["ok"]:
            w(f"  firmware   : {n3.get('firmware')}")
            w(f"  camara     : {n3.get('camara_inicializada')} "
              f"(PID=0x{(n3.get('sensor_pid') or 0):02X})")
            w(f"  uptime     : {(n3.get('uptime_ms') or 0)/1000:.1f} s")
            w(f"  LED        : {n3.get('led')}")
            w(f"  N3 DISPOSITIVO_VALIDADO : SI")
            w(f"  N4 CAMARA_VALIDADA      : "
              f"{'SI (requiere ademas un JPEG decodificable)' if n3.get('camara_inicializada') else 'NO'}")
        else:
            w("  N3 DISPOSITIVO_VALIDADO : NO")
        w()
    else:
        w("--- NIVEL 3 / 4 ---")
        w("  No comprobados (usa --nivel3 para validar por HTTP)")
        w("  N3 y N4 NO se declaran por la sola presencia de COM.")
        w()

    # --- Conclusion ---
    w("=" * 70)
    w(" CONCLUSION")
    w("=" * 70)
    if not n1:
        w("  ESTADO: SIN_DISPOSITIVO")
        w("  Windows NO detecta el adaptador FTDI (VID 0403 / PID 6001).")
        w("  -> Requiere intervencion fisica: reconectar el cable USB.")
        estado = "SIN_DISPOSITIVO"
    elif not info["puerto_placa"]:
        w("  ESTADO: FTDI_DETECTADO sin puerto COM asociado")
        estado = "FTDI_DETECTADO"
    elif not n3.get("ok"):
        w(f"  ESTADO: COM_DISPONIBLE en {info['puerto_placa']}")
        w("  N3 y N4 pendientes de comprobar.")
        estado = "COM_DISPONIBLE"
    else:
        w("  ESTADO: DISPOSITIVO_VALIDADO")
        estado = "DISPOSITIVO_VALIDADO"
    w()

    out_dir = ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    archivo = out_dir / f"usb_recovery_{ts}.txt"
    archivo.write_text("\n".join(lineas), encoding="utf-8")
    print(f"  diagnostico guardado: {archivo.relative_to(ROOT)}")

    # JSON resumido para las pruebas
    resumen = {
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "estado": estado, "n1_ftdi": n1, "n2_com": info["puerto_placa"],
        "n3_dispositivo": n3.get("ok", False),
        "n4_camara": bool(n3.get("camara_inicializada")) if n3.get("ok") else False,
        "servidor": srv, "arduino_abierto": bool(ard),
        "origen": "HARDWARE_VERIFIED" if n1 else "SOFTWARE_ONLY",
    }
    (out_dir / f"usb_recovery_{ts}.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())