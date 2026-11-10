#!/usr/bin/env python3
"""Captura facial guiada desde la ESP32-CAM (Fase 2).

Protocolo del firmware de captura por comando:
    Host -> ESP32:  P\n  (preview)  o  C\n (captura)
    ESP32 -> Host:  JPEG_BEGIN <bytes>\n + <bytes> + \nJPEG_END\n

También admite el firmware one-shot actual con --legacy-reset: reinicia la
placa y lee el único frame que envía al arrancar.

No entrena LBPH. No envía imágenes a Internet.
"""

from __future__ import annotations

import argparse
import atexit
import csv
import ctypes
import json
import os
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import serial
from serial.tools import list_ports

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    from detector_rostros import DEFAULT_MODEL, FaceDetector, QualityResult
except ImportError:  # ejecución como módulo: python -m src.captura_facial
    from src.detector_rostros import DEFAULT_MODEL, FaceDetector, QualityResult

BEGIN_RE = re.compile(rb"JPEG_BEGIN\s+(\d+)")
MAX_JPEG = 2 * 1024 * 1024

# Los frames anómalos observados pesan ~2x la mediana de la sesión.
SIZE_ANOMALY_RATIO = 1.8
SIZE_WINDOW = 12


def is_size_anomaly(size: int, recent: list[int], ratio: float = SIZE_ANOMALY_RATIO) -> bool:
    """Detecta frames con longitud muy por encima de lo normal en la sesión."""
    if len(recent) < 5:
        return False
    ordered = sorted(recent)
    median = ordered[len(ordered) // 2]
    return size > median * ratio
METADATA_FIELDS = [
    "image_id",
    "filename",
    "person_id",
    "person_name",
    "session_id",
    "pose_code",
    "pose_description",
    "pose_angle",
    "expression",
    "lighting",
    "capture_timestamp",
    "image_width",
    "image_height",
    "face_detected",
    "face_quality",
    "accepted",
    "rejection_reason",
    "quality_details",
    "landmarks_visible",
]

POSES = [
    {"code": "F01", "description": "Rostro frontal, mirada a cámara", "expression": "neutral", "lighting": "normal",
     "instruction": "Mira de frente a la cámara, cabeza recta."},
    {"code": "F02", "description": "Giro de cabeza 15° a la izquierda", "expression": "neutral", "lighting": "normal",
     "instruction": "Gira la cabeza 15° hacia TU izquierda."},
    {"code": "F03", "description": "Giro de cabeza 15° a la derecha", "expression": "neutral", "lighting": "normal",
     "instruction": "Gira la cabeza 15° hacia TU derecha."},
    {"code": "F04", "description": "Giro de cabeza 30° a la izquierda", "expression": "neutral", "lighting": "normal",
     "instruction": "Gira la cabeza 30° hacia TU izquierda."},
    {"code": "F05", "description": "Giro de cabeza 30° a la derecha", "expression": "neutral", "lighting": "normal",
     "instruction": "Gira la cabeza 30° hacia TU derecha."},
    {"code": "F06", "description": "Giro de cabeza 45° a la izquierda", "expression": "neutral", "lighting": "normal",
     "instruction": "Gira la cabeza 45° hacia TU izquierda, sin forzar."},
    {"code": "F07", "description": "Giro de cabeza 45° a la derecha", "expression": "neutral", "lighting": "normal",
     "instruction": "Gira la cabeza 45° hacia TU derecha, sin forzar."},
    {"code": "F08", "description": "Rostro mirando ligeramente hacia arriba", "expression": "neutral", "lighting": "normal",
     "instruction": "Mira ligeramente hacia arriba, sin mover los hombros."},
    {"code": "F09", "description": "Rostro mirando ligeramente hacia abajo", "expression": "neutral", "lighting": "normal",
     "instruction": "Mira ligeramente hacia abajo, sin mover los hombros."},
    {"code": "F10", "description": "Rostro frontal con sonrisa natural", "expression": "sonriente", "lighting": "normal",
     "angle": "0", "instruction": "Mira de frente y sonrie de forma natural."},
    {"code": "F11", "description": "Rostro frontal con expresion neutra", "expression": "neutral", "lighting": "normal",
     "angle": "0", "instruction": "Mira de frente, expresion neutra."},
    {"code": "F12", "description": "Rostro frontal con iluminacion lateral", "expression": "neutral", "lighting": "lateral",
     "angle": "0", "instruction": "Mira de frente; enciende una luz lateral suave."},
    {"code": "F13", "description": "Rostro frontal con iluminacion normal", "expression": "neutral", "lighting": "normal",
     "angle": "0", "instruction": "Mira de frente con luz frontal uniforme."},
]
POSE_BY_CODE = {p["code"]: p for p in POSES}
POSE_ANGLE = {
    "F01": "0",
    "F02": "15L",
    "F03": "15R",
    "F04": "30L",
    "F05": "30R",
    "F06": "45L",
    "F07": "45R",
    "F08": "up",
    "F09": "down",
    "F10": "0",
    "F11": "0",
    "F12": "0-lateral",
    "F13": "0",
}


class CameraError(RuntimeError):
    pass


class FrameCorrupt(CameraError):
    pass


@dataclass
class ErrorLog:
    """Encapsula fallos de frame sin abortar la sesión completa."""

    path: Path
    max_consecutive: int = 8
    total: int = 0
    consecutive: int = 0
    by_kind: dict = field(default_factory=dict)

    def record(self, kind: str, detail: str, pose_code: str, seq: int) -> int:
        self.total += 1
        self.consecutive += 1
        self.by_kind[kind] = self.by_kind.get(kind, 0) + 1
        row = {
            "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
            "pose_code": pose_code,
            "seq": seq,
            "kind": kind,
            "consecutive": self.consecutive,
            "detail": detail,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return self.consecutive

    def ok(self) -> None:
        self.consecutive = 0

    def summary(self) -> dict:
        return {"total": self.total, "by_kind": dict(self.by_kind)}


class CaptureInstance:
    """Mutex nombrado de Windows: una sola captura puede usar COM11."""

    ERROR_ALREADY_EXISTS = 183

    def __init__(self, port: str):
        self.port = port
        self.name = f"Local\\SisCiberfisicoCaptura_{port}"
        self.handle = None
        self.released = False
        self.log_path = Path("logs") / "capture_instance.json"
        self.started = datetime.now().astimezone().isoformat(timespec="seconds")

    def acquire(self) -> None:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        handle = kernel32.CreateMutexW(None, False, self.name)
        last_error = kernel32.GetLastError()
        if not handle:
            raise CameraError("No se pudo crear el mutex de instancia única.")
        if last_error == self.ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            raise CameraError(f"{self.port} ya está siendo utilizado por otra instancia de captura.")
        self.handle = handle
        self._write_state("starting")
        atexit.register(self.release)

    def set_state(self, state: str) -> None:
        if not self.released:
            self._write_state(state)

    def _write_state(self, state: str) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "pid": os.getpid(),
            "started": self.started,
            "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
            "port": self.port,
            "state": state,
            "mutex": self.name,
        }
        self.log_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def release(self) -> None:
        if self.released:
            return
        self.released = True
        try:
            self._write_state("closed")
        finally:
            if self.handle:
                ctypes.windll.kernel32.CloseHandle(self.handle)
                self.handle = None


class SerialCamera:
    def __init__(self, port: str, baud: int = 115200, timeout: float = 20.0, verbose: bool = False):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.verbose = verbose
        self.ser: serial.Serial | None = None
        self.read_count = 0
        self.last_frame_meta: dict | None = None
        self.last_status_lines: list[str] = []

    def open(self) -> None:
        available = [p.device for p in list_ports.comports()]
        if self.port not in available:
            raise CameraError(f"{self.port} no está disponible. Puertos: {available or 'ninguno'}")
        self.ser = serial.Serial(self.port, self.baud, timeout=1.0, write_timeout=5.0)
        time.sleep(0.2)
        self.ser.reset_input_buffer()

    def close(self) -> None:
        if self.ser and self.ser.is_open:
            self.ser.close()

    def reset(self) -> None:
        if not self.ser:
            raise CameraError("Puerto no abierto")
        self.ser.dtr = False
        self.ser.rts = True
        time.sleep(0.15)
        self.ser.rts = False
        time.sleep(0.05)

    def _send(self, command: str) -> None:
        if not self.ser:
            raise CameraError("Puerto no abierto")
        self.ser.write(command.encode("ascii") + b"\n")
        self.ser.flush()

    def _read_exact(self, size: int) -> bytes:
        assert self.ser is not None
        buf = bytearray()
        deadline = time.time() + self.timeout
        while len(buf) < size:
            if time.time() > deadline:
                raise CameraError(f"Timeout leyendo JPEG: {len(buf)}/{size} bytes")
            chunk = self.ser.read(size - len(buf))
            self.read_count += 1
            if chunk:
                buf.extend(chunk)
        return bytes(buf)

    def _consume_tail(self, timeout: float = 1.0) -> None:
        """Consume el JPEG_END posterior sin tocar los bytes del frame."""
        assert self.ser is not None
        deadline = time.time() + timeout
        while time.time() < deadline:
            line = self.ser.readline()
            if not line:
                continue
            if b"JPEG_END" in line:
                return

    def read_frame(self) -> bytes:
        assert self.ser is not None
        self.last_status_lines = []
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            line = self.ser.readline()
            self.read_count += 1
            if not line:
                continue
            if b"FRAME " in line or b"JPEG_BEGIN" in line or b"JPEG_END" in line:
                if len(self.last_status_lines) < 20:
                    self.last_status_lines.append(line.decode("utf-8", "replace").strip())
            if self.verbose:
                text = line.decode("utf-8", "replace").strip()
                if text and len(text) < 200 and "\ufffd" not in text and all(
                    ch in "\t\r\n" or 32 <= ord(ch) < 127 for ch in text
                ):
                    print(f"[ESP32] {text}")
            m = BEGIN_RE.search(line)
            if m:
                size = int(m.group(1))
                if size <= 0 or size > MAX_JPEG:
                    raise CameraError(f"Tamaño JPEG inválido: {size}")
                data = self._read_exact(size)
                self.last_frame_meta = {
                    "declared": size,
                    "received": len(data),
                    "soi": data[:2].hex(),
                    "eoi": data[-2:].hex(),
                    "jpeg_ok": data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"),
                }
                if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
                    # Vaciar el resto del frame para no desincronizar el próximo P.
                    self._consume_tail(0.5)
                    raise FrameCorrupt(
                        f"Frame JPEG inválido: {len(data)}/{size} bytes, "
                        f"SOI={data[:2].hex()} EOI={data[-2:].hex()}"
                    )
                self._consume_tail(0.5)
                return data
            if b"CAMARA NO INICIALIZADA" in line:
                raise CameraError("La ESP32 no pudo inicializar la cámara")
        raise CameraError("Timeout esperando JPEG_BEGIN")

    def frame(self, command: str = "P", legacy_reset: bool = False) -> bytes:
        self.read_count = 0
        self.last_frame_meta = None
        self.last_status_lines = []
        attempts = 1 if legacy_reset else 3
        last: FrameCorrupt | None = None
        for attempt in range(attempts):
            if legacy_reset:
                self.reset()
            else:
                self._send(command)
            try:
                return self.read_frame()
            except FrameCorrupt as exc:
                last = exc
                if self.verbose:
                    print(f"[WARN] frame corrupto ({attempt + 1}/{attempts}): {exc}")
                if self.ser is not None:
                    self.ser.reset_input_buffer()
                if attempt + 1 < attempts:
                    time.sleep(0.05)
        assert last is not None
        raise last

    def wait_ready(self, timeout: float = 10.0) -> None:
        """Espera READY tras un reset; falla claro si la cámara no inicializa."""
        assert self.ser is not None
        deadline = time.time() + timeout
        while time.time() < deadline:
            line = self.ser.readline()
            if not line:
                continue
            text = line.decode("utf-8", "replace").strip()
            if self.verbose and text:
                print(f"[ESP32] {text}")
            if "READY" in text:
                return
            if "CAMARA NO INICIALIZADA" in text:
                raise CameraError(
                    "La ESP32 no pudo inicializar la cámara. Revisa alimentación/cable; "
                    "si persiste, desconecta y reconecta el USB (sin tocar la cinta)."
                )
        raise CameraError("Timeout esperando READY de la ESP32")


@dataclass
class Captured:
    row: dict
    image_bgr: np.ndarray
    quality: QualityResult


class CaptureSession:
    def __init__(self, args: argparse.Namespace, detector: FaceDetector):
        self.args = args
        self.detector = detector
        self.root = Path(args.output_root)
        self.person_dir = self.root / args.person_name
        self.originals = self.person_dir / "originales"
        self.rejected = self.person_dir / "rechazadas"
        self.faces = self.person_dir / "rostro_detectado"
        self.metadata = self.person_dir / "metadata.csv"
        self.session_dir = self.root / "capturas_sesion"
        for d in (self.originals, self.rejected, self.faces, self.session_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_csv = self.session_dir / f"sesion_{self.session_id}.csv"
        self.errors = self.session_dir / f"errores_{self.session_id}.jsonl"
        self.recent_sizes: list[int] = []
        self.rows: list[dict] = []
        self.saved_paths: list[Path] = []
        self.recent_hashes: list[int] = []
        self._seq = 0
        self._ensure_metadata()
        self._load_existing_ids()

    def _load_existing_ids(self) -> None:
        if not self.metadata.exists():
            return
        with self.metadata.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                image_id = (row.get("image_id") or "").strip()
                if image_id.startswith("F2-"):
                    try:
                        self._seq = max(self._seq, int(image_id.split("-", 1)[1]))
                    except ValueError:
                        pass

    def _ensure_metadata(self) -> None:
        if not self.metadata.exists() or self.metadata.stat().st_size == 0:
            with self.metadata.open("w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=METADATA_FIELDS).writeheader()
            return
        with self.metadata.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            old_fields = reader.fieldnames or []
            rows = list(reader)
        if old_fields == METADATA_FIELDS:
            return
        # Migración local: agrega columnas nuevas sin perder filas.
        tmp = self.metadata.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=METADATA_FIELDS)
            w.writeheader()
            for row in rows:
                w.writerow({k: row.get(k, "") for k in METADATA_FIELDS})
        tmp.replace(self.metadata)

    def _next_image_id(self) -> str:
        self._seq += 1
        return f"F2-{self._seq:04d}"

    def _unique_path(self, directory: Path, pose_code: str, seq: int) -> Path:
        base = directory / f"F2_{self.session_id}_{pose_code}_{seq:02d}.jpg"
        if not base.exists():
            return base
        for i in range(2, 1000):
            p = directory / f"F2_{self.session_id}_{pose_code}_{seq:02d}_{i}.jpg"
            if not p.exists():
                return p
        raise CameraError("No se pudo generar un nombre único")

    def _append_row(self, row: dict) -> None:
        with self.metadata.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=METADATA_FIELDS).writerow(row)
        with self.session_csv.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=METADATA_FIELDS)
            if f.tell() == 0:
                w.writeheader()
            w.writerow(row)
        self.rows.append(row)

    def save(self, frame_bytes: bytes, image_bgr: np.ndarray, pose: dict, seq: int) -> Captured:
        anomaly = is_size_anomaly(len(frame_bytes), self.recent_sizes)
        quality = self.detector.evaluate(
            image_bgr,
            min_face_width=self.args.min_face_width,
            min_brightness=self.args.min_brightness,
            max_brightness=self.args.max_brightness,
            min_sharpness=self.args.min_sharpness,
            duplicate_distance=self.args.duplicate_distance,
            recent_hashes=tuple(self.recent_hashes),
        )
        if anomaly and quality.accepted:
            quality = replace(
                quality,
                accepted=False,
                rejection_reason="tamano_anomalo",
                reasons=list(quality.reasons) + [
                    f"tamano={len(frame_bytes)}B sobre la mediana de la sesion"
                ],
            )
        self.recent_sizes.append(len(frame_bytes))
        if len(self.recent_sizes) > SIZE_WINDOW:
            self.recent_sizes.pop(0)
        target_dir = self.originals if quality.accepted else self.rejected
        path = self._unique_path(target_dir, pose["code"], seq)
        path.write_bytes(frame_bytes)
        self.saved_paths.append(path)
        if quality.face_detected:
            crop = self.detector.crop_face(image_bgr, size=200)
            if crop is not None:
                cv2.imwrite(str(self.faces / f"{path.stem}_face.jpg"), crop)
            self.recent_hashes.append(self.detector.average_hash(image_bgr))

        h, w = image_bgr.shape[:2]
        row = {
            "image_id": self._next_image_id(),
            "filename": f"{target_dir.name}/{path.name}",
            "person_id": str(self.args.person_id),
            "person_name": self.args.person_name,
            "session_id": self.session_id,
            "pose_code": pose["code"],
            "pose_description": pose["description"],
            "pose_angle": POSE_ANGLE.get(pose["code"], ""),
            "expression": pose["expression"],
            "lighting": pose["lighting"],
            "capture_timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
            "image_width": str(w),
            "image_height": str(h),
            "face_detected": str(quality.face_detected).lower(),
            "face_quality": f"{quality.face_quality:.1f}",
            "accepted": str(quality.accepted).lower(),
            "rejection_reason": quality.rejection_reason,
            "quality_details": json.dumps(quality.as_dict(), ensure_ascii=False),
            "landmarks_visible": str(quality.landmarks_visible).lower(),
        }
        self._append_row(row)
        return Captured(row=row, image_bgr=image_bgr, quality=quality)


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


