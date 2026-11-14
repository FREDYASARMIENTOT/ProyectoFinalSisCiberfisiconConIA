"""Capa de hardware desacoplada (SDD-P4.1).

Permite que la aplicacion funcione con hardware real o con un dispositivo
simulado, sin que el resto del codigo sepa cual esta en uso.
"""

from src.hardware.interfaces import (
    EstadoCamara,
    EstadoDispositivo,
    EstadoLed,
    HardwareCamara,
    InfoDispositivo,
    Origen,
    Resultado,
    etiqueta_origen,
)

__all__ = [
    "EstadoCamara",
    "EstadoDispositivo",
    "EstadoLed",
    "HardwareCamara",
    "InfoDispositivo",
    "Origen",
    "Resultado",
    "etiqueta_origen",
]