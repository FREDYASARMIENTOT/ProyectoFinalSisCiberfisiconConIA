"""Sesiones de entrenamiento emocional con persistencia (SDD-P4.2 Fase B).

EXTIENDE `src/web/emociones_web.py` (no lo duplica): aporta lo que faltaba:
  - Sesiones persistentes con identificador.
  - Eliminacion de muestras individuales.
  - Versionado de modelos (nunca sobrescribe el anterior).
  - Metricas completas: matriz de confusion, precision, recall, F1 por clase.

Rutas (SDD-P4.2):
    data/emociones/<clase>/          muestras (NO versionadas)
    data/emociones/sesiones.json     registro de sesiones
    modelos/emociones/versiones/     cada entrenamiento es una version nueva
    evidence/emociones/              reportes de metricas

Las muestras son datos personales: `data/` esta en .gitignore.
"""

from __future__ import annotations

import csv
import json
import shutil
import threading
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

# Rutas de la mision SDD-P4.2
DATA_EMO = ROOT / "data" / "emociones"
SESIONES = DATA_EMO / "sesiones.json"
MANIFIESTO = DATA_EMO / "emociones_manifest.csv"
MODELOS_VER = ROOT / "modelos" / "emociones" / "versiones"
EVID_EMO = ROOT / "evidence" / "emociones"

CLASES = {
    "alegre": {"id": 1, "instruccion": "Sonrisa amplia, ojos ligeramente entornados."},
    "triste": {"id": 2, "instruccion": "Comisuras hacia abajo, cejas caidas."},
    "sorprendido": {"id": 3, "instruccion": "Cejas altas, ojos y boca abiertos."},
}

OBJETIVO_POR_CLASE = 100
CAMPOS = ["procesado", "clase", "label", "sesion", "split", "nitidez",
          "calidad", "capturado", "origen"]

_lock = threading.RLock()


# ---------------------------------------------------------------------------
#  Persistencia
# ---------------------------------------------------------------------------
def _leer_json(p: Path, por_defecto):
    if not p.exists():
        return por_defecto
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return por_defecto


def _escribir_json(p: Path, datos) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")


def sesiones() -> list[dict]:
    return _leer_json(SESIONES, [])


def nueva_sesion(clase: str, objetivo: int = OBJETIVO_POR_CLASE) -> dict:
    """Crea una sesion persistente con identificador unico."""
    if clase not in CLASES:
        return {"ok": False, "error": f"clase invalida: {clase}"}
    with _lock:
        todas = sesiones()
        sid = datetime.now().strftime("%Y%m%d_%H%M%S")
        s = {
            "id": sid, "clase": clase, "objetivo": objetivo,
            "creada": datetime.now().astimezone().isoformat(timespec="seconds"),
            "estado": "abierta", "capturas": 0, "origen": "SOFTWARE_ONLY",
        }
        (DATA_EMO / clase).mkdir(parents=True, exist_ok=True)
        todas.append(s)
        _escribir_json(SESIONES, todas)
        return {"ok": True, "sesion": s}


def cerrar_sesion(sid: str) -> dict:
    with _lock:
        todas = sesiones()
        for s in todas:
            if s["id"] == sid:
                s["estado"] = "cerrada"
                s["cerrada"] = datetime.now().astimezone().isoformat(timespec="seconds")
                _escribir_json(SESIONES, todas)
                return {"ok": True, "sesion": s}
        return {"ok": False, "error": f"sesion no encontrada: {sid}"}


# ---------------------------------------------------------------------------
#  Muestras
# ---------------------------------------------------------------------------
def _leer_manifiesto() -> list[dict]:
    if not MANIFIESTO.exists():
        return []
    with MANIFIESTO.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _escribir_manifiesto(rows: list[dict]) -> None:
    MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
    with MANIFIESTO.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CAMPOS})


def conteo() -> dict[str, int]:
    c = {k: 0 for k in CLASES}
    for r in _leer_manifiesto():
        k = (r.get("clase") or "").strip()
        if k in c:
            c[k] += 1
    return c


