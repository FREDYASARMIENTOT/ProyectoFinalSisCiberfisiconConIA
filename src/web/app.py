"""App web local: sirve el video anotado y el estado (SDD-WEB-01, F1-04).

Endpoints:
    GET /             UI HTML
    GET /video        MJPEG con recuadro rojo/verde y etiqueta
    GET /api/status   estado JSON (distancia, umbral, fuente, latencia)
    GET /api/events   eventos
    GET /frame.jpg    ultimo frame anotado (depuracion)

Uso:
    .\\.venv\\Scripts\\python.exe -m src.web.app
    .\\.venv\\Scripts\\python.exe -m src.web.app --port COM11 --host 0.0.0.0
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.web.pipeline import InferencePipeline  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

INDEX_HTML = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Inferencia facial ESP32-CAM</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif;
         background: #0f1115; color: #e6e8eb; }
  header { padding: 14px 20px; border-bottom: 1px solid #22262e; display: flex;
           align-items: center; gap: 14px; flex-wrap: wrap; }
  h1 { font-size: 16px; margin: 0; font-weight: 600; }
  .pill { font-size: 12px; padding: 3px 10px; border-radius: 999px;
          background: #1b1f27; border: 1px solid #2a2f3a; }
  .pill.ok { background: #10331c; border-color: #1f6b38; color: #7ee2a8; }
  .pill.bad { background: #3a1418; border-color: #7a2430; color: #ff9aa6; }
  main { display: grid; grid-template-columns: minmax(0, 2.1fr) minmax(280px, 1fr);
         gap: 18px; padding: 18px; align-items: start; }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
  .video-wrap { background: #000; border: 1px solid #22262e; border-radius: 10px;
                overflow: hidden; position: relative; }
  img#video { display: block; width: 100%; height: auto; }
  .card { background: #151922; border: 1px solid #22262e; border-radius: 10px;
          padding: 14px 16px; margin-bottom: 14px; }
  .card h2 { font-size: 13px; margin: 0 0 10px; color: #9aa4b2;
             text-transform: uppercase; letter-spacing: .04em; }
  .row { display: flex; justify-content: space-between; gap: 10px; padding: 5px 0;
         font-size: 14px; border-bottom: 1px dashed #22262e; }
  .row:last-child { border-bottom: 0; }
  .k { color: #9aa4b2; }
  .v { font-variant-numeric: tabular-nums; font-weight: 600; }
  .green { color: #6ee7a0; } .red { color: #ff8a95; } .amber { color: #ffcf6e; }
  ul#events { list-style: none; margin: 0; padding: 0; font-size: 12.5px;
              max-height: 240px; overflow: auto; }
  ul#events li { padding: 4px 0; border-bottom: 1px dashed #22262e; color: #c3cad6; }
  .muted { color: #6b7480; font-size: 12px; }
  code { background: #0c0f14; padding: 1px 6px; border-radius: 4px; font-size: 12px; }
</style>
</head>
<body>
<header>
  <h1>Inferencia facial ESP32-CAM</h1>
  <span id="pillSource" class="pill">fuente: —</span>
  <span id="pillVerdict" class="pill">—</span>
  <span id="pillLat" class="pill">latencia: —</span>
</header>
<main>
  <div>
    <div class="video-wrap"><img id="video" src="/video" alt="video anotado"></div>
    <p class="muted" style="margin-top:10px">
      Recuadro <b class="red">rojo</b> = sin inferencia &nbsp;·&nbsp;
      Recuadro <b class="green">verde</b> = inferencia confirmada.
      Umbral calibrado en vivo: <span id="thr">—</span>.
    </p>
  </div>
  <aside>
    <div class="card">
      <h2>Estado</h2>
      <div class="row"><span class="k">Ejecutando</span><span class="v" id="running">—</span></div>
      <div class="row"><span class="k">Identidad</span><span class="v" id="identity">—</span></div>
      <div class="row"><span class="k">Rostro</span><span class="v" id="face">—</span></div>
      <div class="row"><span class="k">Distancia</span><span class="v" id="distance">—</span></div>
      <div class="row"><span class="k">Margen</span><span class="v" id="margin">—</span></div>
      <div class="row"><span class="k">Veredicto</span><span class="v" id="verdict">—</span></div>
      <div class="row"><span class="k">Latencia media</span><span class="v" id="latmean">—</span></div>
      <div class="row"><span class="k">Frames</span><span class="v" id="frames">—</span></div>
      <div class="row"><span class="k">Fuente</span><span class="v" id="source">—</span></div>
    </div>
    <div class="card">
      <h2>Eventos</h2>
      <ul id="events"></ul>
    </div>
    <p class="muted" id="lastError"></p>
  </aside>
</main>
<script>
async function tick() {
  try {
    const r = await fetch('/api/status', {cache: 'no-store'});
    const s = await r.json();
    const set = (id, txt, cls) => {
      const el = document.getElementById(id);
      el.textContent = txt;
      if (cls !== undefined) el.className = 'v ' + (cls || '');
    };
    const running = s.running && !s.last_error;
    document.getElementById('running').textContent = running ? 'si' : 'no';
    document.getElementById('running').className = 'v ' + (running ? 'green' : 'red');
    set('identity', s.known ? s.identity : (s.face_detected ? 'no reconocido' : '—'),
        s.known ? 'green' : 'amber');
    set('face', s.face_detected ? 'si' : 'no', s.face_detected ? 'green' : 'red');
    set('distance', s.distance === null ? '—' : s.distance.toFixed(1));
    set('margin', s.distance === null ? '—' : (s.threshold - s.distance).toFixed(1),
        s.distance !== null && s.distance <= s.threshold ? 'green' : 'red');
    set('verdict', s.verdict, s.known ? 'green' : (s.face_detected ? 'red' : 'amber'));
    set('latmean', (s.latency_mean_ms || 0).toFixed(1) + ' ms');
    set('frames', s.frames_ok + ' ok / ' + s.frames_error + ' err');
    set('source', (s.source && s.source.kind) ? s.source.kind : '—');
    document.getElementById('thr').textContent = s.threshold;
    const ps = document.getElementById('pillSource');
    ps.textContent = 'fuente: ' + ((s.source && s.source.kind) || '—');
    ps.className = 'pill ' + (running ? 'ok' : 'bad');
    const pv = document.getElementById('pillVerdict');
    pv.textContent = s.verdict;
    pv.className = 'pill ' + (s.known ? 'ok' : 'bad');
    document.getElementById('pillLat').textContent =
      'latencia: ' + (s.latency_ms || 0).toFixed(1) + ' ms';
    const ul = document.getElementById('events');
    ul.innerHTML = (s.events || []).slice().reverse()
      .map(e => '<li><b>' + e.ts.slice(11) + '</b> ' + e.kind + ' — ' + e.detail + '</li>')
      .join('');
    document.getElementById('lastError').textContent =
      s.last_error ? 'Ultimo error: ' + s.last_error : '';
  } catch (e) {
    document.getElementById('pillSource').textContent = 'sin conexion';
    document.getElementById('pillSource').className = 'pill bad';
  }
}
setInterval(tick, 1000);
tick();
// Reconectar el MJPEG si el navegador lo corta.
document.getElementById('video').addEventListener('error', () => {
  const img = document.getElementById('video');
  setTimeout(() => { img.src = '/video?t=' + Date.now(); }, 1500);
});
</script>
</body>
</html>
"""

