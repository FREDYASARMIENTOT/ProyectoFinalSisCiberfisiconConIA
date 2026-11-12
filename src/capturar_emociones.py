"""Captura guiada de emociones (SDD-EMO-01, Fase E1).

Captura fotos del rostro para 3 emociones: triste, alegre, sorprendido.
Usa el MISMO detector YuNet y el MISMO recorte que el reconocimiento facial,
pero en RUTAS SEPARADAS: no toca el dataset ni el modelo facial.

Uso:
    .\\.venv\\Scripts\\python.exe src\\capturar_emociones.py --emocion alegre
    .\\.venv\\Scripts\\python.exe src\\capturar_emociones.py --resumen
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np

from src.captura_facial import CameraError, CaptureInstance, FrameCorrupt, SerialCamera
from src.detector_rostros import FaceDetector

ROOT = Path(__file__).resolve().parents[1]

# Rutas NUEVAS: no se toca Fotografias/dataset ni modelos/lbph/modelo_lbph.yml
EMO_ROOT = ROOT / "Fotografias" / "emociones"
EMO_MANIFEST = EMO_ROOT / "emociones_manifest.csv"
EMO_MODEL_DIR = ROOT / "modelos" / "lbph" / "emociones"

PERSONA = "Fredy"

EMOCIONES = {
    "triste": {
        "id": 1,
        "instruccion": "Pon cara TRISTE: cejas hacia arriba por dentro, comisuras hacia abajo.",
    },
    "alegre": {
        "id": 2,
        "instruccion": "Pon cara ALEGRE: sonrisa amplia, ojos ligeramente entornados.",
    },
    "sorprendido": {
        "id": 3,
        "instruccion": "Pon cara SORPRENDIDO: cejas altas, ojos muy abiertos, boca abierta.",
    },
}

MANIFEST_FIELDS = [
    "processed_path", "label", "emocion", "persona", "session_id",
    "split", "original", "face_quality", "captured_at",
]


def cargar_manifiesto() -> list[dict]:
    if not EMO_MANIFEST.exists():
        return []
    with EMO_MANIFEST.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def escribir_manifiesto(rows: list[dict]) -> None:
    EMO_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with EMO_MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(rows)


def resumen() -> dict:
    rows = cargar_manifiesto()
    by: dict[str, int] = {e: 0 for e in EMOCIONES}
    for r in rows:
        e = r.get("emocion", "")
        if e in by:
            by[e] += 1
    return {
        "total": len(rows),
        "por_emocion": by,
        "minimo_recomendado": 20,
        "suficiente": all(v >= 20 for v in by.values()),
        "modelo_existe": (EMO_MODEL_DIR / "modelo_emociones.yml").exists(),
    }


def capturar(emocion: str, cantidad: int, port: str, umbral_calidad: float) -> int:
    if emocion not in EMOCIONES:
        print(f"ERROR: emocion desconocida '{emocion}'. Usa: {', '.join(EMOCIONES)}")
        return 2

    cfg = EMOCIONES[emocion]
    destino = EMO_ROOT / emocion
    destino.mkdir(parents=True, exist_ok=True)
    detector = FaceDetector(ROOT / "models" / "face_detection_yunet_2023mar.onnx")
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    print("=" * 64)
    print(f" CAPTURA DE EMOCION: {emocion.upper()}  (clase {cfg['id']})")
    print("=" * 64)
    print(f"  {cfg['instruccion']}")
    print(f"  Objetivo: {cantidad} fotos | destino: {destino}")
    print()

    inst = CaptureInstance(port)
    inst.acquire()
    cam = SerialCamera(port, timeout=20.0, verbose=False)
    cam.open()

    ok_boot = False
    for intento in range(1, 7):
        try:
            cam.reset()
            cam.wait_ready(timeout=10.0)
            ok_boot = True
            print(f"  camara lista (intento {intento})")
            break
        except CameraError:
            print(f"  intento {intento}: camara no inicializo, reintentando…")
            time.sleep(2)
    if not ok_boot:
        print("  NO SE PUDO INICIAR LA CAMARA")
        cam.close()
        inst.release()
        return 3

    rows = cargar_manifiesto()
    guardadas = 0
    intentos = 0
    try:
        while guardadas < cantidad and intentos < cantidad * 4:
            intentos += 1
            try:
                raw = cam.frame("P")
            except (FrameCorrupt, CameraError) as exc:
                print(f"    frame descartado: {type(exc).__name__}")
                continue
            img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            face = detector.best(img)
            if face is None:
                print("    sin rostro")
                continue
            crop = detector.crop_face(img, face, size=200)
            if crop is None:
                continue
            gray = cv2.equalizeHist(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))
            # Control de calidad minimo: evitamos frames corruptos (~2x tamano)
            sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            if len(raw) > 40000 or sharp < umbral_calidad:
                print(f"    descartado (bytes={len(raw)} nitidez={sharp:.0f})")
                continue

            guardadas += 1
            nombre = f"{PERSONA}_{emocion}_{session_id}_{guardadas:02d}.png"
            out = destino / nombre
            cv2.imwrite(str(out), gray)
            rows.append({
                "processed_path": str(out.relative_to(ROOT)).replace("\\", "/"),
                "label": str(cfg["id"]),
                "emocion": emocion,
                "persona": PERSONA,
                "session_id": session_id,
                "split": "train",     # se reparte al entrenar
                "original": "",
                "face_quality": f"{sharp:.1f}",
                "captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            })
            print(f"    [{guardadas}/{cantidad}] {nombre}  nitidez={sharp:.0f}")
    finally:
        cam.close()
        inst.release()
        escribir_manifiesto(rows)

    print()
    print(f"  Guardadas {guardadas} fotos de '{emocion}'")
    r = resumen()
    print(f"  Totales: {r['por_emocion']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Captura de emociones (SDD-EMO-01)")
    ap.add_argument("--emocion", choices=list(EMOCIONES), default="")
    ap.add_argument("--cantidad", type=int, default=25)
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--calidad-min", type=float, default=25.0)
    ap.add_argument("--resumen", action="store_true")
    args = ap.parse_args()

    if args.resumen or not args.emocion:
        r = resumen()
        print("=" * 64)
        print(" RESUMEN DEL DATASET DE EMOCIONES")
        print("=" * 64)
        for e, n in r["por_emocion"].items():
            marca = "OK " if n >= r["minimo_recomendado"] else "FALTA"
            print(f"  {marca} {e:14} {n:3d} fotos (minimo {r['minimo_recomendado']})")
        print(f"  total: {r['total']}  |  modelo entrenado: {r['modelo_existe']}")
        if not args.emocion:
            print("\n  Uso: --emocion triste|alegre|sorprendido")
        return 0

    return capturar(args.emocion, args.cantidad, args.port, args.calidad_min)


if __name__ == "__main__":
    raise SystemExit(main())