QUALITY_MESSAGES = {
    "sin_rostro": "No se detecta rostro: centrate frente a la camara",
    "rostro_pequeno": "Acercate un poco",
    "muy_oscuro": "Hay poca iluminacion",
    "muy_claro": "La imagen esta sobreexpuesta",
    "borroso": "La imagen esta desenfocada; sosten la cabeza quieta",
    "fuera_de_encuadre": "Centra el rostro",
    "ojos_boca_no_visibles": "No se ven bien ojos, nariz y boca",
    "duplicado": "Imagen casi identica; mueve un poco la cabeza",
}


def quality_message(quality: QualityResult) -> str:
    if not quality.face_detected:
        return QUALITY_MESSAGES["sin_rostro"]
    if quality.accepted:
        return "Posicion correcta: puedes capturar"
    messages = [QUALITY_MESSAGES.get(r, r) for r in quality.reasons]
    return " | ".join(messages[:2]) if messages else "Ajusta la pose"


def draw_overlay(
    frame: np.ndarray,
    pose: dict,
    quality: QualityResult,
    accepted_count: int,
    target: int,
    phase: str = "CAPTURA",
    hint: str = "Pulsa C para capturar",
) -> np.ndarray:
    out = frame.copy()
    band = out.copy()
    cv2.rectangle(band, (0, 0), (out.shape[1], 176), (0, 0, 0), -1)
    cv2.addWeighted(band, 0.60, out, 0.40, 0, out)
    if quality.face_detected and quality.box:
        b = quality.box
        color = (0, 200, 0) if quality.accepted else (0, 140, 255)
        cv2.rectangle(out, (b["x"], b["y"]), (b["x"] + b["w"], b["y"] + b["h"]), color, 2)
    lines = [
        f"{pose['code']} | {pose['description']}",
        f"{phase}: {hint}",
        pose["instruction"],
        f"Aceptadas {accepted_count}/{target}",
    ]
    if quality.face_detected:
        lines.append(
            f"Calidad {quality.face_quality:.0f}/100 | brillo {quality.brightness:.0f} | nitidez {quality.sharpness:.0f}"
        )
        lines.append(quality_message(quality))
    else:
        lines.append(quality_message(quality))
    y = 22
    for i, text in enumerate(lines):
        text = _ascii(text)
        cv2.putText(out, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.46 if i < 2 else 0.40,
                    (0, 0, 0), 2, cv2.LINE_AA)
        cv2.putText(out, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.46 if i < 2 else 0.40,
                    (255, 255, 255), 1, cv2.LINE_AA)
        y += 24
    return out


