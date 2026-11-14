"""Administrador unico del dispositivo (SDD-P4.1 Fases 2 y 4).

Decide si se usa hardware REAL o el SIMULADOR, aplica la maquina de estados
y garantiza que exista UN UNICO propietario del dispositivo.

REGLA (leccion L3/L4): una sola instancia efectiva. El administrador es un
singleton y expone `propietario` para poder auditar quien lo controla.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime

from src.hardware.esp32_simulator import Esp32CamSimulator
from src.hardware.interfaces import (
    EstadoCamara,
    EstadoDispositivo,
    HardwareCamara,
    Origen,
    Resultado,
)
from src.hardware import usb_detector


class DeviceManager:
    """Unico dueno del dispositivo. Maquina de estados centralizada."""

    _instancia: "DeviceManager | None" = None
    _lock_clase = threading.Lock()

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.hw: HardwareCamara | None = None
        self.modo: str = "DESCONOCIDO"      # REAL | SIMULADO
        self.estado: EstadoDispositivo = EstadoDispositivo.NO_DEVICE
        self.propietario: str = ""          # quien lo abrio
        self.eventos: list[dict] = []
        self.detectado_en: str = ""
        self.ultimo_error: str = ""
        self._sim: Esp32CamSimulator | None = None
        # Cache del sondeo USB, para no consultar en bucle (leccion L3).
        self._usb_cache: dict = {}
        self._usb_ts: float = 0.0
        self._usb_intervalo: float = 2.0

    # ---- singleton ------------------------------------------------------
    @classmethod
    def obtener(cls) -> "DeviceManager":
        with cls._lock_clase:
            if cls._instancia is None:
                cls._instancia = cls()
            return cls._instancia

    # ---- eventos --------------------------------------------------------
    def _evento(self, tipo: str, detalle: str, origen: Origen) -> None:
        with self.lock:
            self.eventos.append({
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "tipo": tipo, "detalle": detalle, "origen": origen.value,
            })
            if len(self.eventos) > 300:
                del self.eventos[:-300]

    def _set_estado(self, nuevo: EstadoDispositivo, motivo: str = "") -> None:
        with self.lock:
            if self.estado != nuevo:
                viejo = self.estado
                self.estado = nuevo
                self._evento("estado", f"{viejo.value} -> {nuevo.value} {motivo}",
                             Origen.SOFTWARE_ONLY)

    # ---- deteccion ------------------------------------------------------
    def sondeo_usb(self, forzar: bool = False) -> dict:
        """Enumera puertos con cache para no saturar el sistema."""
        ahora = time.time()
        if not forzar and (ahora - self._usb_ts) < self._usb_intervalo:
            return self._usb_cache
        self._usb_cache = usb_detector.resumen()
        self._usb_ts = ahora
        return self._usb_cache

    def usar_simulador(self, presente: bool = True,
                       fallo_camara: float = 0.0,
                       entregar_frames: bool = True) -> Resultado:
        """Activa el dispositivo SIMULADO. Nunca dice ser hardware real."""
        with self.lock:
            self._cerrar_actual()
            self._sim = Esp32CamSimulator(presente=presente,
                                          fallo_camara=fallo_camara,
                                          entregar_frames=entregar_frames)
            self.hw = self._sim
            self.modo = "SIMULADO"
            self.propietario = "simulador"
            self.detectado_en = datetime.now().astimezone().isoformat(timespec="seconds")
            if presente:
                self._set_estado(EstadoDispositivo.USB_DETECTED,
                                 "(simulado)")
                self._set_estado(EstadoDispositivo.VALIDATING_DEVICE)
                r = self._sim.validar()
                if r.ok:
                    self._set_estado(EstadoDispositivo.DEVICE_READY)
                    self._set_estado(EstadoDispositivo.CONNECTED_IDLE)
                return r
            self._set_estado(EstadoDispositivo.NO_DEVICE, "(simulado ausente)")
            return Resultado(False, "simulador sin dispositivo presente",
                             Origen.SIMULATED)

    def usar_hardware_real(self) -> Resultado:
        """Intenta usar hardware real. NO abre el puerto si no hay placa."""
        with self.lock:
            info = self.sondeo_usb(forzar=True)
            if not info.get("placa_detectada"):
                self._set_estado(EstadoDispositivo.NO_DEVICE,
                                 "sin adaptador USB-serie")
                return Resultado(False, "no se detecta la ESP32-CAM por USB",
                                 Origen.HARDWARE_VERIFIED, info)
            self._set_estado(EstadoDispositivo.USB_DETECTED,
                             info.get("puerto_placa", ""))
            # La apertura real del puerto la hace esp32_real.py, que aun no
            # se activa sin hardware presente. Se informa sin fingir.
            return Resultado(
                False,
                f"placa detectada en {info.get('puerto_placa')} pero el "
                "adaptador real no esta habilitado en este modo",
                Origen.HARDWARE_VERIFIED, info)

    def _cerrar_actual(self) -> None:
        try:
            if self.hw is not None:
                self.hw.cerrar()
        except Exception:
            pass
        self.hw = None
        self.propietario = ""

    def desconectar(self) -> None:
        """El usuario retiro el dispositivo. Se libera todo con orden."""
        with self.lock:
            self._evento("desconexion", "dispositivo retirado",
                         Origen.SOFTWARE_ONLY)
            self._cerrar_actual()
            self.modo = "DESCONOCIDO"
            self._set_estado(EstadoDispositivo.DISCONNECTED)

    # ---- consultas ------------------------------------------------------
    def disponible(self) -> bool:
        with self.lock:
            if self.hw is None:
                return False
            return bool(self.hw.info().presente)

    def listo(self) -> bool:
        with self.lock:
            return (self.estado == EstadoDispositivo.CONNECTED_IDLE
                    and self.disponible())

    def es_simulado(self) -> bool:
        return self.modo == "SIMULADO"

    def origen(self) -> Origen:
        return (Origen.SIMULATED if self.es_simulado()
                else Origen.HARDWARE_VERIFIED)

    def snapshot(self) -> dict:
        with self.lock:
            info = self.hw.info().as_dict() if self.hw else {}
            cam = (self.hw.estado_camara().value
                   if self.hw is not None else EstadoCamara.INACTIVA.value)
            led = self.hw.estado_led().as_dict() if self.hw else {
                "encendido": False, "confirmado": False,
                "origen": Origen.SOFTWARE_ONLY.value,
                "detalle": "sin dispositivo"}
            return {
                "modo": self.modo,
                "es_simulado": self.es_simulado(),
                "etiqueta_modo": ("DISPOSITIVO SIMULADO — NO ES HARDWARE REAL"
                                  if self.es_simulado() else "HARDWARE REAL"),
                "estado": self.estado.value,
                "disponible": self.disponible(),
                "listo": self.listo(),
                "propietario": self.propietario,
                "detectado_en": self.detectado_en,
                "info": info,
                "camara": cam,
                "led": led,
                "ultimo_error": self.ultimo_error,
                "eventos": self.eventos[-12:],
            }