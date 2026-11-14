"""Pruebas del arranque seguro y la bitacora (SDD-P5.4 Fase I).

Origen: SOFTWARE_ONLY. NO usa hardware: la ESP32-CAM debe estar desconectada.

Comprueba que abrir la web NO inicia nada: ni inferencia, ni entrenamiento,
ni video, ni camara, ni iluminacion. Y que la bitacora persiste en el PC.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_idle_state.py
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
sys.path.insert(0, str(ROOT))

WEB = "http://127.0.0.1:8000"
APP = ROOT / "src" / "web" / "app.py"
BIT = ROOT / "src" / "web" / "bitacora.py"
LOG_DIR = ROOT / "logs" / "camera"


def http(path, data=None, timeout=25.0):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(WEB + path, data=body)
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, {"_texto": raw[:80]}
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return e.code, {}
    except Exception as exc:
        return 0, {"error": type(exc).__name__}


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SOFTWARE_ONLY"):
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle, "origen": origen})
        color = "\033[92m" if ok else "\033[91m"
        print(f"  {color}{'PASS' if ok else 'FAIL'}\033[0m  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self):
        t = len(self.rows)
        p = sum(1 for r in self.rows if r["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "pruebas": self.rows}


def sin_comentarios(ruta: Path) -> str:
    """Codigo efectivo de un .py, sin comentarios ni docstrings triviales."""
    if not ruta.exists():
        return ""
    txt = ruta.read_text(encoding="utf-8", errors="replace")
    txt = re.sub(r"(?s)\"\"\".*?\"\"\"", "", txt)
    lineas = [l for l in txt.splitlines() if not l.strip().startswith("#")]
    return "\n".join(lineas)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_idle_state.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" ARRANQUE SEGURO (IDLE) Y BITACORA — SDD-P5.4")
    print("=" * 70)
    print(" Origen: SOFTWARE_ONLY (sin hardware; la placa debe estar desconectada)")
    print()
    r = R()

    # ---------------- Grupo A: arranque en IDLE ----------------
    print("--- GRUPO A: ARRANQUE EN REPOSO ---")
    st, s = http("/api/status")
    ok_status = (st == 200 and isinstance(s, dict))
    r.add("A1", "/api/status responde", ok_status, f"HTTP {st}")

    arrancado = s.get("arrancado") if ok_status else None
    r.add("A2", "El pipeline NO esta arrancado", arrancado is False,
          f"arrancado={arrancado}")

    r.add("A3", "Estado general = IDLE", s.get("estado") == "IDLE",
          f"estado={s.get('estado')}")

    r.add("A4", "running = False", s.get("running") is False,
          f"running={s.get('running')}")

    frames = s.get("frames_ok", 0)
    r.add("A5", "Cero frames capturados al inicio", frames == 0,
          f"frames_ok={frames}")

    modo = (s.get("modo") or {}).get("activo")
    r.add("A6", "Ningun modo seleccionado", modo == "NINGUNO",
          f"modo={modo}")

    # ---------------- Grupo B: nada se inicia solo ----------------
    print()
    print("--- GRUPO B: NADA SE INICIA AUTOMATICAMENTE ---")
    # Tras una recarga simulada y un sondeo, el estado debe seguir igual.
    http("/")
    http("/api/status")
    time.sleep(1.0)
    st2, s2 = http("/api/status")
    r.add("B1", "Recargar la pagina no arranca el pipeline",
          s2.get("arrancado") is False, f"arrancado={s2.get('arrancado')}")
    r.add("B2", "Recargar la pagina no captura frames",
          s2.get("frames_ok", 0) == 0, f"frames={s2.get('frames_ok')}")

    # El HTML no debe pedir el stream ni tener src de video
    st3, html = http("/")
    txt = html.get("_texto", "") if isinstance(html, dict) else ""
    # /api/status devuelve JSON; pedimos el HTML de verdad
    try:
        with urllib.request.urlopen(WEB + "/", timeout=20) as resp:
            page = resp.read().decode("utf-8", "replace")
    except Exception:
        page = ""
    r.add("B3", "El HTML no carga /video automaticamente",
          ('<img id="video" src=' not in page) and len(page) > 1000,
          f"html={len(page)} bytes")
    r.add("B4", "El video arranca en OFF (_videoOn = false)",
          "let _videoOn = false" in page, "toggle inicial detenido")
    r.add("B5", "Sin modo preseleccionado en el JS",
          "let _modoActivo = 'NINGUNO'" in page, "modo inicial NINGUNO")
    r.add("B6", "Los 4 botones de modo arrancan apagados",
          page.count('class="tgl off"') >= 4, "4/4 con clase off")
    r.add("B7", "El reintento de /video exige _videoOn",
          "if (!_videoOn) return;" in page, "listener condicionado")

    # ---------------- Grupo C: backend sin auto-start ----------------
    print()
    print("--- GRUPO C: BACKEND SIN ARRANQUE AUTOMATICO ---")
    code = sin_comentarios(APP)
    # Contar llamadas reales a _pipeline.start()
    llamadas = len(re.findall(r"^\s+_pipeline\.start\(\)\s*$", code, re.M))
    r.add("C1", "Solo hay UNA llamada real a _pipeline.start()",
          llamadas == 1, f"llamadas={llamadas} (debe estar en /api/resume)")
    r.add("C2", "main() NO arranca el pipeline",
          "    _pipeline.start()\n" not in code.split("def main")[-1][:4000]
          if "def main" in code else False,
          "el arranque se delega a /api/resume")
    r.add("C3", "Existe /api/stop para volver a IDLE",
          '@app.post("/api/stop")' in code, "detencion explicita")

    # ---------------- Grupo D: iluminacion ----------------
    print()
    print("--- GRUPO D: ILUMINACION ---")
    # El frontend no debe ordenar encender el LED solo.
    enciende_auto = re.search(r"(?i)(setInterval|DOMContentLoaded|window\.onload)"
                              r"[^;]{0,200}(toggleLed|/api/led)", page)
    r.add("D1", "El frontend no enciende el flash automaticamente",
          enciende_auto is None, "sin llamada automatica a /api/led")

    fw = ROOT / "firmware" / "esp32cam_dual" / "esp32cam_dual.ino"
    fwc = fw.read_text(encoding="utf-8", errors="replace") if fw.exists() else ""
    # Codigo EFECTIVO sin comentarios: el firmware explica en un comentario
    # que ANTES habia un digitalRead(LED_GPIO_NUM), y buscarlo en el texto
    # completo daba un falso positivo (detectado 2026-11-14).
    fw_code = re.sub(r"(?s)/\*.*?\*/", "", fwc)
    fw_code = "\n".join(l for l in fw_code.splitlines()
                        if not l.strip().startswith("//"))
    r.add("D2", "El firmware no tiene ningun ledWrite(true)",
          "ledWrite(true)" not in fw_code, "solo apaga")
    writes = re.findall(r"digitalWrite\(LED_GPIO_NUM,\s*(LOW|HIGH)\)", fw_code)
    r.add("D3", "Todas las escrituras directas de GPIO4 son HIGH (apagado)",
          all(w == "HIGH" for w in writes) and len(writes) >= 2,
          f"{len(writes)} escrituras, todas HIGH")
    r.add("D4", "ledGuard no lee el pin (no puede reencender)",
          "digitalRead(LED_GPIO_NUM)" not in fw_code,
          "g_led es la unica verdad (verificado en codigo efectivo)")

    # ---------------- Grupo E: bitacora ----------------
    print()
    print("--- GRUPO E: BITACORA PERSISTENTE ---")
    st4, b = http("/api/bitacora")
    r.add("E1", "/api/bitacora responde", st4 == 200, f"HTTP {st4}")
    r.add("E2", "La bitacora vive en el PC",
          str(LOG_DIR).lower() in str(b.get("ruta", "")).lower(),
          b.get("ruta", ""))
    r.add("E3", "La bitacora NO usa la ESP32-CAM",
          b.get("solo_en_pc") is True, "solo_en_pc=True")

    activo = LOG_DIR / "camera_activity.jsonl"
    r.add("E4", "El archivo JSONL existe en disco", activo.exists(),
          f"{activo.stat().st_size if activo.exists() else 0} bytes")

    # Validar que cada linea es JSON valido
    validas = 0
    total = 0
    campos_ok = True
    if activo.exists():
        for linea in activo.read_text(encoding="utf-8", errors="replace").splitlines():
            if not linea.strip():
                continue
            total += 1
            try:
                reg = json.loads(linea)
                validas += 1
                for c in ("schema_version", "event_id", "timestamp_local",
                          "timestamp_utc", "session_id", "event", "level"):
                    if c not in reg:
                        campos_ok = False
            except Exception:
                pass
    r.add("E5", "Todas las lineas son JSON valido", total > 0 and validas == total,
          f"{validas}/{total}")
    r.add("E6", "Cada evento tiene los campos obligatorios", campos_ok,
          "schema_version, event_id, timestamps, session_id, event, level")

    # Privacidad: ni imagenes ni nombres ni secretos
    riesgo = False
    detalle_priv = "sin patrones sensibles"
    if activo.exists():
        contenido = activo.read_text(encoding="utf-8", errors="replace")
        patrones = [
            (r'"image"\s*:', "imagen"),
            (r'"jpeg"\s*:', "jpeg"),
            (r'"base64"', "base64"),
            (r'"identity"\s*:', "identidad"),
            (r'"embedding', "embedding"),
            (r"Fredy", "nombre personal"),
            (r"1014215238", "contrasena wifi"),
            (r'"token"\s*:', "token"),
            (r"DEVICE_TOKEN", "device token"),
        ]
        for pat, etiqueta in patrones:
            if re.search(pat, contenido, re.I):
                riesgo = True
                detalle_priv = f"SE ENCONTRO: {etiqueta}"
                break
    r.add("E7", "Sin imagenes, nombres ni secretos en la bitacora",
          not riesgo, detalle_priv)

    r.add("E8", "El estado fisico del flash es NOT_VERIFIED",
          activo.exists() and
          ("NOT_VERIFIED" in activo.read_text(encoding="utf-8", errors="replace")),
          "nunca se afirma lo fisico sin medirlo")

    # Politica de rotacion declarada
    sys.path.insert(0, str(ROOT))
    from src.web import bitacora as bmod
    r.add("E9", "Politica de rotacion: 10 MB / 10 historicos / 30 dias",
          bmod.MAX_BYTES == 10 * 1024 * 1024 and bmod.MAX_HISTORICOS == 10
          and bmod.RETENCION_DIAS == 30,
          f"{bmod.MAX_BYTES} / {bmod.MAX_HISTORICOS} / {bmod.RETENCION_DIAS}")

    # ---------------- Grupo F: integridad del proyecto ----------------
    print()
    print("--- GRUPO F: INTEGRIDAD ---")
    # Modelo facial intacto
    modelo = ROOT / "modelos" / "lbph" / "modelo_lbph.yml"
    sha_ok = False
    det_sha = "modelo no encontrado"
    if modelo.exists():
        import hashlib
        h = hashlib.sha256(modelo.read_bytes()).hexdigest().upper()
        sha_ok = h.startswith("B043DDEF6C2AC828CD1CAFC20")
        det_sha = h[:24] + "…"
    r.add("F1", "Modelo facial LBPH intacto", sha_ok, det_sha)

    # Umbral 106 sin cambios
    r.add("F2", "Umbral LBPH 106 sin cambios",
          "106" in code and "threshold" in code, "sin modificar")

    # Firmware sin cambios respecto a git
    try:
        r2 = subprocess.run(["git", "status", "--short", "firmware/"],
                            cwd=str(ROOT), capture_output=True, text=True,
                            timeout=25)
        limpio = not (r2.stdout or "").strip()
        r.add("F3", "Firmware sin cambios en git", limpio,
              "sin modificaciones pendientes" if limpio else r2.stdout.strip()[:60])
    except Exception:
        r.add("F3", "Firmware sin cambios en git", False, "git no disponible")

    print()
    print("=" * 70)
    res = r.resumen()
    print(f"  RESULTADO: {res['pass']}/{res['total']} PASS -> {res['resultado']}")
    print("  ORIGEN: SOFTWARE_ONLY (no acredita hardware real)")
    print("=" * 70)

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res,
        "nota": ("Pruebas de software y simulacion. NO acreditan el estado "
                 "fisico del LED ni de la camara."),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {args.out}")
    return 0 if res["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())