"""Reconocimiento de emociones (SDD-EMO-01).

Modulo INDEPENDIENTE del reconocimiento facial:
  - Lee su propio modelo: modelos/lbph/emociones/modelo_emociones.yml
  - Lee su propio manifiesto: Fotografias/emociones/emociones_manifest.csv
  - NO toca modelos/lbph/modelo_lbph.yml ni Fotografias/dataset/

3 clases, 1 persona (decision del usuario): triste, alegre, sorprendido.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

EMO_DIR = ROOT / "Fotografias" / "emociones"
EMO_MANIFEST = EMO_DIR / "emociones_manifest.csv"
EMO_MODEL = ROOT / "modelos" / "lbph" / "emociones" / "modelo_emociones.yml"

# Etiquetas del entrenamiento de emociones.
EMOCIONES = {1: "triste", 2: "alegre", 3: "sorprendido"}

# Umbral propio de emociones. NO reutiliza el 106 del facial: las expresiones
# cambian mucho mas la textura que la identidad, asi que se calibra aparte.
UMBRAL_EMOCIONES = 90.0


def resumen_emociones() -> dict:
    """Estado del dataset y del modelo de emociones."""
    conteo: dict[str, int] = {v: 0 for v in EMOCIONES.values()}
    total = 0
    if EMO_MANIFEST.exists():
        try:
            with EMO_MANIFEST.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    e = (row.get("emocion") or "").strip()
                    if e in conteo:
                        conteo[e] += 1
                        total += 1
        except Exception:
            pass
    return {
        "total_fotos": total,
        "por_emocion": conteo,
        "minimo_recomendado": 20,
        "dataset_suficiente": all(n >= 20 for n in conteo.values()) and total > 0,
        "modelo_existe": EMO_MODEL.exists(),
        "modelo": str(EMO_MODEL.relative_to(ROOT)).replace("\\", "/"),
        "umbral": UMBRAL_EMOCIONES,
        "nota": ("Una sola persona. LBPH distingue texturas faciales, no "
                 "comprende emociones: los resultados son de demo, no un "
                 "detector de emociones fiable."),
    }


class EmotionRecognizer:
    """Envoltorio del LBPH de emociones. Devuelve None si no hay modelo."""

    def __init__(self) -> None:
        self.rec = None
        self.error = ""
        self._load()

    def _load(self) -> None:
        import cv2
        if not EMO_MODEL.exists():
            self.error = "modelo de emociones no entrenado"
            return
        try:
            self.rec = cv2.face.LBPHFaceRecognizer_create()
            self.rec.read(str(EMO_MODEL))
        except Exception as exc:
            self.rec = None
            self.error = f"{type(exc).__name__}: {exc}"

    def listo(self) -> bool:
        return self.rec is not None

    def predecir(self, gray200) -> dict:
        """Predice la emocion de un recorte gris de 200x200."""
        if self.rec is None:
            return {"ok": False, "error": self.error}
        try:
            label, dist = self.rec.predict(gray200)
            label = int(label)
            dist = float(dist)
            return {
                "ok": True,
                "label": label,
                "emocion": EMOCIONES.get(label, f"clase {label}"),
                "distancia": round(dist, 2),
                "umbral": UMBRAL_EMOCIONES,
                "segura": dist <= UMBRAL_EMOCIONES,
            }
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}