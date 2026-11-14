"""Orquestacion: maquina de estados, procesos y ciclo de vida (SDD-P4.1)."""

from src.orchestration.process_manager import (
    PROCESOS,
    PROCESO_POR_DEFECTO,
    EstadoProceso,
    ProcessManager,
)

__all__ = [
    "PROCESOS",
    "PROCESO_POR_DEFECTO",
    "EstadoProceso",
    "ProcessManager",
]