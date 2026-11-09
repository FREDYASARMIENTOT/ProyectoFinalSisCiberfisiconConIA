#!/usr/bin/env python3
"""Entrena LBPH con el dataset preparado (Fase 2).

PROTEGIDO: no entrena sin --confirm y sin un mínimo de muestras. La misión
indica no entrenar hasta verificar calidad/cantidad; este script queda listo
pero no se ejecuta en la preparación.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np


def read_manifest(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="Fotografias/dataset/dataset_manifest.csv")
    ap.add_argument("--output", default="modelos/lbph/modelo_lbph.yml")
    ap.add_argument("--report", default="evidence/facial_dataset/lbph_training_report.json")
    ap.add_argument("--min-samples", type=int, default=40)
    ap.add_argument("--confirm", action="store_true", help="Requerido para entrenar")
    ap.add_argument("--allow-small", action="store_true", help="Permitir menos de min-samples (no recomendado)")
    ap.add_argument("--pilot", action="store_true", help="Entrenamiento experimental con los datos disponibles, sin tocar el modelo definitivo")
    ap.add_argument("--radius", type=int, default=1)
    ap.add_argument("--neighbors", type=int, default=8)
    ap.add_argument("--grid-x", type=int, default=8)
    ap.add_argument("--grid-y", type=int, default=8)
    args = ap.parse_args()

    if not args.confirm and not args.pilot:
        print("Entrenamiento bloqueado: falta --confirm (o usa --pilot para la prueba experimental).")
        print("Primero verifica el dataset con src/preparar_dataset.py y revisa la distribución.")
        return 1
    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        print("ERROR: OpenCV no incluye cv2.face.LBPHFaceRecognizer_create (falta opencv-contrib-python).")
        return 1

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if args.pilot:
        if args.output == "modelos/lbph/modelo_lbph.yml":
            args.output = f"modelos/lbph/piloto/modelo_lbph_piloto_{stamp}.yml"
        if args.report == "evidence/facial_dataset/lbph_training_report.json":
            args.report = "evidence/facial_dataset/lbph_pilot_report.json"

    manifest = Path(args.manifest)
    if not manifest.exists():
        print(f"ERROR: no existe {manifest}")
        return 1
    rows = read_manifest(manifest)
    train = [r for r in rows if r.get("split") == "train"]
    val = [r for r in rows if r.get("split") == "validation"]
    test = [r for r in rows if r.get("split") == "test"]
    if len(train) < args.min_samples and not (args.allow_small or args.pilot):
        print(f"ERROR: train tiene {len(train)} imágenes; mínimo {args.min_samples}. No se entrena.")
        return 2
    if not val and not args.pilot:
        print("ERROR: no hay imágenes de validación; no se puede evaluar.")
        return 2

    images: list = []
    labels: list[int] = []
    for r in train:
        img = cv2.imread(r["processed_path"], cv2.IMREAD_GRAYSCALE)
        if img is None:
            print(f"ADVERTENCIA: no se pudo leer {r['processed_path']}")
            continue
        images.append(img)
        labels.append(int(r["label"]))
    if not images:
        print("ERROR: no hay imágenes válidas de entrenamiento.")
        return 2

    model = cv2.face.LBPHFaceRecognizer_create(
        radius=args.radius, neighbors=args.neighbors, grid_x=args.grid_x, grid_y=args.grid_y
    )
    model.train(images, np.array(labels, dtype="int32"))

    correct = 0
    confidences: list[float] = []
    errors: list[dict] = []
    per_label = Counter()
    for r in val:
        img = cv2.imread(r["processed_path"], cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        label, confidence = model.predict(img)
        expected = int(r["label"])
        per_label[f"{expected}->{label}"] += 1
        confidences.append(float(confidence))
        if int(label) == expected:
            correct += 1
        else:
            errors.append({"file": r["processed_path"], "expected": expected, "predicted": int(label),
                           "confidence": round(float(confidence), 2)})

    accuracy = correct / len(val) if val else None

    test_correct = 0
    test_confidences: list[float] = []
    test_errors: list[dict] = []
    test_per_label = Counter()
    for r in test:
        img = cv2.imread(r["processed_path"], cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        label, confidence = model.predict(img)
        expected = int(r["label"])
        test_per_label[f"{expected}->{label}"] += 1
        test_confidences.append(float(confidence))
        if int(label) == expected:
            test_correct += 1
        else:
            test_errors.append({"file": r["processed_path"], "expected": expected, "predicted": int(label),
                                "confidence": round(float(confidence), 2)})
    test_accuracy = test_correct / len(test) if test else None
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    model.save(str(out))
    model_sha = hashlib.sha256(out.read_bytes()).hexdigest().upper()

    self_prediction = None
    if args.pilot:
        label, confidence = model.predict(images[0])
        self_prediction = {
            "label": int(label),
            "confidence": round(float(confidence), 2),
            "note": "predicción sobre la misma imagen de entrenamiento; NO es validación",
        }

    report = {
        "mode": "pilot" if args.pilot else "final",
        "pilot": args.pilot,
        "train_samples": len(images),
        "validation_samples": len(val),
        "test_samples": len(test),
        "labels": sorted(set(labels)),
        "params": {
            "radius": args.radius,
            "neighbors": args.neighbors,
            "grid_x": args.grid_x,
            "grid_y": args.grid_y,
            "threshold": None,
        },
        "accuracy_validation": round(accuracy, 4) if accuracy is not None else None,
        "mean_confidence": round(sum(confidences) / len(confidences), 2) if confidences else None,
        "confusions": dict(per_label),
        "errors": errors,
        "accuracy_test": round(test_accuracy, 4) if test_accuracy is not None else None,
        "mean_confidence_test": round(sum(test_confidences) / len(test_confidences), 2) if test_confidences else None,
        "confusions_test": dict(test_per_label),
        "errors_test": test_errors,
        "self_prediction": self_prediction,
        "evaluation": "NO_INDEPENDENT_DATA" if not val and not test else "available",
        "model_path": str(out),
        "model_sha256": model_sha,
        "manifest": str(manifest),
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.pilot:
        md = Path("evidence/facial_dataset/LBPH_PILOT_REPORT.md")
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(
            "# LBPH PILOT REPORT\n\n"
            f"- Fecha: {datetime.now().astimezone().isoformat(timespec='seconds')}\n"
            f"- Modo: **piloto**\n"
            f"- Imágenes de entrenamiento: **{len(images)}**\n"
            f"- Etiquetas: {sorted(set(labels))}\n"
            f"- Validación: {len(val)} | Test: {len(test)}\n"
            f"- Parámetros: radius={args.radius}, neighbors={args.neighbors}, grid_x={args.grid_x}, grid_y={args.grid_y}\n"
            f"- Umbral: no calibrado\n"
            f"- Modelo: `{out}`\n"
            f"- SHA-256: `{model_sha}`\n"
            f"- Autopredicción: {self_prediction}\n\n"
            "> Con una sola imagen, esto es una **prueba de ejecución del algoritmo**, "
            "no un reconocedor facial validado. No hay métricas de validación/test independientes.\n",
            encoding="utf-8",
        )

    print(f"Modelo: {out}")
    print(f"SHA256: {model_sha}")
    print(f"Train: {len(images)} | Validation: {len(val)}")
    if accuracy is not None:
        print(f"Accuracy validación: {accuracy:.2%}")
    if test_accuracy is not None:
        print(f"Accuracy test: {test_accuracy:.2%}")
    print(f"Reporte: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
