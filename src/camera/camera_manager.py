"""Administrador UNICO de camara (SDD-P4.1 Fase 5, leccion L6).

Garantiza que exista un solo propietario de la camara: nadie llama
directamente al dispositivo salvo este modulo.

Estados de la camara (se distinguen con precision, leccion L8):
  INACTIVA     -> no se capturan frames. NO implica que el sensor este
                  electricamente apagado; solo que no se le piden imagenes.
  INICIALIZANDO-> se pidio inicializar el sensor.
  LISTA        -> el sensor entrega frames validos.
  ERROR        -> fallo la inicializacion o la captura.

REGLA: `detener()` deja de capturar y apaga el LED, pero NO afirma haber
cortado la alimentacion del sensor.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime

from src.hardware.device_manager import DeviceManager
from src.hardware.interfaces import (
    EstadoCamara,
    Origen,
    Resultado,
)


class CameraManager:
    """Unico dueno de la camara. Serializa todos los accesos."""

    _instancia: "CameraManager | None" = None
    _lock_clase = threading.Lock()

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.device = DeviceManager.obtener()
        self.activo = False
        self.propietario = ""          # quien la tiene tomada
        self.frames = 0
        self.frames_error = 0
        self.ultimo_frame: bytes | None = None
        self.ultimo_frame_ts: float = 0.0
        self.eventos: list[dict] = []

    @classmethod
    def obtener(cls) -> "CameraManager":
        with cls._lock_clase:
            if cls._instancia is None:
                cls._instancia = cls()
            return cls._instancia

    def _evento(self, tipo: str, detalle: str, origen: Origen) -> None:
        self.eventos.append({
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "tipo": tipo, "detalle": detalle, "origen": origen.value,
        })
        if len(self.eventos) > 200:
            del self.eventos[:-200]

    # ---- apertura / cierre ---------------------------------------------
    def abrir(self, propietario: str, timeout: float = 20.0) -> Resultado:
        """Toma la camara para un proceso. Exclusion mutua."""
        with self.lock:
            if self.activo and self.propietario != propietario:
                return Resultado(
                    False,
                    f"la camara ya la tiene '{self.propietario}'. "
                    f"Deten ese proceso antes de usar '{propietario}'.",
                    Origen.SOFTWARE_ONLY)
            if not self.device.disponible():
                return Resultado(
                    False,
                    "no hay dispositivo disponible. Conecta la ESP32-CAM "
                    "o usa el simulador.",
                    Origen.SOFTWARE_ONLY)

            hw = self.device.hw
            if hw is None:
                return Resultado(False, "dispositivo no inicializado",
                                 Origen.SOFTWARE_ONLY)

            self._evento("abrir", f"peticion de {propietario}", self.device.origen())
            r = hw.iniciar_camara(timeout=timeout)
            if not r.ok:
                self.frames_error += 1
                self._evento("error_camara", r.detalle, r.origen)
                return r

            if hw.estado_camara() != EstadoCamara.LISTA:
                return Resultado(False,
                                 f"camara en estado {hw.estado_camara().value}",
                                 self.device.origen())

            # Validar que entrega un frame REAL antes de decir que esta lista.
            jpg, rc = hw.capturar()
            if jpg is None:
                self._evento("sin_frame", rc.detalle, rc.origen)
                return Resultado(
                    False,
                    f"sensor inicializado pero no entrega frames: {rc.detalle}",
                    rc.origen)

            self.activo = True
            self.propietario = propietario
            self.ultimo_frame = jpg
            self.ultimo_frame_ts = time.time()
            self._evento("abierta",
                         f"{propietario} tomo la camara; primer frame OK",
                         r.origen)
            return Resultado(True, f"camara LISTA para {propietario}",
                             r.origen, {"primer_frame_bytes": len(jpg)})

    def leer_frame(self) -> tuple[bytes | None, Resultado]:
        """Devuelve el siguiente frame. Solo si la camara esta abierta."""
        with self.lock:
            if not self.activo or self.device.hw is None:
                return None, Resultado(False, "camara no abierta",
                                       Origen.SOFTWARE_ONLY)
            jpg, rc = self.device.hw.capturar()
            if jpg is None:
                self.frames_error += 1
                return None, rc
            self.frames += 1
            self.ultimo_frame = jpg
            self.ultimo_frame_ts = time.time()
            return jpg, rc

    def detener(self, propietario: str = "") -> Resultado:
        """Deja de capturar. NO corta la alimentacion del sensor."""
        with self.lock:
            if not self.activo:
                return Resultado(True, "la camara ya estaba inactiva",
                                 Origen.SOFTWARE_ONLY)
            quien = propietario or self.propietario
            hw = self.device.hw
            if hw is not None:
                hw.detener_camara()
                # LED apagado al detener (regla 6 de la Fase 6).
                hw.led(False)
            self.activo = False
            self.propietario = ""
            self._evento("detenida",
                         f"{quien} libero la camara; capturas detenidas",
                         self.device.origen())
            return Resultado(
                True,
                "capturas detenidas y LED apagado. El sensor NO se ha "
                "desconectado electricamente.",
                self.device.origen())

    # ---- consultas ------------------------------------------------------
    def estado(self) -> EstadoCamara:
        if self.device.hw is None:
            return EstadoCamara.INACTIVA
        return self.device.hw.estado_camara()

    def snapshot(self) -> dict:
        with self.lock:
            hw = self.device.hw
            return {
                "activa": self.activo,
                "propietario": self.propietario,
                "estado": self.estado().value,
                "frames": self.frames,
                "frames_error": self.frames_error,
                "edad_ultimo_frame_ms": (
                    round((time.time() - self.ultimo_frame_ts) * 1000, 1)
                    if self.ultimo_frame_ts else None),
                "led": hw.estado_led().as_dict() if hw else {},
                "origen": self.device.origen().value,
                "eventos": self.eventos[-10:],
            }