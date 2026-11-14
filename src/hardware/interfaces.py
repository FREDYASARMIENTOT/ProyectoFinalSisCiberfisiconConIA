"""Interfaz comun de hardware (SDD-P4.1 Fase 2).

Define el contrato que deben cumplir las dos implementaciones:
  - Esp32CamReal      -> hardware fisico por USB/COM o Wi-Fi
  - Esp32CamSimulator -> dispositivo simulado, SIN hardware

La aplicacion NUNCA debe depender directamente de COM11 ni de pyserial.
Solo habla con esta interfaz.

REGLA CRITICA (leccion L1 del SDD-P4.1):
  Ninguna implementacion puede afirmar que ha encendido un LED fisico si no
  lo ha confirmado. El simulador lo marca explicitamente como SIMULATED.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class Origen(str, Enum):
    """Procedencia de un dato. Nunca mezclar niveles."""

    HARDWARE_VERIFIED = "HARDWARE_VERIFIED"   # leido del dispositivo real
    SIMULATED = "SIMULATED"                   # del simulador
    SOFTWARE_ONLY = "SOFTWARE_ONLY"           # logica pura, sin dispositivo


class EstadoDispositivo(str, Enum):
    NO_DEVICE = "NO_DEVICE"
    USB_DETECTED = "USB_DETECTED"
    VALIDATING_DEVICE = "VALIDATING_DEVICE"
    DEVICE_READY = "DEVICE_READY"
    CONNECTED_IDLE = "CONNECTED_IDLE"
    DEVICE_ERROR = "DEVICE_ERROR"
    DISCONNECTED = "DISCONNECTED"


class EstadoCamara(str, Enum):
    INACTIVA = "INACTIVA"                # sin capturas (no implica apagado electrico)
    INICIALIZANDO = "INICIALIZANDO"
    LISTA = "LISTA"                      # sensor inicializado, entrega frames
    ERROR = "ERROR"


@dataclass
class InfoDispositivo:
    """Identidad del dispositivo, con su origen declarado."""

    presente: bool = False
    puerto: str = ""
    vid: str = ""
    pid: str = ""
    firmware: str = ""
    ip: str = ""
    mac: str = ""
    origen: Origen = Origen.SOFTWARE_ONLY
    detalle: str = ""

    def as_dict(self) -> dict:
        return {
            "presente": self.presente,
            "puerto": self.puerto,
            "vid": self.vid,
            "pid": self.pid,
            "firmware": self.firmware,
            "ip": self.ip,
            "mac": self.mac,
            "origen": self.origen.value,
            "detalle": self.detalle,
        }


@dataclass
class EstadoLed:
    """Estado del LED. `confirmado` es lo que importa, no lo que pedimos."""

    encendido: bool = False
    confirmado: bool = False          # True solo si el dispositivo lo confirmo
    origen: Origen = Origen.SOFTWARE_ONLY
    detalle: str = ""

    def as_dict(self) -> dict:
        return {
            "encendido": self.encendido,
            "confirmado": self.confirmado,
            "origen": self.origen.value,
            "detalle": self.detalle,
        }


@dataclass
class Resultado:
    """Resultado de una operacion de hardware."""

    ok: bool
    detalle: str = ""
    origen: Origen = Origen.SOFTWARE_ONLY
    datos: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"ok": self.ok, "detalle": self.detalle,
                "origen": self.origen.value, "datos": self.datos}


class HardwareCamara(Protocol):
    """Contrato que cumplen el dispositivo real y el simulador.

    Cualquier implementacion debe respetar estas garantias:
      - `es_simulado` indica si es o no hardware real.
      - `estado_led()` NUNCA escribe en GPIO.
      - `led(on)` es la UNICA ruta de escritura del LED.
      - `capturar()` no se llama si la camara no esta LISTA.
    """

    es_simulado: bool

    def detectar(self) -> InfoDispositivo:
        """Busca el dispositivo. No abre nada de forma exclusiva."""
        ...

    def validar(self) -> Resultado:
        """Comprueba que es realmente una ESP32-CAM y responde."""
        ...

    def info(self) -> InfoDispositivo:
        ...

    def iniciar_camara(self, timeout: float = 20.0) -> Resultado:
        """Inicializa el sensor. Deja la camara LISTA o en ERROR."""
        ...

    def detener_camara(self) -> Resultado:
        """Deja de capturar y libera recursos. No corta la alimentacion."""
        ...

    def estado_camara(self) -> EstadoCamara:
        ...

    def capturar(self) -> tuple[bytes | None, Resultado]:
        """Devuelve un JPEG y el resultado. (None, error) si no hay frame."""
        ...

    def led(self, encender: bool) -> Resultado:
        """UNICA ruta de escritura del LED. Idempotente."""
        ...

    def estado_led(self) -> EstadoLed:
        """SOLO LECTURA. Nunca modifica GPIO."""
        ...

    def cerrar(self) -> None:
        """Libera puerto y recursos."""
        ...


def etiqueta_origen(origen: Origen) -> str:
    """Texto para la interfaz, para no confundir simulado con real."""
    return {
        Origen.HARDWARE_VERIFIED: "HARDWARE REAL",
        Origen.SIMULATED: "DISPOSITIVO SIMULADO — NO ES HARDWARE REAL",
        Origen.SOFTWARE_ONLY: "SOLO SOFTWARE",
    }.get(origen, "DESCONOCIDO")