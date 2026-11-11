#!/usr/bin/env python3
"""Demo de inferencia facial en vivo con LBPH.

Reconoce el rostro usando el modelo entrenado, replicando EXACTAMENTE el
preprocesamiento de `src/preparar_dataset.py`:
    YuNet -> crop cuadrado -> escala de grises -> equalizeHist -> 200x200

Uso:
    python src/demo_inferencia.py --port COM11
    python src/demo_inferencia.py --port COM11 --threshold 70

No guarda imagenes. No entrena. No envia nada a Internet.

IMPORTANTE: con una sola identidad entrenada, el modelo SIEMPRE predice esa
persona. El umbral sirve para decidir "desconocido" por distancia, no para
discriminar entre varias personas.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.captura_facial import (  # noqa: E402
    CANVAS_H,
    CameraError,
    CaptureInstance,
    FrameCorrupt,
    SerialCamera,
    UiButton,
    build_buttons,
    draw_buttons,
    focus_window,
)
from src.detector_rostros import FaceDetector  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEMO_BUTTONS = [("quit", "SALIR")]


def preprocess(crop: np.ndarray) -> np.ndarray:
    """Mismo preprocesamiento que preparar_dataset.py."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    return gray


def load_identities(manifest: Path) -> dict[int, str]:
    import csv

    if not manifest.exists():
        return {}
    with manifest.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    names: dict[int, str] = {}
    for r in rows:
        try:
            names[int(r["label"])] = r.get("person_name", "?")
        except (ValueError, KeyError):
            continue
    return names


