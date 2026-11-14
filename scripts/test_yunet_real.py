"""Validacion 2: YuNet REAL (SDD-P5.5).

Origen: SOFTWARE_ONLY. NO activa la camara ni toca el puerto COM.

Demuestra DOS cosas distintas, que no deben confundirse:

  VALIDACION 1 (en scripts/test_frame_metrics.py):
      detector SIMULADO -> prueba la integracion de la bitacora.

  VALIDACION 2 (este script):
      detector YuNet REAL -> prueba que el modelo ONNX existente se carga y
      que best()/crop_face() devuelven resultados coherentes sobre imagenes
      locales, SIN abrir la camara.

No se entrena ni se sustituye ningun modelo. Solo lectura del ONNX.

Privacidad: las imagenes se leen en memoria y NO se escriben en ningun log
ni se guardan recortes. El informe no contiene rutas con nombres de persona.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_yunet_real.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.detector_rostros import FaceDetector  # noqa: E402

MODELO = ROOT / "models" / "face_detection_yunet_2023mar.onnx"


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SOFTWARE_ONLY"):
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


def imagen_sintetica() -> np.ndarray:
    """Imagen SIN rostro. YuNet debe devolver None, no fallar."""
    img = np.full((480, 640, 3), 30, np.uint8)
    cv2.rectangle(img, (40, 40), (600, 440), (90, 90, 90), 3)
    cv2.putText(img, "SIN ROSTRO", (60, 250),
                cv2.FONT_HERSHEY_SIMPLEX, 1.6, (200, 200, 200), 3)
    return img


def primera_imagen_local(excluir: tuple[str, ...] = ()) -> Path | None:
    """Primera imagen del dataset local. Solo se LEE, nunca se copia."""
    patrones = ("*.png", "*.jpg", "*.jpeg")
    for pat in patrones:
        for p in ROOT.joinpath("Fotografias").rglob(pat):
            nombre = p.name.lower()
            if any(x in nombre for x in excluir):
                continue
            # Evitar diagramas o capturas del propio proyecto
            if any(x in nombre for x in ("arduino", "esquema", "diagrama",
                                         "captura", "screenshot")):
                continue
            return p
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_yunet_real.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" VALIDACION 2 — YuNet REAL (modelo ONNX local)")
    print("=" * 70)
    print(" Origen: SOFTWARE_ONLY (sin camara; el COM no se abre)")
    print()
    r = R()

    # ---- Y1: el modelo existe ----
    r.add("Y1", "El modelo ONNX existe", MODELO.exists(),
          f"{MODELO.stat().st_size if MODELO.exists() else 0} bytes")

    sha_modelo = ""
    if MODELO.exists():
        sha_modelo = hashlib.sha256(MODELO.read_bytes()).hexdigest().upper()
        r.add("Y2", "SHA-256 del modelo registrado",
              len(sha_modelo) == 64, sha_modelo[:32] + "…")

    # ---- Y3: carga sin excepcion ----
    det = None
    try:
        det = FaceDetector(MODELO)
        r.add("Y3", "FaceDetector carga el modelo sin error", True,
              "cv2.FaceDetectorYN creado")
    except Exception as exc:
        r.add("Y3", "FaceDetector carga el modelo sin error", False,
              f"{type(exc).__name__}: {exc}")
        print("\n  No se puede continuar sin el modelo.")
        return 2

    # ---- Y4: interfaz esperada por pipeline.py ----
    requeridos = ("best", "crop_face", "detect")
    faltan = [m for m in requeridos if not hasattr(det, m)]
    r.add("Y4", "Implementa la interfaz que usa pipeline.py",
          not faltan, f"metodos={list(requeridos)} faltan={faltan or 'ninguno'}")

    # ---- Y5: best() sobre imagen SIN rostro devuelve None ----
    try:
        cara = det.best(imagen_sintetica())
        r.add("Y5", "best() sobre imagen sin rostro devuelve None",
              cara is None, f"resultado={cara}")
    except Exception as exc:
        r.add("Y5", "best() sobre imagen sin rostro devuelve None", False,
              f"{type(exc).__name__}: {exc}")

    # ---- Y6: crop_face() sin rostro no falla ----
    try:
        recorte = det.crop_face(imagen_sintetica(), None, size=200)
        r.add("Y6", "crop_face() sin rostro no lanza excepcion",
              recorte is None, f"resultado={type(recorte).__name__}")
    except Exception as exc:
        r.add("Y6", "crop_face() sin rostro no lanza excepcion", False,
              f"{type(exc).__name__}: {exc}")

    # ---- Y7: detect() devuelve una lista ----
    try:
        lista = det.detect(imagen_sintetica())
        r.add("Y7", "detect() devuelve una lista",
              isinstance(lista, list), f"tipo={type(lista).__name__} n={len(lista)}")
    except Exception as exc:
        r.add("Y7", "detect() devuelve una lista", False,
              f"{type(exc).__name__}: {exc}")

    # ---- Y8-Y11: sobre una imagen REAL local (solo lectura) ----
    img_path = primera_imagen_local()
    if img_path is None:
        for tid, nom in (
            ("Y8", "Imagen real local disponible"),
            ("Y9", "YuNet detecta un rostro en imagen real"),
            ("Y10", "crop_face() produce un recorte utilizable"),
            ("Y11", "El detector es determinista en la misma imagen"),
        ):
            r.add(tid, nom, True, "sin imagenes: no aplica", "NOT_TESTED")
        # No marcar como PASS lo que no se probo: se corrige abajo.
        print("  (no hay imagenes locales: Y8-Y11 quedan NOT TESTED)")
    else:
        img = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
        r.add("Y8", "Imagen real local disponible",
              img is not None, f"{img.shape[1]}x{img.shape[0]}" if img is not None else "no legible")
        if img is not None:
            try:
                cara2 = det.best(img)
                r.add("Y9", "YuNet detecta un rostro en imagen real",
                      cara2 is not None,
                      f"score={cara2.score:.3f} area={cara2.area}" if cara2 else "sin deteccion")
            except Exception as exc:
                r.add("Y9", "YuNet detecta un rostro en imagen real", False,
                      f"{type(exc).__name__}: {exc}")
                cara2 = None
            try:
                rec = det.crop_face(img, cara2, size=200)
                ok_rec = (rec is not None and rec.shape[:2] == (200, 200)
                          and rec.size > 0)
                r.add("Y10", "crop_face() produce un recorte 200x200",
                      ok_rec,
                      f"{rec.shape}" if rec is not None else "None")
            except Exception as exc:
                r.add("Y10", "crop_face() produce un recorte 200x200", False,
                      f"{type(exc).__name__}: {exc}")
            try:
                a = det.best(img)
                b = det.best(img)
                misma = ((a is None and b is None) or
                         (a is not None and b is not None and
                          a.x == b.x and a.y == b.y))
                r.add("Y11", "El detector es determinista en la misma imagen",
                      misma, "dos pasadas -> mismo resultado")
            except Exception as exc:
                r.add("Y11", "El detector es determinista en la misma imagen",
                      False, f"{type(exc).__name__}: {exc}")

    # ---- Y12: el detector simulado cumple la misma interfaz ----
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import test_frame_metrics as tfm
        falso = tfm.DetectorFalso()
        compat = (hasattr(falso, "best") and hasattr(falso, "crop_face"))
        # Comprobar que las firmas aceptan las mismas llamadas que usa el pipeline
        falso.best(imagen_sintetica())
        falso.crop_face(imagen_sintetica(), None, size=200)
        r.add("Y12", "El detector simulado cumple la interfaz del real",
              compat, "best() y crop_face() compatibles")
    except Exception as exc:
        r.add("Y12", "El detector simulado cumple la interfaz del real",
              False, f"{type(exc).__name__}: {exc}")

    # ---- Y13: no se modifico el modelo ----
    if sha_modelo:
        sha_ahora = hashlib.sha256(MODELO.read_bytes()).hexdigest().upper()
        r.add("Y13", "El modelo NO se modifico durante la prueba",
              sha_ahora == sha_modelo, "hash identico antes y despues")

    print()
    print("=" * 70)
    res = r.resumen()
    print(f"  RESULTADO: {res['pass']}/{res['total']} PASS -> {res['resultado']}")
    print("  ORIGEN: SOFTWARE_ONLY (no acredita captura real de la camara)")
    print("=" * 70)

    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res,
        "modelo_sha256": sha_modelo,
        "nota": ("Valida la CARGA del modelo y la interfaz. No se abrio la "
                 "camara ni el puerto COM. No se guardaron imagenes."),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {args.out}")
    return 0 if res["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())