def _relativa(p: Path) -> str:
    """Ruta relativa al proyecto si es posible; si no, la ruta absoluta.

    Necesario para que las pruebas puedan usar un directorio temporal sin
    que `relative_to` lance ValueError (bug detectado por las propias
    pruebas el 2026-11-13).
    """
    try:
        return str(p.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def guardar_muestra(clase: str, gray200: np.ndarray, sesion: str,
                    nitidez: float, origen: str = "HARDWARE_VERIFIED") -> dict:
    """Guarda una muestra 200x200 con sus metadatos.

    `origen` distingue datos REALES de sinteticos. Nunca se presenta una
    imagen sintetica como fotografia real (regla de la mision).
    """
    if clase not in CLASES:
        return {"ok": False, "error": f"clase invalida: {clase}"}
    if gray200 is None or gray200.shape != (200, 200):
        return {"ok": False, "error": "la muestra debe ser 200x200 en gris"}
    with _lock:
        destino = DATA_EMO / clase
        destino.mkdir(parents=True, exist_ok=True)
        n = len(list(destino.glob("*.png"))) + 1
        archivo = destino / f"{clase}_{sesion}_{n:04d}.png"
        cv2.imwrite(str(archivo), gray200)
        rows = _leer_manifiesto()
        rows.append({
            "procesado": _relativa(archivo),
            "clase": clase, "label": str(CLASES[clase]["id"]), "sesion": sesion,
            "split": "", "nitidez": f"{nitidez:.1f}",
            "calidad": "aceptada", "capturado":
                datetime.now().astimezone().isoformat(timespec="seconds"),
            "origen": origen,
        })
        _escribir_manifiesto(rows)
        # Actualizar contador de la sesion
        todas = sesiones()
        for s in todas:
            if s["id"] == sesion:
                s["capturas"] = s.get("capturas", 0) + 1
        _escribir_json(SESIONES, todas)
        return {"ok": True, "archivo": _relativa(archivo),
                "total_clase": conteo()[clase]}


def eliminar_muestra(procesado: str) -> dict:
    """Elimina UNA muestra concreta del disco y del manifiesto."""
    with _lock:
        rows = _leer_manifiesto()
        objetivo = [r for r in rows if r.get("procesado") == procesado]
        if not objetivo:
            return {"ok": False, "error": "muestra no encontrada"}
        p = ROOT / procesado
        borrado = False
        if p.exists():
            try:
                p.unlink()
                borrado = True
            except Exception as exc:
                return {"ok": False, "error": f"no se pudo borrar: {exc}"}
        rows = [r for r in rows if r.get("procesado") != procesado]
        _escribir_manifiesto(rows)
        return {"ok": True, "borrado": borrado, "procesado": procesado,
                "conteo": conteo()}


def listar_muestras(clase: str = "") -> list[dict]:
    rows = _leer_manifiesto()
    if clase:
        rows = [r for r in rows if r.get("clase") == clase]
    return rows


# ---------------------------------------------------------------------------
#  Division sin filtracion
# ---------------------------------------------------------------------------
def dividir(rows: list[dict], ratio_val: float = 0.25,
            seed: int = 42) -> tuple[list[dict], list[dict]]:
    """Divide train/validacion POR SESION para evitar casi-duplicados.

    Dos fotos de la misma sesion y clase son casi identicas: si una va a
    entrenamiento y otra a validacion, la metrica se infla.
    """
    grupos: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        grupos[f"{r.get('sesion','')}|{r.get('clase','')}"].append(r)
    claves = sorted(grupos)
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(claves))
    n_val = max(1, int(round(len(claves) * ratio_val))) if len(claves) > 2 else 0
    val_keys = {claves[i] for i in idx[:n_val]}
    train, val = [], []
    for k, items in grupos.items():
        (val if k in val_keys else train).extend(items)
    return train, val


# ---------------------------------------------------------------------------
#  Metricas
# ---------------------------------------------------------------------------
def metricas(y_true: list[int], y_pred: list[int],
             etiquetas: list[int]) -> dict:
    """Matriz de confusion + accuracy, precision, recall y F1 por clase."""
    n = len(etiquetas)
    mc = [[0] * n for _ in range(n)]
    pos = {e: i for i, e in enumerate(etiquetas)}
    for t, p in zip(y_true, y_pred):
        if t in pos and p in pos:
            mc[pos[t]][pos[p]] += 1

    total = sum(sum(f) for f in mc)
    aciertos = sum(mc[i][i] for i in range(n))
    accuracy = round(100.0 * aciertos / total, 2) if total else 0.0

    por_clase = {}
    for i, e in enumerate(etiquetas):
        tp = mc[i][i]
        fp = sum(mc[r][i] for r in range(n)) - tp
        fn = sum(mc[i]) - tp
        prec = round(100.0 * tp / (tp + fp), 2) if (tp + fp) else 0.0
        rec = round(100.0 * tp / (tp + fn), 2) if (tp + fn) else 0.0
        f1 = round(2 * prec * rec / (prec + rec), 2) if (prec + rec) else 0.0
        por_clase[e] = {"precision": prec, "recall": rec, "f1": f1,
                        "soporte": sum(mc[i])}

    nombres = [k for k, v in CLASES.items() if v["id"] in etiquetas]
    return {
        "accuracy": accuracy,
        "matriz_confusion": mc,
        "etiquetas": etiquetas,
        "clases": nombres,
        "por_clase": por_clase,
        "total_evaluado": total,
    }


