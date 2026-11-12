"""Captura y entrenamiento de emociones DESDE LA WEB (SDD-EMO-01 Fase E1/E2).

Responde a la peticion del usuario:

  "desarrolla la funcionalidad de entrenamiento de la captura por la webapp
   de las fotografias de mi rostro con las tres emociones, guardalas en una
   carpeta especial de entrenamiento de emociones y alistalas para un
   entrenamiento en reconocimiento de emociones con la camara"

Flujo:
  1. La web llama a capturar_emocion(emocion, n) -> guarda n fotos del rostro
     en Fotografias/emociones/<emocion>/ y actualiza el manifiesto.
  2. La web llama a entrenar_emociones() -> entrena LBPH con las 3 clases y
     escribe modelos/lbph/emociones/modelo_emociones.yml

RUTAS SEPARADAS: no toca el dataset ni el modelo facial.
Todo corre en un hilo para no bloquear el servidor web.
"""

from __future__ import annotations

import csv
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

EMO_ROOT = ROOT / "Fotografias" / "emociones"
EMO_MANIFEST = EMO_ROOT / "emociones_manifest.csv"
EMO_MODEL_DIR = ROOT / "modelos" / "lbph" / "emociones"
EMO_MODEL = EMO_MODEL_DIR / "modelo_emociones.yml"
EMO_REPORT = ROOT / "evidence" / "emociones" / "entrenamiento_emociones.json"

PERSONA = "Fredy"

EMOCIONES = {
    "triste": {"id": 1, "instruccion": "Pon cara TRISTE: comisuras hacia abajo, cejas caidas."},
    "alegre": {"id": 2, "instruccion": "Pon cara ALEGRE: sonrisa amplia, ojos algo entornados."},
    "sorprendido": {"id": 3, "instruccion": "Pon cara SORPRENDIDO: cejas altas, ojos y boca abiertos."},
}

CAMPOS = ["processed_path", "label", "emocion", "persona", "session_id",
          "split", "original", "face_quality", "captured_at"]

# ---------------------------------------------------------------------------
#  Estado compartido para que la web lo muestre en vivo
# ---------------------------------------------------------------------------
class EstadoEmociones:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.ocupado = False
        self.tarea = ""            # "captura" | "entrenamiento" | ""
        self.emocion = ""
        self.progreso = 0
        self.objetivo = 0
        self.mensaje = ""
        self.ultimo_error = ""
        self.iniciado = ""
        self.terminado = ""

    def as_dict(self) -> dict:
        with self.lock:
            return {
                "ocupado": self.ocupado,
                "tarea": self.tarea,
                "emocion": self.emocion,
                "progreso": self.progreso,
                "objetivo": self.objetivo,
                "mensaje": self.mensaje,
                "ultimo_error": self.ultimo_error,
                "iniciado": self.iniciado,
                "terminado": self.terminado,
            }

    def set(self, **kw) -> None:
        with self.lock:
            for k, v in kw.items():
                setattr(self, k, v)


ESTADO = EstadoEmociones()


# ---------------------------------------------------------------------------
#  Manifiesto
# ---------------------------------------------------------------------------
def leer_manifiesto() -> list[dict]:
    if not EMO_MANIFEST.exists():
        return []
    with EMO_MANIFEST.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def escribir_manifiesto(rows: list[dict]) -> None:
    EMO_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with EMO_MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CAMPOS})


def conteo_por_emocion() -> dict[str, int]:
    c = {e: 0 for e in EMOCIONES}
    for r in leer_manifiesto():
        e = (r.get("emocion") or "").strip()
        if e in c:
            c[e] += 1
    return c


def resumen() -> dict:
    c = conteo_por_emocion()
    total = sum(c.values())
    return {
        "por_emocion": c,
        "total": total,
        "minimo_recomendado": 20,
        "suficiente": total > 0 and all(v >= 20 for v in c.values()),
        "modelo_existe": EMO_MODEL.exists(),
        "modelo": str(EMO_MODEL.relative_to(ROOT)).replace("\\", "/"),
        "carpeta": str(EMO_ROOT.relative_to(ROOT)).replace("\\", "/"),
        "instrucciones": {e: v["instruccion"] for e, v in EMOCIONES.items()},
        "estado": ESTADO.as_dict(),
        "nota": ("Una sola persona. LBPH compara texturas faciales; no "
                 "interpreta emociones. Resultado de demo, no clinico."),
    }


