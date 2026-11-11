"""Pipeline de inferencia en hilo con anotacion (SDD-WEB-01, F1-02/F1-03).

Corre en un hilo propio: captura -> YuNet -> LBPH -> umbral -> anota el frame.
La web solo lee el ultimo frame anotado (buffer de tamano 1), asi el streaming
nunca bloquea la inferencia.

Reglas de color (RF-W03 / RF-W04):
    rojo  = sin rostro, o rostro cuya distancia supera el umbral (desconocido)
    verde = rostro con distancia <= umbral (conocido)
"""

from __future__ import annotations

import csv
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from src.captura_facial import CameraError
from src.detector_rostros import FaceDetector
from src.web.fuente_frames import FrameSourceSelection, SourceInfo, select_source

ROOT = Path(__file__).resolve().parents[2]

NAME_FULL = "Fredy Alejandro Sarmiento Torres"
COLOR_OK = (0, 200, 0)      # verde BGR
COLOR_NO = (0, 0, 255)      # rojo BGR


def load_identity_name(manifest: Path) -> str:
    """Lee el nombre de la persona entrenada. Fija el nombre completo (R5)."""
    if manifest.exists():
        try:
            with manifest.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if row.get("person_name"):
                        return NAME_FULL
        except Exception:
            pass
    return NAME_FULL


@dataclass
class InferenceState:
    """Estado observable por la web (/api/status)."""

    running: bool = False
    face_detected: bool = False
    known: bool = False
    identity: str = ""
    distance: float | None = None
    threshold: float = 106.0
    verdict: str = "sin_rostro"
    latency_ms: float = 0.0
    latency_mean_ms: float = 0.0
    frames_ok: int = 0
    frames_error: int = 0
    last_frame_at: str = ""
    last_error: str = ""
    distances: list[float] = field(default_factory=list)
    source: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        dists = self.distances
        return {
            "running": self.running,
            "face_detected": self.face_detected,
            "known": self.known,
            "identity": self.identity,
            "distance": round(self.distance, 2) if self.distance is not None else None,
            "threshold": self.threshold,
            "verdict": self.verdict,
            "latency_ms": round(self.latency_ms, 2),
            "latency_mean_ms": round(self.latency_mean_ms, 2),
            "frames_ok": self.frames_ok,
            "frames_error": self.frames_error,
            "last_frame_at": self.last_frame_at,
            "last_error": self.last_error,
            "distance_min": round(min(dists), 2) if dists else None,
            "distance_max": round(max(dists), 2) if dists else None,
            "source": self.source,
            "notes": self.notes,
            "events": self.events[-25:],
        }


