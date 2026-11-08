"""Detección y control de calidad de rostros para la Fase 2.

Usa YuNet (ONNX) de OpenCV. No entrena ni reconoce personas: solo detecta
rostros y calcula métricas para decidir si una captura es aceptable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "face_detection_yunet_2023mar.onnx"


@dataclass
class Face:
    x: int
    y: int
    w: int
    h: int
    score: float
    landmarks: tuple[tuple[float, float], ...] = ()

    @property
    def area(self) -> int:
        return self.w * self.h

    def as_dict(self) -> dict:
        return {
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "score": round(self.score, 3),
            "landmarks": [[round(x, 1), round(y, 1)] for x, y in self.landmarks],
        }


@dataclass
class QualityResult:
    face_detected: bool
    accepted: bool
    face_quality: float
    rejection_reason: str
    brightness: float
    sharpness: float
    face_width: int
    face_ratio: float
    box: dict = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
    dark_ratio: float = 0.0
    bright_ratio: float = 0.0
    center_offset: float = 0.0
    landmarks_visible: bool = False

    def as_dict(self) -> dict:
        return {
            "face_detected": self.face_detected,
            "accepted": self.accepted,
            "face_quality": round(self.face_quality, 1),
            "rejection_reason": self.rejection_reason,
            "brightness": round(self.brightness, 1),
            "sharpness": round(self.sharpness, 1),
            "face_width": self.face_width,
            "face_ratio": round(self.face_ratio, 3),
            "dark_ratio": round(self.dark_ratio, 3),
            "bright_ratio": round(self.bright_ratio, 3),
            "center_offset": round(self.center_offset, 3),
            "landmarks_visible": self.landmarks_visible,
            "box": self.box,
        }


class FaceDetector:
    def __init__(self, model_path: str | Path = DEFAULT_MODEL, score_threshold: float = 0.6, nms: float = 0.3):
        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"No existe el modelo YuNet: {self.model_path}. "
                "Descárgalo en models/face_detection_yunet_2023mar.onnx"
            )
        self.detector = cv2.FaceDetectorYN.create(
            str(self.model_path), "", (320, 320), score_threshold, nms, 5000
        )

    def detect(self, image_bgr: np.ndarray) -> list[Face]:
        h, w = image_bgr.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(image_bgr)
        if faces is None:
            return []
        result: list[Face] = []
        for f in faces:
            x, y, fw, fh = [int(round(v)) for v in f[:4]]
            x = max(0, min(x, w - 1))
            y = max(0, min(y, h - 1))
            fw = max(1, min(fw, w - x))
            fh = max(1, min(fh, h - y))
            pts = tuple((float(f[4 + i * 2]), float(f[5 + i * 2])) for i in range(5))
            result.append(Face(x, y, fw, fh, float(f[-1]), pts))
        return result

    def best(self, image_bgr: np.ndarray) -> Face | None:
        faces = self.detect(image_bgr)
        if not faces:
            return None
        return max(faces, key=lambda f: (f.area, f.score))

    @staticmethod
    def _crop_square(image_bgr: np.ndarray, face: Face, margin: float = 0.25) -> np.ndarray:
        h, w = image_bgr.shape[:2]
        cx, cy = face.x + face.w / 2, face.y + face.h / 2
        side = max(face.w, face.h) * (1 + 2 * margin)
        x0 = max(0, int(cx - side / 2))
        y0 = max(0, int(cy - side / 2))
        x1 = min(w, int(cx + side / 2))
        y1 = min(h, int(cy + side / 2))
        return image_bgr[y0:y1, x0:x1]

    @staticmethod
    def _ahash(gray: np.ndarray, size: int = 16) -> int:
        small = cv2.resize(gray, (size, size), interpolation=cv2.INTER_AREA)
        mean = float(small.mean())
        bits = 0
        for i, v in enumerate(small.flatten()):
            if v >= mean:
                bits |= 1 << i
        return bits

    @staticmethod
    def _hamming(a: int, b: int) -> int:
        return (a ^ b).bit_count()

    def evaluate(
        self,
        image_bgr: np.ndarray,
        *,
        min_face_width: int = 100,
        min_brightness: float = 35.0,
        max_brightness: float = 225.0,
        min_sharpness: float = 20.0,
        duplicate_distance: int = 4,
        recent_hashes: tuple[int, ...] = (),
    ) -> QualityResult:
        face = self.best(image_bgr)
        if face is None:
            return QualityResult(
                face_detected=False,
                accepted=False,
                face_quality=0.0,
                rejection_reason="sin_rostro",
                brightness=0.0,
                sharpness=0.0,
                face_width=0,
                face_ratio=0.0,
                reasons=["sin_rostro"],
            )

        crop = self._crop_square(image_bgr, face, margin=0.2)
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.size else np.zeros((1, 1), np.uint8)
        brightness = float(gray.mean())
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        dark_ratio = float((gray < 30).mean())
        bright_ratio = float((gray > 240).mean())
        h, w = image_bgr.shape[:2]
        face_ratio = face.area / float(w * h)
        center_x = (face.x + face.w / 2.0) / w
        center_y = (face.y + face.h / 2.0) / h
        center_offset = max(abs(center_x - 0.5), abs(center_y - 0.5))
        landmarks_visible = bool(face.landmarks) and all(
            0 <= px < w and 0 <= py < h for px, py in face.landmarks
        )
        ahash = self._ahash(gray)

        reasons: list[str] = []
        if face.w < min_face_width:
            reasons.append("rostro_pequeno")
        if brightness < min_brightness or dark_ratio > 0.50:
            reasons.append("muy_oscuro")
        if brightness > max_brightness or bright_ratio > 0.30:
            reasons.append("muy_claro")
        if sharpness < min_sharpness:
            reasons.append("borroso")
        if center_offset > 0.30:
            reasons.append("fuera_de_encuadre")
        if not landmarks_visible:
            reasons.append("ojos_boca_no_visibles")
        if any(self._hamming(ahash, prev) <= duplicate_distance for prev in recent_hashes):
            reasons.append("duplicado")

        brightness_score = max(0.0, 1.0 - abs(brightness - 128.0) / 128.0)
        sharpness_score = min(1.0, sharpness / 100.0)
        size_score = min(1.0, face.w / 200.0)
        center_score = max(0.0, 1.0 - center_offset / 0.5)
        quality = round(
            100.0
            * (0.30 * brightness_score + 0.35 * sharpness_score + 0.20 * size_score + 0.15 * center_score),
            1,
        )
        accepted = not reasons

        return QualityResult(
            face_detected=True,
            accepted=accepted,
            face_quality=quality,
            rejection_reason=";".join(reasons),
            brightness=brightness,
            sharpness=sharpness,
            face_width=face.w,
            face_ratio=face_ratio,
            box=face.as_dict(),
            reasons=reasons,
            dark_ratio=dark_ratio,
            bright_ratio=bright_ratio,
            center_offset=center_offset,
            landmarks_visible=landmarks_visible,
        )

    @staticmethod
    def average_hash(image_bgr: np.ndarray) -> int:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        return FaceDetector._ahash(gray)

    def crop_face(self, image_bgr: np.ndarray, face: Face | None = None, size: int = 200) -> np.ndarray | None:
        face = face or self.best(image_bgr)
        if face is None:
            return None
        crop = self._crop_square(image_bgr, face, margin=0.25)
        if crop.size == 0:
            return None
        return cv2.resize(crop, (size, size), interpolation=cv2.INTER_AREA)