# --- Botones con ratón (la ventana de OpenCV pierde el foco del teclado) ---

BUTTON_H = 40
BUTTON_GAP = 8
BUTTON_ROWS = (484, 532)
CANVAS_H = 586
BUTTON_FONT = 0.42


def _button_width(label: str) -> int:
    """Ancho real del texto con la fuente usada, más margen."""
    (tw, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, BUTTON_FONT, 1)
    return tw + 20


@dataclass
class UiButton:
    key: str
    label: str
    x: int
    y: int
    w: int
    h: int

    def hit(self, px: int, py: int) -> bool:
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h


def build_buttons(phase: str, width: int = 640) -> list[UiButton]:
    """Botones según la fase, repartidos en filas si no caben."""
    if phase == "PREPARACION":
        specs = [("start", "EMPEZAR POSE"), ("skip", "SALTAR"), ("finish", "FINALIZAR"), ("quit", "SALIR")]
    elif phase == "COMPLETADA":
        specs = [("next", "SIGUIENTE POSE"), ("repeat", "REPETIR POSE"), ("review", "REVISAR"), ("quit", "SALIR")]
    else:
        specs = [("capture", "CAPTURAR"), ("next", "SIGUIENTE POSE"), ("repeat", "REPETIR"),
                 ("review", "REVISAR"), ("finish", "FINALIZAR"), ("quit", "SALIR")]
    buttons: list[UiButton] = []
    row = 0
    x = 8
    for key, label in specs:
        w = _button_width(label)
        if x + w > width - 8 and x > 8:
            row += 1
            x = 8
        y = BUTTON_ROWS[min(row, len(BUTTON_ROWS) - 1)]
        buttons.append(UiButton(key, label, x, y, w, BUTTON_H))
        x += w + BUTTON_GAP
    return buttons