# ---------------------------------------------------------------------------
#  Entrenamiento con versionado
# ---------------------------------------------------------------------------
def entrenar(min_por_clase: int = 20, origen: str = "SOFTWARE_ONLY") -> dict:
    """Entrena y guarda una VERSION NUEVA. Nunca sobrescribe la anterior."""
    rows = _leer_manifiesto()
    if not rows:
        return {"ok": False, "error": "no hay muestras capturadas"}

    c = conteo()
    faltan = [k for k, v in c.items() if v < min_por_clase]
    if faltan:
        return {"ok": False,
                "error": f"faltan muestras de: {', '.join(faltan)} "
                         f"(minimo {min_por_clase} por clase)",
                "conteo": c}

    # Cargar imagenes
    X, y, meta = [], [], []
    for r in rows:
        p = ROOT / r["procesado"]
        if not p.exists():
            continue
        img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        if img.shape != (200, 200):
            img = cv2.resize(img, (200, 200), interpolation=cv2.INTER_AREA)
        X.append(img)
        y.append(int(r["label"]))
        meta.append(r)
    if not X:
        return {"ok": False, "error": "no se pudo leer ninguna muestra"}

    train, val = dividir(meta)
    if not train:
        train, val = meta, []
    idx_train = [meta.index(m) for m in train]
    idx_val = [meta.index(m) for m in val]

    rec = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8,
                                             grid_x=8, grid_y=8)
    rec.train([X[i] for i in idx_train], np.array([y[i] for i in idx_train]))

    etiquetas = sorted({CLASES[k]["id"] for k in CLASES})

    def evaluar(indices):
        if not indices:
            return None
        yt, yp = [], []
        for i in indices:
            lab, _ = rec.predict(X[i])
            yt.append(y[i])
            yp.append(int(lab))
        return metricas(yt, yp, etiquetas)

    m_train = evaluar(idx_train)
    m_val = evaluar(idx_val)

    # --- Version NUEVA, nunca sobrescribe ---
    version = datetime.now().strftime("%Y%m%d_%H%M%S")
    MODELOS_VER.mkdir(parents=True, exist_ok=True)
    archivo = MODELOS_VER / f"emociones_v{version}.yml"
    rec.write(str(archivo))

    reporte = {
        "version": version,
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "modelo": str(archivo.relative_to(ROOT)).replace("\\", "/"),
        "origen": origen,
        "clases": {k: CLASES[k]["id"] for k in CLASES},
        "muestras_por_clase": c,
        "total_muestras": len(X),
        "train": len(idx_train),
        "validacion": len(idx_val),
        "grupos": len({f"{m.get('sesion','')}|{m.get('clase','')}" for m in meta}),
        "algoritmo": "LBPH",
        "parametros": {"radius": 1, "neighbors": 8, "grid_x": 8, "grid_y": 8},
        "metricas_train": m_train,
        "metricas_validacion": m_val,
        "limitacion": (
            "LBPH compara texturas faciales, no interpreta emociones. Con una "
            "sola persona y 3 clases el resultado es de demo. Una precision "
            "alta en validacion NO implica deteccion fiable de emociones."),
    }
    EVID_EMO.mkdir(parents=True, exist_ok=True)
    rep = EVID_EMO / f"entrenamiento_v{version}.json"
    _escribir_json(rep, reporte)

    # Indice de versiones
    idx = _leer_json(EVID_EMO / "versiones.json", [])
    idx.append({"version": version, "modelo": reporte["modelo"],
                "reporte": str(rep.relative_to(ROOT)).replace("\\", "/"),
                "accuracy_val": (m_val or {}).get("accuracy"),
                "total_muestras": len(X), "origen": origen})
    _escribir_json(EVID_EMO / "versiones.json", idx)

    return {"ok": True, **reporte, "reporte": str(rep.relative_to(ROOT))}


def versiones() -> list[dict]:
    return _leer_json(EVID_EMO / "versiones.json", [])


def resumen() -> dict:
    c = conteo()
    total = sum(c.values())
    return {
        "clases": {k: {"id": v["id"], "instruccion": v["instruccion"],
                       "muestras": c[k]} for k, v in CLASES.items()},
        "total": total,
        "objetivo_por_clase": OBJETIVO_POR_CLASE,
        "suficiente": total > 0 and all(v >= OBJETIVO_POR_CLASE
                                        for v in c.values()),
        "sesiones": sesiones()[-5:],
        "versiones": versiones()[-5:],
        "carpeta_datos": str(DATA_EMO.relative_to(ROOT)).replace("\\", "/"),
        "carpeta_modelos": str(MODELOS_VER.relative_to(ROOT)).replace("\\", "/"),
        "nota": ("Las muestras son datos personales: data/ esta ignorada por "
                 "Git. Cada entrenamiento crea una version nueva."),
    }