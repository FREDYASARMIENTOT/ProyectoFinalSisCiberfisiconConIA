"""Fuente de frames con prioridad USB y fallback Wi-Fi (SDD-WEB-01, F1-01).

Regla de seleccion (RF-W08 / RF-W09 / RF-W10):
    1. Si el puerto USB (COM11) esta disponible  -> USB   (prioridad)
    2. Si no, y hay una URL Wi-Fi configurada     -> Wi-Fi
    3. Si no hay nada                             -> error explicito

La fuente Wi-Fi NO esta implementada contra la ESP32 actual: el firmware cargado
es de captura por serie y no expone /mjpeg (restriccion R2 del SDD). Se deja
preparada y marcada como no disponible para no fingir capacidad inexistente.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum

import cv2
import numpy as np
from serial.tools import list_ports

from src.captura_facial import CameraError, CaptureInstance, FrameCorrupt, SerialCamera

USB_PORT_DEFAULT = "COM11"


class SourceKind(str, Enum):
    USB = "usb"
    WIFI = "wifi"
    NONE = "none"


@dataclass
class SourceInfo:
    """Estado observable de la fuente, expuesto en /api/status (NFR-W04)."""

    kind: SourceKind = SourceKind.NONE
    detail: str = ""
    usb_available: bool = False
    wifi_configured: bool = False
    boot_attempts: int = 0
    started: str = ""
    last_error: str = ""
    frames: int = 0
    frames_corrupt: int = 0

    def as_dict(self) -> dict:
        return {
            "kind": self.kind.value,
            "detail": self.detail,
            "usb_available": self.usb_available,
            "wifi_configured": self.wifi_configured,
            "boot_attempts": self.boot_attempts,
            "started": self.started,
            "last_error": self.last_error,
            "frames": self.frames,
            "frames_corrupt": self.frames_corrupt,
        }


def usb_port_available(port: str = USB_PORT_DEFAULT) -> bool:
    """Comprueba que el adaptador USB aparece enumerado (no que abra)."""
    try:
        return port in {p.device for p in list_ports.comports()}
    except Exception:
        return False


class UsbFrameSource:
    """Fuente USB (COM11) sobre el firmware de captura por comandos P/C."""

    def __init__(self, port: str = USB_PORT_DEFAULT, timeout: float = 20.0,
                 boot_retries: int = 6, info: SourceInfo | None = None):
        self.port = port
        self.timeout = timeout
        self.boot_retries = boot_retries
        self.info = info or SourceInfo()
        self.instance: CaptureInstance | None = None
        self.cam: SerialCamera | None = None

    def open(self) -> None:
        if not usb_port_available(self.port):
            raise CameraError(f"{self.port} no esta enumerado.")
        self.instance = CaptureInstance(self.port)
        self.instance.acquire()
        self.cam = SerialCamera(self.port, timeout=self.timeout, verbose=False)
        self.cam.open()
        # El arranque de camara es intermitente (~10-25 %): reintentar.
        last: Exception | None = None
        for attempt in range(1, self.boot_retries + 1):
            self.info.boot_attempts = attempt
            try:
                self.cam.reset()
                self.cam.wait_ready(timeout=10.0)
                self.info.kind = SourceKind.USB
                self.info.detail = f"{self.port} (USB serie, firmware P/C)"
                self.info.usb_available = True
                self.info.started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
                return
            except CameraError as exc:
                last = exc
                time.sleep(1.0)
        self.close()
        raise CameraError(
            f"La camara no inicializo en {self.boot_retries} intentos "
            f"(fallo intermitente conocido). Ultimo error: {last}"
        )

    def read(self) -> np.ndarray | None:
        """Devuelve un frame BGR, o None si el frame vino corrupto."""
        assert self.cam is not None
        try:
            raw = self.cam.frame("P")
        except FrameCorrupt:
            self.info.frames_corrupt += 1
            return None
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            self.info.frames_corrupt += 1
            return None
        self.info.frames += 1
        return img

    def close(self) -> None:
        try:
            if self.cam:
                self.cam.close()
        except Exception:
            pass
        try:
            if self.instance:
                self.instance.release()
        except Exception:
            pass
        self.cam = None
        self.instance = None


class WifiFrameSource:
    """Fuente Wi-Fi: MJPEG por HTTP desde la ESP32-CAM (firmware esp32cam_wifi).

    Requiere que la placa este flasheada con `firmware/esp32cam_wifi`, que expone
    `/mjpeg`. Si no lo esta, `open()` falla con un mensaje claro.
    """

    def __init__(self, url: str = "", info: SourceInfo | None = None,
                 timeout: float = 10.0):
        self.url = url
        self.timeout = timeout
        self.info = info or SourceInfo()
        self._stream = None
        self._buffer = b""

    def open(self) -> None:
        import urllib.request

        if not self.url:
            raise CameraError(
                "Fuente Wi-Fi sin URL. Indica --wifi-url http://<ip-esp32>/mjpeg. "
                "La placa debe tener cargado firmware/esp32cam_wifi."
            )
        self.info.kind = SourceKind.WIFI
        try:
            self._stream = urllib.request.urlopen(self.url, timeout=self.timeout)
        except Exception as exc:
            raise CameraError(
                f"No se pudo abrir el stream Wi-Fi {self.url}: {type(exc).__name__}: {exc}. "
                "Verifica que la ESP32 tenga firmware/esp32cam_wifi y este en la misma red."
            ) from exc
        ctype = self._stream.headers.get("Content-Type", "")
        if "multipart" not in ctype:
            self.close()
            raise CameraError(f"{self.url} no devolvio MJPEG (Content-Type: {ctype})")
        self.info.detail = f"{self.url} (Wi-Fi MJPEG)"
        self.info.started = time.strftime("%Y-%m-%dT%H:%M:%S%z")

    def read(self) -> np.ndarray | None:
        """Lee el siguiente JPEG del stream multipart."""
        if self._stream is None:
            return None
        try:
            while True:
                chunk = self._stream.read(8192)
                if not chunk:
                    raise CameraError("Stream Wi-Fi cerrado por el dispositivo")
                self._buffer += chunk
                start = self._buffer.find(b"\xff\xd8")
                if start < 0:
                    # Evitar crecimiento sin limite si llegan datos basura.
                    if len(self._buffer) > 4_000_000:
                        self._buffer = b""
                    continue
                end = self._buffer.find(b"\xff\xd9", start + 2)
                if end < 0:
                    continue
                jpg = self._buffer[start:end + 2]
                self._buffer = self._buffer[end + 2:]
                img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                if img is None:
                    self.info.frames_corrupt += 1
                    continue
                self.info.frames += 1
                return img
        except CameraError:
            raise
        except Exception as exc:
            raise CameraError(f"Lectura Wi-Fi fallida: {type(exc).__name__}: {exc}") from exc

    def close(self) -> None:
        try:
            if self._stream:
                self._stream.close()
        except Exception:
            pass
        self._stream = None
        self._buffer = b""


@dataclass
class FrameSourceSelection:
    source: object
    info: SourceInfo
    notes: list[str] = field(default_factory=list)


def wifi_reachable(url: str, timeout: float = 3.0) -> bool:
    """Comprueba si el endpoint Wi-Fi responde MJPEG (sonda ligera)."""
    if not url:
        return False
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            ctype = r.headers.get("Content-Type", "")
            return "multipart" in ctype
    except Exception:
        return False


def select_source(preferred: str = "auto", usb_port: str = USB_PORT_DEFAULT,
                  wifi_url: str = "") -> FrameSourceSelection:
    """Selecciona la fuente segun RF-W08/RF-W09 y deja traza de la decision.

    Regla acordada (2026-11-11): si estan ambos disponibles, se usa el CABLE.
    """
    info = SourceInfo()
    notes: list[str] = []
    info.usb_available = usb_port_available(usb_port)
    info.wifi_configured = bool(wifi_url)

    notes.append(f"USB {usb_port}: {'enumerado' if info.usb_available else 'ausente'}")

    if preferred == "wifi":
        notes.append("Forzado Wi-Fi por peticion explicita.")
        return FrameSourceSelection(WifiFrameSource(wifi_url, info), info, notes)

    if preferred == "usb" or info.usb_available:
        if info.usb_available:
            notes.append("USB disponible -> se usa USB (prioridad sobre Wi-Fi, RF-W08).")
            return FrameSourceSelection(UsbFrameSource(usb_port, info=info), info, notes)
        notes.append("USB forzado pero ausente.")
        if info.wifi_configured:
            notes.append("Fallback a Wi-Fi (RF-W09).")
            return FrameSourceSelection(WifiFrameSource(wifi_url, info), info, notes)

    if info.wifi_configured:
        if wifi_reachable(wifi_url):
            notes.append("USB ausente; Wi-Fi responde MJPEG -> se usa Wi-Fi (RF-W09).")
            return FrameSourceSelection(WifiFrameSource(wifi_url, info), info, notes)
        notes.append("Wi-Fi configurado pero no responde MJPEG; se intentara igualmente.")
        return FrameSourceSelection(WifiFrameSource(wifi_url, info), info, notes)

    info.kind = SourceKind.NONE
    info.detail = "sin fuente disponible"
    raise CameraError(
        "Sin fuente: ni USB enumerado ni Wi-Fi configurado. " + " | ".join(notes)
    )