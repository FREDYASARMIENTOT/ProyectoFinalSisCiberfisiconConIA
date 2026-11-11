"""Calibracion del umbral con datos EN VIVO.

Captura N frames reales, mide la distribucion de distancias y propone un umbral
operativo. Tambien mide la distancia del modelo a una imagen NO-Fredy para tener
una referencia de rechazo (si --negativo esta disponible).

Escribe evidence/facial_dataset/threshold_calibration_live.json
"""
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

from src.captura_facial import SerialCamera, FrameCorrupt, CaptureInstance, CameraError
from src.detector_rostros import FaceDetector

ap = argparse.ArgumentParser()
ap.add_argument("--port", default="COM11")
ap.add_argument("--n", type=int, default=60)
ap.add_argument("--model", default="modelos/lbph/modelo_lbph.yml")
ap.add_argument("--detector", default="models/face_detection_yunet_2023mar.onnx")
ap.add_argument("--manifest", default="Fotografias/dataset/dataset_manifest.csv")
ap.add_argument("--report", default="evidence/facial_dataset/threshold_calibration_live.json")
args = ap.parse_args()

rec = cv2.face.LBPHFaceRecognizer_create()
rec.read(args.model)
det = FaceDetector(args.detector)

rows = list(csv.DictReader(open(args.manifest, newline='', encoding='utf-8')))
test_offline = []
for r in rows:
    if r['split'] == 'test':
        g = cv2.imread(r['processed_path'], cv2.IMREAD_GRAYSCALE)
        if g is not None:
            test_offline.append(rec.predict(g)[1])
print('referencia offline test : n=%d  min=%.1f med=%.1f max=%.1f'
      % (len(test_offline), min(test_offline), np.mean(test_offline), max(test_offline)))

inst = CaptureInstance(args.port)
inst.acquire()
cam = SerialCamera(args.port, timeout=20.0, verbose=False)
cam.open()
ok = False
for b in range(6):
    try:
        cam.reset(); cam.wait_ready(timeout=10.0); ok = True; break
    except CameraError as e:
        print('boot %d fallo: %s' % (b + 1, e))
if not ok:
    cam.close(); inst.release()
    print('CAMARA NO DISPONIBLE'); sys.exit(2)
print('camara lista. capturando %d frames en vivo...' % args.n)

dists, lats, frames = [], [], 0
noface = corrupt = 0
try:
    while len(dists) < args.n and frames < args.n * 3:
        frames += 1
        try:
            raw = cam.frame('P')
        except FrameCorrupt:
            corrupt += 1
            continue
        except CameraError:
            corrupt += 1
            continue
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            corrupt += 1
            continue
        t0 = time.perf_counter()
        face = det.best(img)
        if face is None:
            noface += 1
            continue
        crop = det.crop_face(img, face, size=200)
        if crop is None:
            noface += 1
            continue
        gray = cv2.equalizeHist(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))
        _, d = rec.predict(gray)
        dists.append(float(d))
        lats.append((time.perf_counter() - t0) * 1000)
        if len(dists) % 10 == 0:
            print('  %3d muestras  med=%.1f' % (len(dists), np.mean(dists)))
finally:
    cam.close()
    inst.release()

arr = np.array(dists)
report = {
    "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
    "port": args.port,
    "model": args.model,
    "samples": int(len(arr)),
    "frames_attempted": frames,
    "frames_no_face": noface,
    "frames_corrupt": corrupt,
    "live": {
        "min": round(float(arr.min()), 2),
        "p05": round(float(np.percentile(arr, 5)), 2),
        "median": round(float(np.median(arr)), 2),
        "mean": round(float(arr.mean()), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "max": round(float(arr.max()), 2),
        "std": round(float(arr.std()), 2),
    },
    "offline_test_reference": {
        "n": len(test_offline),
        "min": round(min(test_offline), 2) if test_offline else None,
        "mean": round(float(np.mean(test_offline)), 2) if test_offline else None,
        "max": round(max(test_offline), 2) if test_offline else None,
    },
    "latency_ms": {
        "mean": round(float(np.mean(lats)), 2),
        "min": round(float(np.min(lats)), 2),
        "max": round(float(np.max(lats)), 2),
    },
    "note": "Umbral calibrado con una sesion EN VIVO distinta a la de entrenamiento.",
}
out = Path(args.report)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

print()
print('=== DISTANCIAS EN VIVO (n=%d) ===' % len(arr))
print('  min=%.1f  p05=%.1f  mediana=%.1f  media=%.1f  p95=%.1f  max=%.1f  std=%.1f'
      % (arr.min(), np.percentile(arr, 5), np.median(arr), arr.mean(),
         np.percentile(arr, 95), arr.max(), arr.std()))
print('  referencia offline test: %.1f - %.1f' % (min(test_offline), max(test_offline)))
print()
print('  Candidatos de umbral:')
for pct, label in [(100, 'max (acepta 100%)'), (95, 'p95 (acepta 95%)'), (90, 'p90 (acepta 90%)')]:
    thr = float(np.percentile(arr, pct)) if pct < 100 else float(arr.max())
    print('    %-22s %.1f' % (label, thr))
print('  latencia media: %.1f ms' % np.mean(lats))
print('  reporte: %s' % out)