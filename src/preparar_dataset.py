#!/usr/bin/env python3
"""Prepara el dataset LBPH a partir de las capturas aceptadas (Fase 2).

No entrena. Detecta/recorta rostros, convierte a gris, normaliza a 200x200 y
separa train/validation por grupo (sesión + pose) para evitar casi-duplicados.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import cv2

try:
    from detector_rostros import FaceDetector
except ImportError:
    from src.detector_rostros import FaceDetector

MANIFEST_FIELDS = [
    "processed_path",
    "label",
    "person_id",
    "person_name",
    "pose_code",
    "session_id",
    "split",
    "original",
    "face_quality",
]


def is_true(value: str) -> bool:
    return str(value).strip().lower() in {"true", "1", "si", "sí", "yes"}


def read_rows(metadata: Path) -> list[dict]:
    with metadata.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--metadata", default="Fotografias/Fredy/metadata.csv")
    ap.add_argument("--originals", default="Fotografias/Fredy/originales")
    ap.add_argument("--output", default="Fotografias/dataset")
    ap.add_argument("--model", default="models/face_detection_yunet_2023mar.onnx")
    ap.add_argument("--size", type=int, default=200)
    ap.add_argument("--validation-ratio", type=float, default=0.15)
    ap.add_argument("--test-ratio", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--min-accepted", type=int, default=40)
    ap.add_argument("--report", default="evidence/facial_dataset/dataset_distribution.json")
    ap.add_argument("--no-equalize", action="store_true")
    args = ap.parse_args()

    metadata = Path(args.metadata)
    originals = Path(args.originals)
    output = Path(args.output)
    if not metadata.exists():
        raise SystemExit(f"No existe {metadata}. Ejecuta primero la captura facial.")

    rows = read_rows(metadata)
    accepted = [r for r in rows if is_true(r.get("accepted", ""))]
    rejected = len(rows) - len(accepted)
    if not accepted:
        print("No hay capturas aceptadas; no se prepara el dataset.")
        return 3

    train_dir = output / "train"
    val_dir = output / "validation"
    test_dir = output / "test"
    for d in (train_dir, val_dir, test_dir):
        d.mkdir(parents=True, exist_ok=True)
    detector = FaceDetector(args.model)

    groups = sorted({f"{r.get('session_id','')}|{r.get('pose_code','')}" for r in accepted})
    rng = random.Random(args.seed)
    rng.shuffle(groups)
    n_test = max(1, round(len(groups) * args.test_ratio)) if len(groups) > 2 else 0
    n_val = max(1, round(len(groups) * args.validation_ratio)) if len(groups) > 1 else 0
    test_groups = set(groups[:n_test])
    val_groups = set(groups[n_test:n_test + n_val])

    manifest_rows: list[dict] = []
    skipped: list[dict] = []
    by_pose = defaultdict(lambda: {"train": 0, "validation": 0, "test": 0})
    by_split = Counter()

    for row in accepted:
        person_dir = originals.parent
        raw_name = row.get("filename", "")
        original = Path(raw_name)
        if not original.is_absolute():
            original = person_dir / original if ("/" in raw_name or "\\" in raw_name) else originals / original.name
        if not original.exists():
            skipped.append({"filename": raw_name, "reason": "archivo_no_existe"})
            continue
        image = cv2.imread(str(original), cv2.IMREAD_COLOR)
        if image is None:
            skipped.append({"filename": row.get("filename"), "reason": "jpeg_no_decodificable"})
            continue
        face = detector.best(image)
        if face is None:
            skipped.append({"filename": row.get("filename"), "reason": "sin_rostro"})
            continue
        crop = detector.crop_face(image, face=face, size=args.size)
        if crop is None:
            skipped.append({"filename": row.get("filename"), "reason": "recorte_vacio"})
            continue
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        if not args.no_equalize:
            gray = cv2.equalizeHist(gray)

        group = f"{row.get('session_id','')}|{row.get('pose_code','')}"
        if group in test_groups and len(groups) > 2:
            split = "test"
        elif group in val_groups and len(groups) > 1:
            split = "validation"
        else:
            split = "train"
        pose = row.get("pose_code", "NA")
        out_name = f"{row.get('person_name','person')}_{pose}_{row.get('image_id','img')}.png".replace(" ", "_")
        out_path = {"train": train_dir, "validation": val_dir, "test": test_dir}[split] / out_name
        cv2.imwrite(str(out_path), gray)
        by_pose[pose][split] += 1
        by_split[split] += 1
        manifest_rows.append({
            "processed_path": str(out_path).replace("\\", "/"),
            "label": row.get("person_id", "1"),
            "person_id": row.get("person_id", "1"),
            "person_name": row.get("person_name", "Fredy"),
            "pose_code": pose,
            "session_id": row.get("session_id", ""),
            "split": split,
            "original": str(original).replace("\\", "/"),
            "face_quality": row.get("face_quality", ""),
        })

    manifest_path = output / "dataset_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(manifest_rows)

    report = {
        "metadata": str(metadata),
        "accepted_rows": len(accepted),
        "rejected_rows": rejected,
        "prepared": len(manifest_rows),
        "skipped": skipped,
        "groups": len(groups),
        "validation_groups": sorted(val_groups),
        "test_groups": sorted(test_groups),
        "split_counts": dict(by_split),
        "by_pose": dict(by_pose),
        "min_accepted": args.min_accepted,
        "warning": "menos de min_accepted" if len(manifest_rows) < args.min_accepted else None,
        "image_size": args.size,
        "equalized": not args.no_equalize,
        "label": 1,
        "person": "Fredy",
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Aceptadas en metadata: {len(accepted)} | rechazadas: {rejected}")
    print(f"Preparadas: {len(manifest_rows)} | train={by_split['train']} validation={by_split['validation']} test={by_split['test']}")
    print(f"Grupos: {len(groups)} | validation groups: {sorted(val_groups)} | test groups: {sorted(test_groups)}")
    print(f"Manifiesto: {manifest_path}")
    print(f"Distribución: {report_path}")
    if len(manifest_rows) < args.min_accepted:
        print(f"ADVERTENCIA: menos de {args.min_accepted} imágenes aceptadas; NO entrenar aún.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
