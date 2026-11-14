"""Prueba de la agregacion de frames en la bitacora (SDD-P5.5 Fase D).

Origen: SOFTWARE_ONLY / SIMULATED. NO usa hardware: inyecta una fuente de
frames falsa en el pipeline para demostrar que:

  - se escribe UN evento agregado (no una linea por frame);
  - se registran ok/err, tamano de JPEG, integridad SOI/EOI y latencia;
  - se vuelca lo pendiente al terminar el bucle;
  - un JPEG corrupto genera frame_integrity_failed inmediato;
  - NUNCA se guarda la imagen, solo metricas.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_frame_metrics.py
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.web import bitacora  # noqa: E402
from src.web.pipeline import InferencePipeline  # noqa: E402


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SIMULATED"):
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


class DetectorFalso:
    """Detector de rostros falso.

    El pipeline real carga YuNet en _run(); en la prueba se inyecta esto para
    no depender del modelo ONNX ni de OpenCV-DNN. Devuelve None (sin rostro),
    que es una rama valida del bucle y permite contar frames.
    """

    def best(self, frame):
        return None

    def crop_face(self, frame, face, size=200):
        return None


class FuenteFalsa:
    """Fuente de frames sinteticos. Nunca toca una camara real.

    Devuelve ndarrays BGR, igual que las fuentes reales (USB/WiFi): el
    pipeline espera una imagen decodificada, no el JPEG crudo.
    """

    def __init__(self, n_validos: int = 130, n_corruptos: int = 2,
                 con_none: int = 1):
        self.n = n_validos
        self.corruptos = n_corruptos
        self.con_none = con_none
        self.i = 0
        self.img = np.full((240, 320, 3), 40, np.uint8)
        cv2.putText(self.img, "SIMULADO", (20, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2)
        # Para el caso "corrupto": una imagen con forma invalida.
        self.malo = np.zeros((2, 2, 3), np.uint8)

    def read(self):
        i = self.i
        self.i += 1
        if i < self.corruptos:
            return self.malo          # frame invalido
        if i < self.corruptos + self.con_none:
            return None               # el origen no entrego frame
        return self.img


def leer_eventos(desde: int) -> list[dict]:
    """Lee los eventos escritos despues del byte `desde`."""
    p = bitacora.ARCHIVO
    if not p.exists():
        return []
    with p.open("r", encoding="utf-8", errors="replace") as fh:
        fh.seek(desde)
        out = []
        for linea in fh:
            linea = linea.strip()
            if not linea:
                continue
            try:
                out.append(json.loads(linea))
            except Exception:
                pass
        return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_frame_metrics.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" AGREGACION DE FRAMES EN LA BITACORA — SDD-P5.5 Fase D")
    print("=" * 70)
    print(" Origen: SIMULATED (fuente de frames falsa; sin hardware)")
    print()
    r = R()

    bitacora.iniciar_sesion()
    offset = bitacora.ARCHIVO.stat().st_size if bitacora.ARCHIVO.exists() else 0

    # --- Construir el pipeline SIN tocar red ni camara ---
    p = InferencePipeline(port="COM_NINGUNO", threshold=106.0,
                          discover=False, max_attempts=0)
    fuente = FuenteFalsa(n_validos=130, n_corruptos=2, con_none=1)
    p._source = fuente
    # Sin detector real: no se usa el modelo ONNX en una prueba de software.
    p._detector = DetectorFalso()

    # Ejecutar _loop_frames en un hilo y cortarlo cuando la fuente se agote.
    err_hilo: list[str] = []

    def correr():
        try:
            p._loop_frames()
        except Exception as exc:
            # NO silenciar: si el bucle muere hay que saber por que.
            err_hilo.append(f"{type(exc).__name__}: {exc}")

    hilo = threading.Thread(target=correr, daemon=True)
    hilo.start()
    # Esperar a que el PIPELINE procese frames de verdad. Mirar solo el indice
    # de la fuente no sirve: read() avanza al instante y el bucle todavia no
    # ha procesado nada (fallo detectado en la primera version de esta prueba).
    t0 = time.time()
    while p.state.frames_ok < 100 and time.time() - t0 < 90:
        time.sleep(0.1)
    p._stop.set()
    hilo.join(timeout=15)
    p._bt_volcar_final()
    print(f"  (el pipeline proceso {p.state.frames_ok} frames, "
          f"{p.state.frames_error} errores)")
    if err_hilo:
        print(f"  (el hilo termino por: {err_hilo[0][:160]})")

    eventos = leer_eventos(offset)
    nombres = [e.get("event") for e in eventos]
    batches = [e for e in eventos if e.get("event") == "frame_capture_batch"]
    integ = [e for e in eventos if e.get("event") == "frame_integrity_failed"]

    # --- Verificaciones ---
    r.add("D1", "Se genero al menos un lote agregado", len(batches) >= 1,
          f"{len(batches)} lote(s)")

    total_ok = sum(int(b.get("frame_count_ok") or 0) for b in batches)
    total_err = sum(int(b.get("frame_count_error") or 0) for b in batches)
    r.add("D2", "El lote cuenta frames OK", total_ok > 0,
          f"frames_ok={total_ok}")
    r.add("D3", "El lote cuenta frames con error", total_err > 0,
          f"frames_error={total_err}")

    # No debe haber una linea por frame
    r.add("D4", "NO se escribe una linea por frame",
          len(batches) < 10 and total_ok >= 100,
          f"{len(batches)} lotes para {total_ok} frames")

    # Metricas de tamano y latencia
    con_tam = [b for b in batches if b.get("jpeg_size_bytes")]
    r.add("D5", "Registra el tamano medio del JPEG", len(con_tam) >= 1,
          f"media={(con_tam[0].get('jpeg_size_bytes') if con_tam else None)} B")
    con_max = [b for b in batches if b.get("jpeg_size_max_bytes")]
    r.add("D6", "Registra el tamano maximo del JPEG", len(con_max) >= 1,
          f"max={(con_max[0].get('jpeg_size_max_bytes') if con_max else None)} B")
    con_fps = [b for b in batches if b.get("fps") is not None]
    r.add("D7", "Registra la tasa de frames (fps)", len(con_fps) >= 1,
          f"fps={(con_fps[0].get('fps') if con_fps else None)}")
    con_dur = [b for b in batches if b.get("duration_ms") is not None]
    r.add("D8", "Registra la duracion de la ventana", len(con_dur) >= 1,
          f"{con_dur[0].get('duration_ms') if con_dur else None} ms")

    # Integridad SOI/EOI
    r.add("D9", "Detecta el JPEG corrupto (sin EOI)", len(integ) >= 1,
          f"{len(integ)} evento(s) frame_integrity_failed")
    if integ:
        r.add("D10", "El evento de integridad marca EOI invalido",
              integ[0].get("jpeg_eoi_valid") is False,
              f"soi={integ[0].get('jpeg_soi_valid')} eoi={integ[0].get('jpeg_eoi_valid')}")

    # Campos de estado
    b0 = batches[0] if batches else {}
    r.add("D11", "El lote incluye modo y estado de camara",
          bool(b0.get("mode")) and bool(b0.get("camera_state")),
          f"mode={b0.get('mode')} cam={b0.get('camera_state')}")
    r.add("D12", "El estado fisico del flash sigue NOT_VERIFIED",
          b0.get("flash_physical_state") == "NOT_VERIFIED",
          f"fisico={b0.get('flash_physical_state')}")

    # Privacidad: ni imagen ni jpeg ni base64 en las claves
    claves = set()
    for e in eventos:
        claves.update(e.keys())
    prohibidas = {k for k in claves
                  if k.lower() in ("image", "jpeg", "base64", "img_b64",
                                   "identity", "embedding", "name")}
    r.add("D13", "Ninguna clave prohibida en los eventos",
          not prohibidas, f"prohibidas={sorted(prohibidas) or 'ninguna'}")

    # El contenido no debe incluir la firma JPEG en texto
    crudo = bitacora.ARCHIVO.read_text(encoding="utf-8", errors="replace")[offset:]
    r.add("D14", "No se guardo ningun JPEG en texto",
          "\\xff\\xd8" not in crudo and "/9j/" not in crudo,
          "sin firma JPEG ni base64")

    # Volcado final
    r.add("D15", "El volcado final conserva la ultima ventana",
          any(str(b.get("note", "")).startswith("fin de sesion") or
              (b.get("note") or "").startswith("umbral")
              for b in batches),
          f"notas={[b.get('note') for b in batches]}")

    print()
    print("=" * 70)
    res = r.resumen()
    print(f"  RESULTADO: {res['pass']}/{res['total']} PASS -> {res['resultado']}")
    print("  ORIGEN: SIMULATED (no acredita hardware real)")
    print("=" * 70)

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res,
        "eventos_generados": nombres[:20],
        "nota": ("Agregacion probada con una fuente de frames FALSA. "
                 "No acredita captura real de la ESP32-CAM."),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {args.out}")
    return 0 if res["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())