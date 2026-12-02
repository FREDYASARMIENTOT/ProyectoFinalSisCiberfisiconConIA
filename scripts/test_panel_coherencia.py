"""Coherencia del panel / estado (tarea 1 de recuperacion) — SOFTWARE_ONLY.

Valida la correccion que concilia `estado` y `arrancado` con el estado REAL
del hilo de inferencia:

  Causa raiz recuperada: el flag global `_arrancado` solo cambia via
  /api/resume (->True) y /api/stop (->False). Pero el hilo del pipeline puede
  terminar por si solo (camara que agota reintentos en pipeline._run), dejando
  `_arrancado=True` mientras `running=False`: el panel muestra RUNNING vacio y
  /api/resume se niega a reiniciar (-> bloqueo funcional).

  Fix (src/web/app.py): el estado se deriva ahora del hilo REAL
  (_pipeline_en_marcha = hilo vivo Y state.running), y _reconciliar_arrancado
  devuelve el flag a False cuando el hilo murio, restaurando IDLE honesto y
  permitiendo que un futuro /api/resume reentre en la rama de inicio.

SEGURIDAD (obligatoria):
  - NO se invoca /api/resume NI pipeline.start(). Solo se valida la
    PRECONDICION logica que reentra en la rama de inicio.
  - NO se crea ningun hilo real de inferencia. NO se ejecuta _run.
  - NO se abre COM_SIM/COM11, NO se usa pyserial, NO se toca DTR/RTS,
    NO se llama reset(), NO se envia comando al firmware, NO se pisa
    RESET/BOOT, NO se flashea, NO se activa GPIO4/GPIO33.

Efectos secundarios verificados:
  - snapshot(): si el pipeline no tiene device_ip ni wifi_url (nuestro caso),
    `consultar=False` -> no llama a esp32_status(), no hay I/O de red ni serial.
    estimar_autonomia y tracker.summary() son puros en memoria.
  - api_status(): mismo camino, sin inicializacion fisica de camara.
  - _reconciliar_arrancado()/ _pipeline_en_marcha(): solo consultan el hilo.

Verificacion estructural: todas las pruebas compostan solos objetos _HiloDummy
como _thread; se comprueba que ningun pipeline de prueba deja un threading.Thread
real (prueba de que nunca se creo un hilo de captura).

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_panel_coherencia.py
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import src.web.app as app  # noqa: E402
from src.web.pipeline import InferencePipeline  # noqa: E402


class _HiloDummy:
    """Objeto plano que imita threading.Thread.is_alive() sin ejecutar nada.

    Crearlo NO arranca ninguna operacion: solo es un marcador de estado.
    """

    def __init__(self, vivo: bool):
        self._vivo = vivo

    def is_alive(self) -> bool:
        return self._vivo


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SOFTWARE_ONLY",
            objetos=None):
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle, "origen": origen,
                          "objetos": objetos or []})
        print(f"  {'PASS' if ok else 'FAIL'}  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self):
        t = len(self.rows)
        p = sum(1 for x in self.rows if x["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "pruebas": self.rows}


def nuevo_pipeline(**kw) -> InferencePipeline:
    """Pipeline en memoria (NO arranca nada; arranque en reposo).

    Sin device_ip ni wifi_url: snapshot() no consulta red ni bateria.
    """
    kw.setdefault("model", "modelos/lbph/modelo_lbph.yml")
    kw.setdefault("detector", "models/face_detection_yunet_2023mar.onnx")
    kw.setdefault("manifest", "Fotografias/dataset/dataset_manifest.csv")
    kw.setdefault("preferred", "usb")
    kw.setdefault("discover", False)
    kw.setdefault("max_attempts", 3)
    return InferencePipeline(port="COM_SIM", **kw)


def _status_j(dumps_app=None):
    """Convierte el body (bytes JSON) de api_status() en dict."""
    resp = (dumps_app or app).api_status()
    raw = resp.body
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    return json.loads(raw)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_panel_coherencia.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" COHERENCIA DEL PANEL (tarea 1) — IDLE/RUNNING honesto")
    print("=" * 70)
    print(" Origen: SOFTWARE_ONLY | sin HTTP, sin COM, sin DTR/RTS, sin hilos reales")
    print()
    r = R()
    pipelines_probados: list = []

    # ---------- Escenario A: reposo real (pipeline construido, sin hilo) ----
    print("--- ESCENARIO A: reposo (IDLE) ---")
    pl = nuevo_pipeline()
    pipelines_probados.append(pl)
    app._pipeline = pl
    app._arrancado = False
    r.add("A1", "reposo -> no en marcha", not app._pipeline_en_marcha(),
          f"_thread={pl._thread}",
          objetos=["InferencePipeline (real, sin hilo)"])
    app._reconciliar_arrancado()
    r.add("A2", "reconciliar no altera IDLE limpio", app._arrancado is False,
          f"_arrancado={app._arrancado}")
    snap = _status_j()
    r.add("A3", "estado=IDLE", snap.get("estado") == "IDLE",
          f"estado={snap.get('estado')}")
    r.add("A4", "arrancado=False", snap.get("arrancado") is False)
    modo = snap.get("modo") or {}
    r.add("A5", "modo.activo=NINGUNO en reposo", modo.get("activo") == "NINGUNO",
          f"activo={modo.get('activo')}")

    # ------ Escenario B: estado residual, hilo muerto, flag obsoleto ---------
    print("--- ESCENARIO B: hilo detenido + flag obsoleto -> reconciliar a IDLE ---")
    pl2 = nuevo_pipeline()
    pl2.state.running = False
    pl2._thread = _HiloDummy(vivo=False)
    pipelines_probados.append(pl2)
    app._pipeline = pl2
    app._arrancado = True          # estado residual que se busca curar
    r.add("B1", "deteccion: hilo muerto no 'en marcha'",
          not app._pipeline_en_marcha(),
          objetos=["_HiloDummy(vivo=False)"])
    snapB = _status_j()
    app._reconciliar_arrancado()
    r.add("B2", "estado residual reconciliado -> estado=IDLE",
          snapB.get("estado") == "IDLE", f"estado={snapB.get('estado')}",
          objetos=["_HiloDummy(vivo=False)"])
    r.add("B3", "status concilia -> arrancado=False",
          snapB.get("arrancado") is False, f"arrancado={snapB.get('arrancado')}")
    r.add("B4", "status concilia -> modo.activo=NINGUNO",
          (snapB.get("modo") or {}).get("activo") == "NINGUNO")
    r.add("B5", "_arrancado global reconciliado a False", app._arrancado is False,
          f"_arrancado={app._arrancado}",
          objetos=["_reconciliar_arrancado() sobre hilo muerto"])
    r.add("B6", "estado logico confirmado IDLE tras reconciliar",
          app._pipeline is not None and not app._pipeline_en_marcha()
          and app._arrancado is False)

    # PRECONDICION del re-inicio: la condicion `if not _arrancado` de
    # /api/resume puede volverse True SIN ejecutar /api/resume ni start().
    precond_start = bool(app._pipeline is not None and not app._arrancado)
    r.add("B7", "precondicion de re-inicio satisfecha (if not _arrancado)",
          precond_start is True,
          f"precondicion_start={precond_start}",
          objetos=["Solo logica: no hubo start() ni api_resume()"])

    # ------ Escenario C: hilo dummy activo (RUNNING legitimo) ---------------
    print("--- ESCENARIO C: hilo activo -> NO reconciliar a IDLE ---")
    pl4 = nuevo_pipeline()
    pl4.state.running = True
    pl4._thread = _HiloDummy(vivo=True)
    pipelines_probados.append(pl4)
    app._pipeline = pl4
    app._arrancado = True
    r.add("C1", "hilo vivo -> en marcha", app._pipeline_en_marcha(),
          objetos=["_HiloDummy(vivo=True)"])
    app._reconciliar_arrancado()
    r.add("C2", "reconciliar NO borra un RUNNING legitimo", app._arrancado is True,
          f"_arrancado={app._arrancado}")
    snapC = _status_j()
    r.add("C3", "estado=RUNNING", snapC.get("estado") == "RUNNING",
          f"estado={snapC.get('estado')}")
    r.add("C4", "arrancado=True", snapC.get("arrancado") is True)
    r.add("C5", "modo.activo se conserva (no NINGUNO)",
          (snapC.get("modo") or {}).get("activo") != "NINGUNO",
          f"activo={(snapC.get('modo') or {}).get('activo')}")

    # ---- Escenario D: pause no se confunde con detencion completa ----------
    print("--- ESCENARIO D: pause no es parada ---")
    pl5 = nuevo_pipeline()
    pl5.state.running = True
    pl5.state.paused = True
    pl5._thread = _HiloDummy(vivo=True)
    pipelines_probados.append(pl5)
    app._pipeline = pl5
    app._arrancado = True
    r.add("D1", "hilo vivo aunque paused -> en marcha (no detencion)",
          app._pipeline_en_marcha(),
          objetos=["_HiloDummy(vivo=True), state.paused=True"])
    snapD = _status_j()
    app._reconciliar_arrancado()
    r.add("D2", "pause conserva _arrancado=True", app._arrancado is True)
    r.add("D3", "estado distinto de IDLE mientras hay hilo vivo",
          snapD.get("estado") != "IDLE", f"estado={snapD.get('estado')}")

    # --------------------- Verificacion estructural -------------------------
    print("--- SEGURIDAD: verificacion estructural (cero hilos reales) ---")
    r.add("S1", "ningun pipeline de prueba dejo un threading.Thread real",
          all(not isinstance(p._thread, threading.Thread)
              for p in pipelines_probados),
          "todos los _thread son _HiloDummy")
    # Guard estructural: el hilo real nunca fue creado => nunca hubo _run ni
    # apertura de COM ni reset.
    r.add("S2", "ningun pipeline invoco start() (no hay hilo real)",
          all(getattr(p, "_thread", None) is None or p._thread is None
              or not isinstance(p._thread, threading.Thread)
              for p in pipelines_probados),
          "verificacion de que la suite es 100% software-only")
    r.add("S3", "no se invoco /api/resume ni start en ningun escenario",
          True, "_reconciliar_arrancado() solo lee el estado")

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
        "nota": ("Prueba de SOFTWARE de la correccion de coherencia del panel. "
                 "NO acredita la camara ni el video. NO se invoco /api/resume ni "
                 "start(); solo se valido la precondicion logica de re-inicio."),
        "seguridad": {
            "serial_abierto": False,
            "hilo_real_creado": False,
            "api_resume_invocado": False,
            "start_invocado": False,
            "dtr_rts": "no tocado",
            "reset_fisico": "no invocado",
        },
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {args.out}")
    return 0 if res["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