app = FastAPI(title="Inferencia facial ESP32-CAM", version="1.0")

_pipeline: InferencePipeline | None = None
_config: dict = {}


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(INDEX_HTML)


@app.get("/api/status")
def api_status() -> JSONResponse:
    if _pipeline is None:
        return JSONResponse({"running": False, "last_error": "pipeline no iniciado"}, status_code=503)
    return JSONResponse(_pipeline.snapshot())


@app.get("/api/events")
def api_events() -> JSONResponse:
    if _pipeline is None:
        return JSONResponse([])
    return JSONResponse(_pipeline.snapshot().get("events", []))


@app.get("/frame.jpg")
def frame_jpg():
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    buf = _pipeline.annotated_jpeg()
    if not buf:
        return JSONResponse({"error": "sin frame aun"}, status_code=503)
    return StreamingResponse(iter([buf]), media_type="image/jpeg")


def _mjpeg():
    """Generador MJPEG del ultimo frame anotado."""
    boundary = b"--frame\r\n"
    last: bytes | None = None
    while True:
        if _pipeline is None:
            time.sleep(0.5)
            continue
        buf = _pipeline.annotated_jpeg()
        if buf and buf is not last:
            last = buf
            yield boundary
            yield b"Content-Type: image/jpeg\r\n"
            yield f"Content-Length: {len(buf)}\r\n\r\n".encode()
            yield buf
            yield b"\r\n"
        else:
            time.sleep(0.03)


@app.get("/video")
def video():
    return StreamingResponse(_mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame")


def main() -> int:
    global _pipeline, _config
    ap = argparse.ArgumentParser(description="Web local de inferencia facial (SDD-WEB-01)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--http-port", type=int, default=8000)
    ap.add_argument("--port", default="COM11", help="puerto USB de la ESP32-CAM")
    ap.add_argument("--threshold", type=float, default=106.0)
    ap.add_argument("--model", default="modelos/lbph/modelo_lbph.yml")
    ap.add_argument("--detector", default="models/face_detection_yunet_2023mar.onnx")
    ap.add_argument("--manifest", default="Fotografias/dataset/dataset_manifest.csv")
    ap.add_argument("--preferred", choices=["auto", "usb", "wifi"], default="auto")
    ap.add_argument("--wifi-url", default="")
    args = ap.parse_args()

    _config = vars(args)
    _pipeline = InferencePipeline(
        port=args.port, threshold=args.threshold, model=args.model,
        detector=args.detector, manifest=args.manifest,
        preferred=args.preferred, wifi_url=args.wifi_url,
    )
    _pipeline.start()

    print("=" * 64)
    print(" Web local de inferencia facial")
    print(f"   UI      : http://{args.host}:{args.http_port}/")
    print(f"   Video   : http://{args.host}:{args.http_port}/video")
    print(f"   Estado  : http://{args.host}:{args.http_port}/api/status")
    print(f"   USB     : {args.port} | umbral: {args.threshold} | fuente: {args.preferred}")
    print("=" * 64)

    import uvicorn
    try:
        uvicorn.run(app, host=args.host, port=args.http_port, log_level="warning")
    finally:
        _pipeline.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())