def annotate(frame: np.ndarray, state: InferenceState, face) -> np.ndarray:
    """Dibuja el recuadro rojo/verde y la etiqueta (RF-W03/W04/W05)."""
    view = frame.copy()
    h, w = view.shape[:2]

    # Banda superior semitransparente para el texto.
    band = view.copy()
    cv2.rectangle(band, (0, 0), (w, 92), (0, 0, 0), -1)
    cv2.addWeighted(band, 0.62, view, 0.38, 0, view)

    if face is not None:
        color = COLOR_OK if state.known else COLOR_NO
        cv2.rectangle(view, (face.x, face.y),
                      (face.x + face.w, face.y + face.h), color, 3)
        # Nombre sobre la caja, con fondo para legibilidad.
        label = NAME_FULL if state.known else "No reconocido"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        y0 = max(0, face.y - th - 10)
        cv2.rectangle(view, (face.x, y0), (face.x + tw + 12, face.y), color, -1)
        cv2.putText(view, label, (face.x + 6, face.y - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)

    if state.distance is not None:
        margin = state.threshold - state.distance
        line2 = (f"Distancia {state.distance:.1f} / umbral {state.threshold:.0f} "
                 f"(margen {margin:+.1f}) | {state.verdict}")
    else:
        line2 = "Distancia - | sin rostro"

    lines = [
        f"Inferencia en vivo | fuente: {state.source.get('kind', '?')} | frames {state.frames_ok}",
        f"{'Rostro detectado' if state.face_detected else 'Sin rostro'} | {line2}",
        f"Latencia {state.latency_ms:.1f} ms (media {state.latency_mean_ms:.1f} ms)",
    ]
    y = 24
    for text in lines:
        cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(view, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
        y += 26
    return view


class InferencePipeline:
    """Hilo de captura + inferencia. Publica el ultimo frame anotado."""

    def __init__(self, port: str = "COM11", threshold: float = 106.0,
                 model: str = "modelos/lbph/modelo_lbph.yml",
                 detector: str = "models/face_detection_yunet_2023mar.onnx",
                 manifest: str = "Fotografias/dataset/dataset_manifest.csv",
                 preferred: str = "auto", wifi_url: str = ""):
        self.port = port
        self.threshold = threshold
        self.model_path = ROOT / model
        self.detector_path = ROOT / detector
        self.manifest_path = ROOT / manifest
        self.preferred = preferred
        self.wifi_url = wifi_url

        self.state = InferenceState(threshold=threshold, identity=NAME_FULL)
        self._lock = threading.Lock()
        self._frame_lock = threading.Lock()
        self._annotated: bytes | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._source = None
        self._selection: FrameSourceSelection | None = None
        self._recognizer = None
        self._detector = None

    # ---- ciclo de vida -----------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="inferencia", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10.0)
        self.state.running = False

    def annotated_jpeg(self) -> bytes | None:
        with self._frame_lock:
            return self._annotated

    def snapshot(self) -> dict:
        with self._lock:
            self.state.source = self._selection.info.as_dict() if self._selection else {}
            return self.state.as_dict()

    # ---- hilo --------------------------------------------------------------
    def _run(self) -> None:
        try:
            if not self.model_path.exists():
                raise CameraError(f"No existe el modelo {self.model_path}")
            self._recognizer = cv2.face.LBPHFaceRecognizer_create()
            self._recognizer.read(str(self.model_path))
            self._detector = FaceDetector(self.detector_path)
            self.state.identity = load_identity_name(self.manifest_path)
        except Exception as exc:
            self.state.last_error = f"init: {type(exc).__name__}: {exc}"
            self.state.running = False
            return

        # Bucle exterior: selecciona fuente y se recupera si cae (NFR-W03).
        while not self._stop.is_set():
            try:
                self._selection = select_source(self.preferred, self.port, self.wifi_url)
                self._source = self._selection.source
                with self._lock:
                    self.state.notes = list(self._selection.notes)
                self._source.open()
                self.state.running = True
                self.state.last_error = ""
                self._add_event("fuente-abierta",
                                f"{self._selection.info.kind.value}: {self._selection.info.detail}")
                self._loop_frames()
            except CameraError as exc:
                self.state.running = False
                self.state.last_error = str(exc)
                self._add_event("fuente-error", str(exc))
            except Exception as exc:
                self.state.running = False
                self.state.last_error = f"{type(exc).__name__}: {exc}"
                self._add_event("error", self.state.last_error)
            finally:
                try:
                    if self._source:
                        self._source.close()
                except Exception:
                    pass
            if self._stop.is_set():
                break
            # Espera antes de reintentar (permite tambien el fallback Wi-Fi).
            self._add_event("reintento", "reintentando fuente en 8 s")
            self._stop.wait(8.0)
        self.state.running = False

    def _loop_frames(self) -> None:
        lats: list[float] = []
        while not self._stop.is_set():
            try:
                frame = self._source.read()
            except CameraError as exc:
                raise CameraError(f"lectura: {exc}") from exc
            except Exception as exc:
                raise CameraError(f"lectura: {type(exc).__name__}: {exc}") from exc

            if frame is None:
                with self._lock:
                    self.state.frames_error += 1
                continue

            t0 = time.perf_counter()
            face = self._detector.best(frame)
            label = dist = None
            verdict = "sin_rostro"
            known = False
            if face is not None:
                crop = self._detector.crop_face(frame, face, size=200)
                if crop is not None:
                    gray = cv2.equalizeHist(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))
                    pred, d = self._recognizer.predict(gray)
                    label, dist = int(pred), float(d)
                    known = dist <= self.threshold
                    verdict = "conocido" if known else "desconocido"
            latency = (time.perf_counter() - t0) * 1000
            lats.append(latency)
            if len(lats) > 200:
                lats.pop(0)

            with self._lock:
                self.state.face_detected = face is not None
                self.state.known = known
                self.state.distance = dist
                self.state.verdict = verdict
                self.state.latency_ms = latency
                self.state.latency_mean_ms = sum(lats) / len(lats)
                self.state.frames_ok += 1
                self.state.last_frame_at = datetime.now().astimezone().isoformat(timespec="seconds")
                if dist is not None:
                    self.state.distances.append(dist)
                    if len(self.state.distances) > 500:
                        self.state.distances.pop(0)
                snapshot = InferenceState(**{**self.state.__dict__})

            view = annotate(frame, snapshot, face)
            ok, buf = cv2.imencode(".jpg", view, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if ok:
                with self._frame_lock:
                    self._annotated = buf.tobytes()

    def _add_event(self, kind: str, detail: str) -> None:
        with self._lock:
            self.state.events.append({
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "kind": kind,
                "detail": detail,
            })
            if len(self.state.events) > 200:
                self.state.events.pop(0)