# ---------------------------------------------------------------------------
#  CAPTURA
# ---------------------------------------------------------------------------
def _capturar_sync(emocion: str, cantidad: int,
                   obtener_frame, set_guia=None) -> dict:
    """Captura `cantidad` fotos de `emocion` usando el frame de la webapp.

    `obtener_frame` es una funcion que devuelve el ultimo frame BGR (o None).
    Asi se reutiliza la MISMA camara que la inferencia: no se abre COM11 dos
    veces ni se compite por el framebuffer.
    """
    from src.detector_rostros import FaceDetector

    if emocion not in EMOCIONES:
        return {"ok": False, "error": f"emocion desconocida: {emocion}"}

    cfg = EMOCIONES[emocion]
    destino = EMO_ROOT / emocion
    destino.mkdir(parents=True, exist_ok=True)
    detector = FaceDetector(ROOT / "models" / "face_detection_yunet_2023mar.onnx")
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    rows = leer_manifiesto()

    ESTADO.set(tarea="captura", emocion=emocion, progreso=0, objetivo=cantidad,
               mensaje=f"Capturando {emocion}...", iniciado=datetime.now()
               .astimezone().isoformat(timespec="seconds"), ultimo_error="")
    # Guia sobre el video (SDD-EMO-02 M4)
    if set_guia:
        set_guia(titulo=f"CAPTURANDO: {emocion.upper()}",
                 detalle=cfg["instruccion"], progreso=f"0/{cantidad}")

    guardadas = 0
    intentos = 0
    max_intentos = max(60, cantidad * 6)
    while guardadas < cantidad and intentos < max_intentos:
        intentos += 1
        frame = obtener_frame()
        if frame is None:
            time.sleep(0.25)
            continue
        face = detector.best(frame)
        if face is None:
            ESTADO.set(mensaje=f"{emocion}: acerca el rostro a la camara")
            time.sleep(0.2)
            continue
        crop = detector.crop_face(frame, face, size=200)
        if crop is None:
            continue
        gray = cv2.equalizeHist(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))
        nitidez = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if nitidez < 20.0:
            ESTADO.set(mensaje=f"{emocion}: imagen borrosa, mantente quieto")
            time.sleep(0.2)
            continue

        guardadas += 1
        nombre = f"{PERSONA}_{emocion}_{session_id}_{guardadas:02d}.png"
        out = destino / nombre
        cv2.imwrite(str(out), gray)
        rows.append({
            "processed_path": str(out.relative_to(ROOT)).replace("\\", "/"),
            "label": str(cfg["id"]),
            "emocion": emocion,
            "persona": PERSONA,
            "session_id": session_id,
            "split": "train",
            "original": "",
            "face_quality": f"{nitidez:.1f}",
            "captured_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        })
        escribir_manifiesto(rows)
        ESTADO.set(progreso=guardadas,
                   mensaje=f"{emocion}: {guardadas}/{cantidad}")
        if set_guia:
            set_guia(progreso=f"{guardadas}/{cantidad}")
        time.sleep(0.35)   # separar tomas para variar ligeramente

    # Quitar la guia al terminar.
    if set_guia:
        set_guia(titulo="", detalle="", progreso="")

    c = conteo_por_emocion()
    return {
        "ok": guardadas > 0,
        "guardadas": guardadas,
        "emocion": emocion,
        "por_emocion": c,
        "mensaje": (f"Guardadas {guardadas} fotos de '{emocion}'. "
                    f"Totales: {c}"),
    }


# ---------------------------------------------------------------------------
#  ENTRENAMIENTO
# ---------------------------------------------------------------------------
def _entrenar_sync(min_por_clase: int = 10) -> dict:
    """Entrena LBPH de emociones. Reparte train/validation y no toca el facial."""
    ESTADO.set(tarea="entrenamiento", emocion="", progreso=0, objetivo=0,
               mensaje="Preparando entrenamiento...",
               iniciado=datetime.now().astimezone().isoformat(timespec="seconds"),
               ultimo_error="")

    rows = leer_manifiesto()
    if not rows:
        return {"ok": False, "error": "no hay fotos capturadas"}

    # Cargar imagenes
    X, y, meta = [], [], []
    for r in rows:
        p = ROOT / r["processed_path"]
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
        return {"ok": False, "error": "no se pudo leer ninguna imagen"}

    # Comprobar que TODAS las clases tienen suficientes muestras
    from collections import Counter
    cnt = Counter(y)
    faltantes = {EMOCIONES[e]["id"]: n for e, n in
                 ((k, v) for k, v in
                  {EMOCIONES[e]["id"]: conteo_por_emocion()[e] for e in EMOCIONES}.items())}
    ids_ok = [EMOCIONES[e]["id"] for e in EMOCIONES]
    sin_clase = [EMOCIONES[e]["id"] for e in EMOCIONES
                 if conteo_por_emocion()[e] < min_por_clase]
    if sin_clase:
        nombres = [k for k, v in EMOCIONES.items() if v["id"] in sin_clase]
        return {"ok": False,
                "error": (f"faltan fotos: {', '.join(nombres)} necesitan al "
                          f"menos {min_por_clase} cada una"),
                "por_emocion": conteo_por_emocion()}

    # Reparto por grupo (sesion) para no fugar casi-duplicados
    grupos = sorted({m["session_id"] for m in meta})
    n_val = max(1, round(len(grupos) * 0.2)) if len(grupos) > 2 else 0
    val_grupos = set(grupos[:n_val]) if n_val else set()

    idx_train = [i for i, m in enumerate(meta) if m["session_id"] not in val_grupos]
    idx_val = [i for i, m in enumerate(meta) if m["session_id"] in val_grupos]
    if not idx_train:
        idx_train, idx_val = list(range(len(X))), []

    rec = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8,
                                             grid_x=8, grid_y=8)
    ESTADO.set(mensaje=f"Entrenando con {len(idx_train)} imagenes...")
    rec.train([X[i] for i in idx_train], np.array([y[i] for i in idx_train]))

    # Evaluacion
    def evaluar(indices):
        if not indices:
            return None
        aciertos = 0
        dists = []
        for i in indices:
            lab, dist = rec.predict(X[i])
            dists.append(float(dist))
            if int(lab) == y[i]:
                aciertos += 1
        return {
            "n": len(indices),
            "aciertos": aciertos,
            "precision": round(100.0 * aciertos / len(indices), 1),
            "distancia_media": round(sum(dists) / len(dists), 2),
        }

    met_train = evaluar(idx_train)
    met_val = evaluar(idx_val)

    EMO_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    rec.write(str(EMO_MODEL))

    conteo = conteo_por_emocion()
    reporte = {
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        "modelo": str(EMO_MODEL.relative_to(ROOT)).replace("\\", "/"),
        "persona": PERSONA,
        "clases": {e: EMOCIONES[e]["id"] for e in EMOCIONES},
        "fotos_por_emocion": conteo,
        "total_fotos": len(X),
        "train": len(idx_train),
        "validation": len(idx_val),
        "grupos": len(grupos),
        "metricas_train": met_train,
        "metricas_validation": met_val,
        "parametros": {"radius": 1, "neighbors": 8, "grid_x": 8, "grid_y": 8},
        "limitacion": ("Una sola persona y 3 clases. LBPH compara texturas, no "
                       "comprende emociones: precision alta en validacion NO "
                       "significa deteccion fiable de emociones reales."),
    }
    EMO_REPORT.parent.mkdir(parents=True, exist_ok=True)
    EMO_REPORT.write_text(json.dumps(reporte, indent=2, ensure_ascii=False),
                          encoding="utf-8")
    return {"ok": True, **reporte}


# ---------------------------------------------------------------------------
#  API en hilo (no bloquea el servidor web)
# ---------------------------------------------------------------------------
def lanzar_captura(emocion: str, cantidad: int, obtener_frame,
                   set_guia=None) -> dict:
    if ESTADO.as_dict()["ocupado"]:
        return {"ok": False, "error": "ya hay una tarea en curso"}
    ESTADO.set(ocupado=True, ultimo_error="", terminado="")

    def trabajo():
        try:
            r = _capturar_sync(emocion, cantidad, obtener_frame, set_guia)
            ESTADO.set(mensaje=r.get("mensaje", ""),
                       ultimo_error="" if r.get("ok") else r.get("error", ""))
        except Exception as exc:
            ESTADO.set(ultimo_error=f"{type(exc).__name__}: {exc}")
        finally:
            if set_guia:
                try:
                    set_guia(titulo="", detalle="", progreso="")
                except Exception:
                    pass
            ESTADO.set(ocupado=False, tarea="",
                       terminado=datetime.now().astimezone()
                       .isoformat(timespec="seconds"))

    threading.Thread(target=trabajo, name="captura-emociones", daemon=True).start()
    return {"ok": True, "iniciado": True, "emocion": emocion, "objetivo": cantidad}


def lanzar_entrenamiento(min_por_clase: int = 10) -> dict:
    if ESTADO.as_dict()["ocupado"]:
        return {"ok": False, "error": "ya hay una tarea en curso"}

    # Comprobacion rapida ANTES de lanzar el hilo, para dar error inmediato.
    c = conteo_por_emocion()
    faltan = [e for e, n in c.items() if n < min_por_clase]
    if faltan:
        return {"ok": False,
                "error": f"faltan fotos de: {', '.join(faltan)} "
                         f"(minimo {min_por_clase} por emocion)",
                "por_emocion": c}

    ESTADO.set(ocupado=True, ultimo_error="", terminado="")
    resultado: dict = {}

    def trabajo():
        try:
            r = _entrenar_sync(min_por_clase)
            resultado.update(r)
            ESTADO.set(mensaje=("Modelo entrenado" if r.get("ok")
                                else r.get("error", "")),
                       ultimo_error="" if r.get("ok") else r.get("error", ""))
        except Exception as exc:
            ESTADO.set(ultimo_error=f"{type(exc).__name__}: {exc}")
        finally:
            ESTADO.set(ocupado=False, tarea="",
                       terminado=datetime.now().astimezone()
                       .isoformat(timespec="seconds"))

    threading.Thread(target=trabajo, name="entrenar-emociones",
                     daemon=True).start()
    return {"ok": True, "iniciado": True, "por_emocion": c}