"""Deteccion de la ESP32-CAM por USB (SDD-P4.1 Fase 4).

REGLA (leccion L4): NO se depende de COM11. Se descubren los puertos y se
identifica la placa por VID/PID (FTDI FT232R = 0403:6001), que es el
adaptador USB-serie del proyecto.

IMPORTANTE: este modulo NO abre el puerto en exclusiva. Solo enumera.
Abrir el puerto es responsabilidad del administrador de dispositivo, para
que exista UN UNICO propietario de COM.
"""

from __future__ import annotations

from dataclasses import dataclass

from serial.tools import list_ports

# Adaptador del proyecto: FTDI FT232R
FTDI_VID = "0403"
FTDI_PID = "6001"

# Otros USB-serie conocidos en este equipo, para NO confundirlos con la placa.
VIDS_AJENOS = {
    "1a86": "CH340/CH341 (otro adaptador)",
    "10c4": "CP210x (otro adaptador)",
    "2341": "Arduino",
}


@dataclass
class PuertoDetectado:
    device: str
    description: str
    vid: str
    pid: str
    serial_number: str
    es_ftdi: bool
    es_placa_probable: bool
    hwid: str

    def as_dict(self) -> dict:
        return {
            "device": self.device,
            "description": self.description,
            "vid": self.vid,
            "pid": self.pid,
            "serial": self.serial_number,
            "es_ftdi": self.es_ftdi,
            "es_placa_probable": self.es_placa_probable,
        }


def _hex(v) -> str:
    try:
        return f"{int(v):04x}" if v is not None else ""
    except Exception:
        return ""


def enumerar_puertos() -> list[PuertoDetectado]:
    """Enumera los puertos serie SIN abrirlos."""
    salida: list[PuertoDetectado] = []
    try:
        puertos = list(list_ports.comports())
    except Exception:
        return salida

    for p in puertos:
        vid = _hex(getattr(p, "vid", None))
        pid = _hex(getattr(p, "pid", None))
        es_ftdi = (vid == FTDI_VID and pid == FTDI_PID)
        # La placa tambien puede aparecer como "USB Serial Port" sin VID legible.
        probable = es_ftdi or ("USB Serial" in (p.description or "")
                               and vid not in VIDS_AJENOS)
        salida.append(PuertoDetectado(
            device=p.device,
            description=p.description or "",
            vid=vid, pid=pid,
            serial_number=getattr(p, "serial_number", "") or "",
            es_ftdi=es_ftdi,
            es_placa_probable=probable,
            hwid=getattr(p, "hwid", "") or "",
        ))
    return salida


def buscar_placa() -> PuertoDetectado | None:
    """Devuelve el puerto mas probable de la ESP32-CAM, o None.

    Prioridad:
      1. FTDI 0403:6001 exacto (el adaptador del proyecto).
      2. Cualquier 'USB Serial' que no sea de un VID ajeno conocido.
    """
    puertos = enumerar_puertos()
    for p in puertos:
        if p.es_ftdi:
            return p
    for p in puertos:
        if p.es_placa_probable:
            return p
    return None


def resumen() -> dict:
    """Estado legible para la web y para los informes."""
    puertos = enumerar_puertos()
    placa = buscar_placa()
    return {
        "total_puertos": len(puertos),
        "puertos": [p.as_dict() for p in puertos],
        "placa_detectada": placa is not None,
        "puerto_placa": placa.device if placa else "",
        "es_ftdi": placa.es_ftdi if placa else False,
        "detalle": (
            f"ESP32-CAM probable en {placa.device} "
            f"({placa.description})" if placa
            else "No se detecta ningun adaptador USB-serie compatible"
        ),
    }