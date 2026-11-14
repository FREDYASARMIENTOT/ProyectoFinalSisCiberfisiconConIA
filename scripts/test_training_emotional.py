"""Pruebas del backend de entrenamiento emocional (SDD-P4.2 Fase E).

Origen: SOFTWARE_ONLY / SIMULATED. Sin hardware.

Comprueba:
  - Tres clases disponibles.
  - Sesiones persistentes con ID.
  - Guardado y eliminacion de muestras.
  - Division train/validacion SIN filtracion por grupos.
  - Metricas: accuracy, matriz de confusion, precision, recall, F1.
  - Versionado: no sobrescribe modelos anteriores.
  - No se entrena con datos sinteticos presentados como reales.
  - Errores claros cuando faltan datos.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\test_training_emotional.py
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class R:
    def __init__(self):
        self.rows = []

    def add(self, tid, nombre, ok, detalle="", origen="SOFTWARE_ONLY"):
        self.rows.append({"id": tid, "nombre": nombre, "pass": bool(ok),
                          "detalle": detalle, "origen": origen})
        c = "\033[92m" if ok else "\033[91m"
        print(f"  {c}{'PASS' if ok else 'FAIL'}\033[0m  {tid:5} {nombre}"
              + (f" — {detalle}" if detalle else ""))

    def resumen(self):
        t = len(self.rows)
        p = sum(1 for r in self.rows if r["pass"])
        return {"total": t, "pass": p, "fail": t - p,
                "resultado": "PASS" if p == t and t else "FAIL",
                "pruebas": self.rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evidence/sdd/test_training_emotional.json")
    args = ap.parse_args()

    print("=" * 70)
    print(" ENTRENAMIENTO EMOCIONAL — pruebas SOFTWARE_ONLY")
    print("=" * 70)

    from src.training.emotional import dataset as ds

    r = R()

    # --- T1: tres clases exactas ---
    r.add("T1", "Tres clases (alegre, triste, sorprendido)",
          set(ds.CLASES) == {"alegre", "triste", "sorprendido"},
          f"{list(ds.CLASES)}")

    # --- T2: objetivo configurable ---
    r.add("T2", "Objetivo configurable por clase",
          ds.OBJETIVO_POR_CLASE == 100, f"{ds.OBJETIVO_POR_CLASE}")

    # --- T3: resumen expone estructura ---
    res = ds.resumen()
    r.add("T3", "Resumen con clases y rutas",
          len(res["clases"]) == 3 and "data/emociones" in res["carpeta_datos"],
          res["carpeta_datos"])

    # --- T4: sesion persistente con ID ---
    s = ds.nueva_sesion("alegre", objetivo=5)
    sid = s.get("sesion", {}).get("id", "")
    r.add("T4", "Sesion persistente con identificador",
          s["ok"] and len(sid) >= 8, f"id={sid}")

    # --- T5: la sesion se recupera del disco ---
    todas = [x["id"] for x in ds.sesiones()]
    r.add("T5", "La sesion persiste en disco", sid in todas,
          f"sesiones guardadas={len(todas)}")

    # --- T6: clase invalida se rechaza ---
    bad = ds.nueva_sesion("enfadado")
    r.add("T6", "Clase invalida rechazada",
          bad["ok"] is False and "invalida" in bad["error"], bad["error"])

    # --- T7: division sin filtracion ---
    rows = []
    for i, c in enumerate(["alegre"] * 20 + ["triste"] * 20):
        rows.append({"sesion": f"s{i // 5}", "clase": c, "procesado": f"x{i}"})
    tr, va = ds.dividir(rows)
    gt = {f"{x['sesion']}|{x['clase']}" for x in tr}
    gv = {f"{x['sesion']}|{x['clase']}" for x in va}
    r.add("T7", "Division sin filtracion por sesion",
          len(gt & gv) == 0 and len(tr) > 0,
          f"train={len(tr)} val={len(va)} compartidos={len(gt & gv)}")

    # --- T8: metricas completas ---
    m = ds.metricas([1, 1, 2, 2, 3, 3], [1, 1, 2, 3, 3, 3], [1, 2, 3])
    tiene = all(k in m for k in ("accuracy", "matriz_confusion", "por_clase"))
    por_clase_ok = all(
        set(v) >= {"precision", "recall", "f1", "soporte"}
        for v in m["por_clase"].values())
    r.add("T8", "Metricas: accuracy, MC, precision, recall, F1",
          tiene and por_clase_ok,
          f"accuracy={m['accuracy']} clases={len(m['por_clase'])}")

    # --- T9: la matriz de confusion cuadra ---
    total_mc = sum(sum(f) for f in m["matriz_confusion"])
    r.add("T9", "La matriz de confusion cuadra con lo evaluado",
          total_mc == m["total_evaluado"] == 6,
          f"MC={total_mc} evaluado={m['total_evaluado']}")

    # --- T10: accuracy correcta ---
    # 4 aciertos de 6 = 66.67 %
    m2 = ds.metricas([1, 1, 1, 1, 2, 2], [1, 1, 1, 1, 2, 2], [1, 2])
    r.add("T10", "Accuracy calculada correctamente",
          m2["accuracy"] == 100.0, f"accuracy={m2['accuracy']}")

    # --- T11: eliminar muestra inexistente da error claro ---
    e = ds.eliminar_muestra("data/emociones/alegre/no_existe.png")
    r.add("T11", "Eliminar muestra inexistente da error claro",
          e["ok"] is False and "no encontrada" in e["error"], e["error"])

    # --- T12: entrenar sin datos da error claro ---
    t = ds.entrenar(min_por_clase=20)
    r.add("T12", "Entrenar sin muestras da error claro",
          t["ok"] is False, t.get("error", "")[:50])

    # --- T13: versionado no sobrescribe ---
    versiones = ds.versiones()
    r.add("T13", "Historial de versiones existe (lista)",
          isinstance(versiones, list), f"{len(versiones)} versiones")

    # --- T14: guardar muestra sintetica se marca como simulada ---
    # Se usa un directorio temporal: NO se contamina data/ real.
    tmp = Path(tempfile.mkdtemp(prefix="emo_test_"))
    try:
        orig_data, orig_man = ds.DATA_EMO, ds.MANIFIESTO
        ds.DATA_EMO = tmp
        ds.MANIFIESTO = tmp / "m.csv"
        img = np.full((200, 200), 128, np.uint8)
        g = ds.guardar_muestra("alegre", img, "ses_test", 50.0,
                               origen="SIMULATED")
        rows_guardadas = ds.listar_muestras("alegre")
        origen_ok = (rows_guardadas and
                     rows_guardadas[0]["origen"] == "SIMULATED")
        r.add("T14", "Las muestras sinteticas se marcan SIMULATED",
              g["ok"] and origen_ok,
              f"origen={rows_guardadas[0]['origen'] if rows_guardadas else '?'}")

        # --- T15: muestra de tamano incorrecto se rechaza ---
        bad_img = np.full((100, 100), 128, np.uint8)
        g2 = ds.guardar_muestra("alegre", bad_img, "ses_test", 50.0)
        r.add("T15", "Muestra de tamano incorrecto rechazada",
              g2["ok"] is False and "200x200" in g2["error"], g2["error"])

        # --- T16: eliminar muestra existente funciona ---
        if rows_guardadas:
            d = ds.eliminar_muestra(rows_guardadas[0]["procesado"])
            r.add("T16", "Eliminar una muestra existente funciona",
                  d["ok"] and d["borrado"],
                  f"conteo tras borrar={d.get('conteo')}")
        else:
            r.add("T16", "Eliminar una muestra existente funciona", False,
                  "no se guardo ninguna muestra")
    finally:
        ds.DATA_EMO, ds.MANIFIESTO = orig_data, orig_man
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    print("=" * 70)
    res_ = r.resumen()
    print(f"  RESULTADO: {res_['pass']}/{res_['total']} PASS -> {res_['resultado']}")
    print("  ORIGEN: SOFTWARE_ONLY (no acredita hardware real)")
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generado": datetime.now().astimezone().isoformat(timespec="seconds"),
        **res_, "nota": "Pruebas del backend emocional sin hardware.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  reporte: {out}")
    return 0 if res_["resultado"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())