def draw_buttons(frame: np.ndarray, buttons: list[UiButton], hover: str | None = None) -> np.ndarray:
    out = frame
    for b in buttons:
        base = (70, 130, 60) if b.key in ("capture", "start", "next") else (95, 95, 95)
        if b.key in ("quit", "finish"):
            base = (60, 60, 170)
        color = tuple(min(255, int(c * 1.35)) for c in base) if hover == b.key else base
        cv2.rectangle(out, (b.x, b.y), (b.x + b.w, b.y + b.h), color, -1)
        cv2.rectangle(out, (b.x, b.y), (b.x + b.w, b.y + b.h), (255, 255, 255), 1)
        size = cv2.getTextSize(b.label, cv2.FONT_HERSHEY_SIMPLEX, BUTTON_FONT, 1)[0]
        tx = b.x + max(4, (b.w - size[0]) // 2)
        ty = b.y + (b.h + size[1]) // 2
        cv2.putText(out, b.label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, BUTTON_FONT, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(out, b.label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, BUTTON_FONT, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def show_frame(window: str, view: np.ndarray, buttons: list[UiButton], state: dict, delay: int = 30) -> int:
    """Muestra el frame con botones y devuelve la acción: tecla ASCII o clave de botón."""
    draw_buttons(view, buttons, state.get("hover"))
    cv2.imshow(window, view)
    return cv2.waitKey(delay) & 0xFF


def focus_window(title: str) -> None:
    """Trae la ventana de OpenCV al frente (evita que pierda foco y teclas)."""
    try:
        hwnd = ctypes.windll.user32.FindWindowW(None, title)
        if hwnd:
            ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def install_mouse(window: str, buttons_ref: dict, state: dict) -> None:
    """Registra el clic de ratón sobre los botones."""

    def on_mouse(event, x, y, flags, param):
        buttons = buttons_ref.get("list", [])
        state["hover"] = None
        for b in buttons:
            if b.hit(x, y):
                state["hover"] = b.key
                break
        if event == cv2.EVENT_LBUTTONDOWN:
            for b in buttons:
                if b.hit(x, y):
                    state["click"] = b.key
                    print(f"[UI] clic en {b.label}")
                    break

    cv2.setMouseCallback(window, on_mouse)


def review_images(paths: list[Path], window: str = "Revision Fase 2 (n/b=q)") -> None:
    """Revisión rápida: avanza sola cada 2 s y también acepta teclas/clic.

    No bloquea: si el teclado no llega (ventana sin foco), cierra igual.
    """
    if not paths:
        print("No hay imagenes para revisar.")
        return
    idx = 0
    deadline = time.time() + 2.0 * len(paths) + 5
    while time.time() < deadline:
        path = paths[idx]
        img = cv2.imread(str(path))
        if img is None:
            print(f"No se pudo leer {path}")
            break
        view = cv2.resize(img, (640, 480), interpolation=cv2.INTER_AREA)
        label = f"{idx + 1}/{len(paths)}  {path.name}"[:60]
        cv2.putText(view, _ascii(label), (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(view, _ascii(label), (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(view, "Avance automatico; cualquier tecla o clic para cerrar", (8, 460),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
        canvas = cv2.copyMakeBorder(view, 0, CANVAS_H - 480, 0, 0, cv2.BORDER_CONSTANT, value=(25, 25, 25))
        cv2.imshow(window, canvas)
        key = cv2.waitKey(1500) & 0xFF
        if key != 255:
            break
        idx += 1
        if idx >= len(paths):
            break
    try:
        cv2.destroyWindow(window)
    except cv2.error:
        pass


def parse_poses(value: str | None) -> list[dict]:
    if not value:
        return POSES
    codes = [c.strip().upper() for c in value.split(",") if c.strip()]
    unknown = [c for c in codes if c not in POSE_BY_CODE]
    if unknown:
        raise SystemExit(f"Poses desconocidas: {unknown}. Usa --list-poses.")
    return [POSE_BY_CODE[c] for c in codes]


def run_session(args: argparse.Namespace) -> int:
    poses = parse_poses(args.poses)
    instance = CaptureInstance(args.port)
    instance.acquire()
    detector = FaceDetector(args.model)
    cam = SerialCamera(args.port, args.baud, args.timeout, args.verbose)
    session = CaptureSession(args, detector)

    print(f"Sesión: {session.session_id}")
    print(f"Persona: {args.person_name} (id={args.person_id})")
    print(f"Originales: {session.originals}")
    print(f"Metadatos: {session.metadata}")
    if args.legacy_reset:
        print("Modo legacy: reinicio por captura (firmware one-shot actual).")

    if not args.capture_now and args.no_window:
        raise SystemExit("--no-window requiere --capture-now (no hay ventana para pulsar c).")

    cam.open()
    instance.set_state("serial-open")
    if not args.legacy_reset:
        cam.reset()
        cam.wait_ready()
        instance.set_state("ready")
    window_name = "Fase 2 - Captura facial (ESP32-CAM)"
    buttons_ref: dict = {"list": []}
    ui_state: dict = {"hover": None, "click": None, "last_focus": 0.0, "refocus": not args.no_refocus}
    canvas_h = CANVAS_H
    try:
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 640, CANVAS_H)
        cv2.moveWindow(window_name, 80, 40)
        install_mouse(window_name, buttons_ref, ui_state)
    except cv2.error:
        pass

    def present(view: np.ndarray, phase: str) -> tuple[int, bool]:
        """Muestra el frame con botones; devuelve (tecla, hubo_clic_en_botones)."""
        buttons = build_buttons(phase)
        buttons_ref["list"] = buttons
        canvas = cv2.copyMakeBorder(
            view, 0, max(0, canvas_h - view.shape[0]), 0, 0, cv2.BORDER_CONSTANT, value=(25, 25, 25)
        )
        draw_buttons(canvas, buttons, ui_state.get("hover"))
        cv2.imshow(window_name, canvas)
        now = time.time()
        if ui_state.get("refocus", True) and now - ui_state.get("last_focus", 0) > 2.0:
            ui_state["last_focus"] = now
            focus_window(window_name)
        key = cv2.waitKey(30) & 0xFF
        clicked = ui_state.get("click")
        ui_state["click"] = None
        return (key, clicked)

    accepted_total = 0
    rejected_total = 0
    finish_requested = False
    per_pose: dict[str, dict[str, int]] = {}
    error_log = ErrorLog(path=session.errors, max_consecutive=args.max_consecutive_errors)
    try:
        for pose in poses:
            target = args.shots
            accepted = 0
            seq = 0
            print("\n" + "=" * 72)
            print(f"{pose['code']} — {pose['description']}")
            print(pose["instruction"])
            per_pose[pose["code"]] = {"accepted": 0, "rejected": 0}

            if args.capture_now:
                for _ in range(target):
                    seq += 1
                    try:
                        frame_bytes = cam.frame("C", legacy_reset=args.legacy_reset)
                        image = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
                        if image is None:
                            raise FrameCorrupt("JPEG no decodificable")
                    except CameraError as exc:
                        kind = "frame_corrupto" if isinstance(exc, FrameCorrupt) else "camara"
                        n = error_log.record(kind, str(exc), pose["code"], seq)
                        seq -= 1
                        print(f"  [ERROR {n}/{error_log.max_consecutive}] {kind}: {exc}")
                        if n >= error_log.max_consecutive:
                            raise CameraError(
                                f"{n} fallos consecutivos de frame; sesión detenida. "
                                f"Registro: {error_log.path}"
                            ) from exc
                        time.sleep(args.interval)
                        continue
                    error_log.ok()
                    cap = session.save(frame_bytes, image, pose, seq)
                    if cap.quality.accepted:
                        accepted += 1
                        accepted_total += 1
                        per_pose[pose["code"]]["accepted"] += 1
                        print(f"  [{seq}] ACEPTADA calidad={cap.quality.face_quality:.0f} {cap.row['filename']}")
                    else:
                        rejected_total += 1
                        per_pose[pose["code"]]["rejected"] += 1
                        print(f"  [{seq}] RECHAZADA: {cap.quality.rejection_reason} {cap.row['filename']}")
                    time.sleep(args.interval)
                continue

            quit_requested = False
            skip_pose = False
            repeat_pose = False
            print("\n  PREPARACION: acomodate y usa el boton EMPEZAR POSE.")
            while not quit_requested:
                try:
                    frame_bytes = cam.frame("P", legacy_reset=args.legacy_reset)
                    image = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
                    if image is None:
                        raise FrameCorrupt("JPEG no decodificable")
                except CameraError as exc:
                    kind = "frame_corrupto" if isinstance(exc, FrameCorrupt) else "camara"
                    n = error_log.record(kind, str(exc), pose["code"], 0)
                    print(f"  [ERROR {n}/{error_log.max_consecutive}] preview {kind}: {exc}")
                    if n >= error_log.max_consecutive:
                        raise CameraError(
                            f"{n} fallos consecutivos en preview; sesión detenida. "
                            f"Registro: {error_log.path}"
                        ) from exc
                    time.sleep(0.3)
                    continue
                error_log.ok()
                quality = detector.evaluate(
                    image,
                    min_face_width=args.min_face_width,
                    min_brightness=args.min_brightness,
                    max_brightness=args.max_brightness,
                    min_sharpness=args.min_sharpness,
                    duplicate_distance=args.duplicate_distance,
                    recent_hashes=tuple(session.recent_hashes),
                )
                view = draw_overlay(image, pose, quality, accepted, target,
                                    phase="PREPARACION", hint="Clic en EMPEZAR POSE")
                key, clicked = present(view, "PREPARACION")
                if clicked in ("quit",) or key in (ord("q"), ord("f")):
                    quit_requested = True
                    break
                if clicked == "finish":
                    quit_requested = True
                    finish_requested = True
                    break
                if clicked == "skip" or key in (ord("n"), ord("s")):
                    skip_pose = True
                    break
                if clicked == "start" or key in (13, 32):
                    print("  Listo. Captura con el boton CAPTURAR; SIGUIENTE POSE para terminar.")
                    break
                if key == ord("c"):
                    print("  Primero pulsa ENTER para empezar la pose.")
            if quit_requested:
                print("Sesion interrumpida por el usuario.")
                break
            if skip_pose:
                print(f"  {pose['code']} saltada.")
                continue

            paused = False
            while accepted < target and not quit_requested:
                try:
                    frame_bytes = cam.frame("P", legacy_reset=args.legacy_reset)
                    image = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
                    if image is None:
                        raise FrameCorrupt("JPEG no decodificable")
                except CameraError as exc:
                    kind = "frame_corrupto" if isinstance(exc, FrameCorrupt) else "camara"
                    n = error_log.record(kind, str(exc), pose["code"], 0)
                    print(f"  [ERROR {n}/{error_log.max_consecutive}] preview {kind}: {exc}")
                    if n >= error_log.max_consecutive:
                        raise CameraError(
                            f"{n} fallos consecutivos en preview; sesión detenida. "
                            f"Registro: {error_log.path}"
                        ) from exc
                    time.sleep(0.3)
                    continue
                error_log.ok()
                quality = detector.evaluate(
                    image,
                    min_face_width=args.min_face_width,
                    min_brightness=args.min_brightness,
                    max_brightness=args.max_brightness,
                    min_sharpness=args.min_sharpness,
                    duplicate_distance=args.duplicate_distance,
                    recent_hashes=tuple(session.recent_hashes),
                )
                phase = "PAUSA" if paused else "CAPTURA"
                hint = "En pausa" if paused else "Clic en CAPTURAR"
                view = draw_overlay(image, pose, quality, accepted, target, phase=phase, hint=hint)
                key, clicked = present(view, phase)
                if clicked == "quit" or key == ord("q"):
                    quit_requested = True
                    break
                if clicked == "finish" or key == ord("f"):
                    quit_requested = True
                    finish_requested = True
                    print("  Sesion finalizada por el usuario.")
                    break
                if clicked == "review" or key == ord("v"):
                    review_images(session.saved_paths)
                    continue
                if clicked == "next" or key == ord("n"):
                    break
                if key == ord("p"):
                    paused = not paused
                    print("  PAUSA" if paused else "  Reanudado")
                    continue
                if paused:
                    continue
                if key == ord("s"):
                    print(f"  {pose['code']} saltada.")
                    break
                if clicked == "repeat" or key == ord("r"):
                    accepted = 0
                    print("  Repetir pose: contador reiniciado.")
                    continue
                if clicked == "capture" or key == ord("c"):
                    seq += 1
                    try:
                        frame_bytes = cam.frame("C", legacy_reset=args.legacy_reset)
                        image = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
                        if image is None:
                            raise FrameCorrupt("JPEG no decodificable")
                    except CameraError as exc:
                        kind = "frame_corrupto" if isinstance(exc, FrameCorrupt) else "camara"
                        n = error_log.record(kind, str(exc), pose["code"], seq)
                        seq -= 1
                        print(f"  [ERROR {n}/{error_log.max_consecutive}] {kind}: {exc}")
                        if n >= error_log.max_consecutive:
                            raise CameraError(
                                f"{n} fallos consecutivos de frame; sesión detenida. "
                                f"Registro: {error_log.path}"
                            ) from exc
                        continue
                    error_log.ok()
                    cap = session.save(frame_bytes, image, pose, seq)
                    if cap.quality.accepted:
                        accepted += 1
                        accepted_total += 1
                        per_pose[pose["code"]]["accepted"] += 1
                        print(f"  [{seq}] ACEPTADA calidad={cap.quality.face_quality:.0f} {cap.row['filename']}")
                    else:
                        rejected_total += 1
                        per_pose[pose["code"]]["rejected"] += 1
                        print(f"  [{seq}] RECHAZADA: {cap.quality.rejection_reason} {cap.row['filename']}")
            if quit_requested:
                print("Sesion interrumpida por el usuario.")
                break

            # Pausa de fin de pose: no avanza hasta que el usuario lo autorice.
            while not quit_requested:
                view = draw_overlay(image, pose, quality, accepted, target,
                                    phase="POSE COMPLETADA", hint="Elige SIGUIENTE o REPETIR")
                key, clicked = present(view, "COMPLETADA")
                if clicked == "next" or key in (13, 32, ord("n")):
                    break
                if clicked == "repeat":
                    repeat_pose = True
                    break
                if clicked == "review" or key == ord("v"):
                    review_images(session.saved_paths)
                    continue
                if clicked == "quit" or key in (ord("q"), ord("f")):
                    quit_requested = True
                    break
            if repeat_pose and not quit_requested:
                print("  Repetir pose solicitado.")
                continue
            if quit_requested or finish_requested:
                print("Sesion interrumpida por el usuario.")
                break
    finally:
        cam.close()
        cv2.destroyAllWindows()

    print("\n" + "=" * 72)
    print(f"Sesión {session.session_id}: aceptadas={accepted_total}, rechazadas={rejected_total}")
    for code, counts in per_pose.items():
        print(f"  {code}: aceptadas={counts['accepted']}, rechazadas={counts['rejected']}")
    if error_log.total:
        print(f"Errores de frame encapsulados: {error_log.total} {error_log.by_kind}")
        print(f"Registro de errores: {error_log.path}")
    print(f"Metadata: {session.metadata}")
    print(f"CSV de sesión: {session.session_csv}")
    return 0 if accepted_total > 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser(description="Captura facial guiada desde ESP32-CAM")
    ap.add_argument("--port", default="COM11", help="Puerto serie (por defecto COM11)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    ap.add_argument("--output-root", default="Fotografias")
    ap.add_argument("--person-name", default="Fredy")
    ap.add_argument("--person-id", type=int, default=1)
    ap.add_argument("--poses", help="Códigos separados por coma, ej. F01,F02")
    ap.add_argument("--shots", type=int, default=5, help="Capturas aceptadas por pose (5 por defecto)")
    ap.add_argument("--interval", type=float, default=0.8, help="Pausa entre capturas automáticas")
    ap.add_argument("--legacy-reset", action="store_true", help="Firmware one-shot: reset por frame")
    ap.add_argument("--capture-now", action="store_true", help="Captura sin ventana (requiere autorización)")
    ap.add_argument("--no-window", action="store_true", help="Sin ventana; solo con --capture-now")
    ap.add_argument("--no-refocus", action="store_true",
                    help="No traer la ventana al frente (util si usas otra ventana a la vez)")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--list-poses", action="store_true")
    ap.add_argument("--check", action="store_true", help="Verifica puerto y detector, sin capturar")
    ap.add_argument("--max-consecutive-errors", type=int, default=8,
                    help="Fallos de frame consecutivos antes de detener la sesión (por defecto 8)")
    ap.add_argument("--min-face-width", type=int, default=100)
    ap.add_argument("--min-brightness", type=float, default=35.0)
    ap.add_argument("--max-brightness", type=float, default=225.0)
    ap.add_argument("--min-sharpness", type=float, default=20.0)
    ap.add_argument("--duplicate-distance", type=int, default=4)
    args = ap.parse_args()

    if args.list_poses:
        for p in POSES:
            print(f"{p['code']}: {p['description']} | {p['expression']} | {p['lighting']}")
        return 0

    if args.shots < 1:
        raise SystemExit("--shots debe ser >= 1")
    if args.check:
        ports = [p.device for p in list_ports.comports()]
        print(f"Puertos: {ports}")
        print(f"{args.port}: {'presente' if args.port in ports else 'NO presente'}")
        det = FaceDetector(args.model)
        print(f"Detector: {det.model_path}")
        return 0 if args.port in ports else 1

    try:
        return run_session(args)
    except (CameraError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
