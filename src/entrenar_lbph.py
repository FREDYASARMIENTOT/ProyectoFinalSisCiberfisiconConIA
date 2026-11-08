#!/usr/bin/env python3
"""Entrena LBPH con el dataset preparado (Fase 2).

PROTEGIDO: no entrena sin --confirm y sin un mínimo de muestras. La misión
indica no entrenar hasta verificar calidad/cantidad; este script queda listo
pero no se ejecuta en la preparación.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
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
    ap.add_argument("--radius", type=int, default=1)
    ap.add_argument("--neighbors", type=int, default=8)
    ap.add_argument("--grid-x", type=int, default=8)
    ap.add_argument("--grid-y", type=int, default=8)
    args = ap.parse_args()

    if not args.confirm:
        print("Entrenamiento bloqueado: falta --confirm.")
        print("Primero verifica el dataset con src/preparar_dataset.py y revisa la distribución.")
        return 1
    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        print("ERROR: OpenCV no incluye cv2.face.LBPHFaceRecognizer_create (falta opencv-contrib-python).")
        return 1

    manifest = Path(args.manifest)
    if not manifest.exists():
        print(f"ERROR: no existe {manifest}")
        return 1
    rows = read_manifest(manifest)
    train = [r for r in rows if r.get("split") == "train"]
    val = [r for r in rows if r.get("split") == "validation"]
    test = [r for r in rows if r.get("split") == "test"]
    if len(train) < args.min_samples and not args.allow_small:
        print(f"ERROR: train tiene {len(train)} imágenes; mínimo {args.min_samples}. No se entrena.")
        return 2
    if not val:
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

    accuracy = correct / len(val) if val else 0.0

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

    report = {
        "train_samples": len(images),
        "validation_samples": len(val),
        "labels": sorted(set(labels)),
        "params": {
            "radius": args.radius,
            "neighbors": args.neighbors,
            "grid_x": args.grid_x,
            "grid_y": args.grid_y,
        },
        "accuracy_validation": round(accuracy, 4),
        "mean_confidence": round(sum(confidences) / len(confidences), 2) if confidences else None,
        "confusions": dict(per_label),
        "errors": errors,
        "test_samples": len(test),
        "accuracy_test": round(test_accuracy, 4) if test_accuracy is not None else None,
        "mean_confidence_test": round(sum(test_confidences) / len(test_confidences), 2) if test_confidences else None,
        "confusions_test": dict(test_per_label),
        "errors_test": test_errors,
        "model_path": str(out),
        "manifest": str(manifest),
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Modelo: {out}")
    print(f"Train: {len(images)} | Validation: {len(val)} | Accuracy: {accuracy:.2%}")
    print(f"Test: {len(test)} | Accuracy: {test_accuracy:.2%}" if test_accuracy is not None else "Test: sin muestras")
    print(f"Reporte: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