def main() -> int:
    ap = argparse.ArgumentParser(description="Demo de inferencia facial LBPH en vivo")
    ap.add_argument("--port", default="COM11")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--model", default="modelos/lbph/modelo_lbph.yml")
    ap.add_argument("--detector", default="models/face_detection_yunet_2023mar.onnx")
    ap.add_argument("--manifest", default="Fotografias/dataset/dataset_manifest.csv")
    ap.add_argument("--threshold", type=float, default=106.0,
                    help="Distancia LBPH maxima para aceptar identidad (menor = mas estricto). "
                         "Calibrado EN VIVO el 2026-11-11: 60 frames reales dieron 87.4-105.9 "
                         "(mediana 93.7, std 4.1). 106 = maximo observado, conserva +36 de margen "
                         "hasta el ruido aleatorio (141.9). El valor previo 75 se habia calibrado "
                         "solo con el test offline (46.4-72.3), de las mismas sesiones de "
                         "entrenamiento, y rechazaba el 100%% de los frames en vivo.")
    ap.add_argument("--report", default="evidence/facial_dataset/demo_inference_report.json")
    args = ap.parse_args()

    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        print("ERROR: falta cv2.face (opencv-contrib-python).")
        return 1
    model_path = Path(args.model)
    if not model_path.exists():
        print(f"ERROR: no existe {model_path}. Entrena primero con src/entrenar_lbph.py --confirm")
        return 1

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(str(model_path))
    detector = FaceDetector(args.detector)
    names = load_identities(Path(args.manifest))
    print(f"Modelo: {model_path}")
    print(f"Identidades: {names or '(sin manifiesto)'}")
    print(f"Umbral de distancia: {args.threshold}")

    instance = CaptureInstance(args.port)
    instance.acquire()
    cam = SerialCamera(args.port, timeout=20.0, verbose=False)
    window = "Demo inferencia LBPH (ESP32-CAM)"
    results: list[dict] = []
    dist_window: deque[float] = deque(maxlen=30)
    frames_ok = 0
    frames_err = 0
    last_dist: float | None = None
    last_label: int | None = None
    latencies: list[float] = []

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and param["quit"].hit(x, y):
            param["exit"] = True

    state: dict = {"exit": False}
    try:
        cam.open()
        instance.set_state("serial-open")
        cam.reset()
        cam.wait_ready()
        instance.set_state("demo")
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window, 640, CANVAS_H)
        cv2.moveWindow(window, 80, 40)
        cv2.setMouseCallback(window, on_mouse, {"quit": UiButton("quit", "SALIR", 8, 484, 51, 40),
                                               "exit_ref": state})
        print("\nDemo activa. Pulsa SALIR o 'q' para terminar.")

        while not state["exit"]:
            try:
                frame_bytes = cam.frame("P")
            except FrameCorrupt as exc:
                frames_err += 1
                print(f"[WARN] frame corrupto: {exc}")
                time.sleep(0.2)
                continue
            except CameraError as exc:
                print(f"ERROR: {exc}")
                break

            image = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                frames_err += 1
                time.sleep(0.2)
                continue
            frames_ok += 1

            t0 = time.perf_counter()
            face = detector.best(image)
            label = None
            dist = None
            verdict = "sin_rostro"
            if face is not None:
                crop = detector.crop_face(image, face, size=200)
                if crop is not None:
                    pred_label, pred_dist = recognizer.predict(preprocess(crop))
                    label = int(pred_label)
                    dist = float(pred_dist)
                    last_dist, last_label = dist, label
                    dist_window.append(dist)
                    verdict = "conocido" if dist <= args.threshold else "desconocido"
            latency = (time.perf_counter() - t0) * 1000
            latencies.append(latency)

            view = image.copy()
            if face is not None:
                color = (0, 200, 0) if verdict == "conocido" else (0, 165, 255)
                cv2.rectangle(view, (face.x, face.y), (face.x + face.w, face.y + face.h), color, 2)
            band = view.copy()
            cv2.rectangle(band, (0, 0), (view.shape[1], 92), (0, 0, 0), -1)
            cv2.addWeighted(band, 0.6, view, 0.4, 0, view)

            name = names.get(label, f"label {label}") if label is not None else "-"
            if dist is not None:
                margin = args.threshold - dist
                dist_line = (f"Distancia: {dist:.1f} / umbral {args.threshold:.0f} "
                             f"(margen {margin:+.1f}) | {verdict}")
                if dist_window:
                    dist_line += f" | mediana30: {sorted(dist_window)[len(dist_window)//2]:.1f}"
            else:
                dist_line = "Distancia: - (acerca el rostro a la camara)"
            lines = [
                f"LBPH en vivo | frames ok={frames_ok} err={frames_err}",
                f"Rostro: {'si' if face is not None else 'no'} | Identidad: {name}",
                dist_line,
                f"Latencia: {latency:.1f} ms | Media: {sum(latencies)/len(latencies):.1f} ms",
            ]
            y = 22
            for text in lines:
                cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (0, 0, 0), 2, cv2.LINE_AA)
                cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (255, 255, 255), 1, cv2.LINE_AA)
                y += 22

            canvas = cv2.copyMakeBorder(view, 0, max(0, CANVAS_H - view.shape[0]), 0, 0,
                                        cv2.BORDER_CONSTANT, value=(25, 25, 25))
            buttons = [("quit", "SALIR")]
            btns = [UiButton("quit", "SALIR", 8, 484, 51, 40)]
            draw_buttons(canvas, btns)
            cv2.imshow(window, canvas)
            now = time.time()
            if now - state.get("last_focus", 0) > 2.0:
                state["last_focus"] = now
                focus_window(window)
            key = cv2.waitKey(30) & 0xFF
            if key in (ord("q"), 27):
                break
            results.append({
                "verified_frames": frames_ok,
                "face": face is not None,
                "label": label,
                "distance": round(dist, 2) if dist is not None else None,
                "verdict": verdict,
                "latency_ms": round(latency, 2),
            })
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
    finally:
        try:
            cam.close()
        except Exception:
            pass
        instance.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass

    dists = [r["distance"] for r in results if r["distance"] is not None]
    report = {
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": str(model_path),
        "model_sha256": __import__("hashlib").sha256(model_path.read_bytes()).hexdigest().upper(),
        "threshold": args.threshold,
        "identities": {str(k): v for k, v in names.items()},
        "frames_ok": frames_ok,
        "frames_corrupt": frames_err,
        "frames_with_face": sum(1 for r in results if r["face"]),
        "verdicts": {
            "conocido": sum(1 for r in results if r["verdict"] == "conocido"),
            "desconocido": sum(1 for r in results if r["verdict"] == "desconocido"),
            "sin_rostro": sum(1 for r in results if r["verdict"] == "sin_rostro"),
        },
        "distance_min": round(min(dists), 2) if dists else None,
        "distance_max": round(max(dists), 2) if dists else None,
        "distance_mean": round(sum(dists) / len(dists), 2) if dists else None,
        "distance_median": round(sorted(dists)[len(dists) // 2], 2) if dists else None,
        "threshold_provenance": {
            "method": "calibracion con sesion EN VIVO (no con el test offline)",
            "calibrated": "2026-11-11",
            "live_samples": 60,
            "live_range": "87.4-105.9",
            "live_median": 93.7,
            "live_std": 4.1,
            "offline_test_range": "46.4-72.3",
            "noise_reference": 141.9,
            "previous_threshold": 75.0,
            "previous_threshold_issue": "fijado solo con el test offline, de las mismas "
                                        "sesiones de entrenamiento; rechazaba el 100% de los "
                                        "frames en vivo",
        },
        "latency_ms_mean": round(sum(latencies) / len(latencies), 2) if latencies else None,
        "latency_ms_min": round(min(latencies), 2) if latencies else None,
        "latency_ms_max": round(max(latencies), 2) if latencies else None,
        "limitation": "Una sola identidad: el modelo siempre predice esa clase. El rechazo de "
                      "DESCONOCIDOS no esta medido: no hay datos de otras personas. El umbral "
                      "separa 'similar al usuario' de 'ruido', no 'Fredy' de 'otra persona'.",
    }
    out = Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n" + "=" * 60)
    print(f"Frames OK={frames_ok} corruptos={frames_err}")
    print(f"Con rostro={report['frames_with_face']}")
    print(f"Veredictos: {report['verdicts']}")
    if dists:
        print(f"Distancia min/media/max: {report['distance_min']}/{report['distance_mean']}/{report['distance_max']}")
    print(f"Latencia media: {report['latency_ms_mean']} ms")
    print(f"Reporte: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())