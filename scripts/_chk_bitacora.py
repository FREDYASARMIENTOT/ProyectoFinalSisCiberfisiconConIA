"""Comprobacion puntual de la bitacora (demo 2026-11-14). Solo lectura."""
import json
from collections import Counter

RUTA = "logs/camera/camera_activity.jsonl"

rows = []
with open(RUTA, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            pass

print(f"total eventos: {len(rows)}")
if not rows:
    raise SystemExit(0)

ult = rows[-1].get("session_id")
ses = [r for r in rows if r.get("session_id") == ult]
print(f"sesion actual: {ult} | eventos: {len(ses)}")

# Eventos de reset (la prueba clave de la correccion)
resets = [r for r in ses
          if "reset" in json.dumps(r, ensure_ascii=False).lower()]
print(f"eventos con 'reset': {len(resets)}")
for r in resets:
    print("   ", r.get("timestamp_local"), r.get("event"), r.get("detail"))

print()
print("conteo por evento:")
for ev, n in Counter(r.get("event", "?") for r in ses).most_common():
    print(f"   {ev:<28} {n}")

print()
print("ultimos 15 eventos:")
for r in ses[-15:]:
    ts = (r.get("timestamp_local") or "")[11:19]
    extra = r.get("error_message") or r.get("note") or ""
    print(f"   {ts} | {r.get('component',''):<12} | {r.get('event',''):<24} | {str(extra)[:60]}")