"""Lectura de secretos locales para el proceso de la webapp.

Lee `config/secrets.h` SIN exponer los valores: solo se usan internamente
para autenticar contra la ESP32. Nunca se imprimen, ni se registran en logs,
ni se envian al navegador.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRETS = ROOT / "config" / "secrets.h"

_cache: dict[str, str] = {}


def _read(name: str) -> str:
    """Lee `#define NAME "valor"` de config/secrets.h."""
    if name in _cache:
        return _cache[name]
    try:
        txt = SECRETS.read_text(encoding="utf-8", errors="replace")
        m = re.search(rf'#define\s+{name}\s+"([^"]*)"', txt)
        val = m.group(1).strip() if m else ""
    except Exception:
        val = ""
    _cache[name] = val
    return val


def device_token() -> str:
    """Token de autenticacion de la API. NO se expone nunca."""
    return _read("DEVICE_TOKEN")


def has_token() -> bool:
    """Indica si hay token configurado, sin revelarlo."""
    t = device_token()
    return bool(t) and not t.startswith("CAMBIA_ESTE")