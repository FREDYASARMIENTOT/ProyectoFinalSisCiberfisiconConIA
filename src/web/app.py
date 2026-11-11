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
import os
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
  .controls { display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
              padding: 12px 18px 0; }
  button.ctl { font: inherit; font-size: 14px; font-weight: 600; cursor: pointer;
               padding: 9px 18px; border-radius: 8px; border: 1px solid #2f3743;
               background: #1c2230; color: #e6e8eb; transition: filter .15s; }
  button.ctl:hover { filter: brightness(1.25); }
  button.ctl:active { transform: translateY(1px); }
  button.ctl:disabled { opacity: .5; cursor: not-allowed; }
  button.ctl.pause { background: #3a2a12; border-color: #7a5a1e; color: #ffd88a; }
  button.ctl.resume { background: #10331c; border-color: #1f6b38; color: #7ee2a8; }
  .banner { margin: 12px 18px 0; padding: 10px 14px; border-radius: 8px;
            font-size: 13.5px; font-weight: 600; display: none; }
  .banner.show { display: block; }
  .banner.paused { background: #2b2b2b; border: 1px solid #5a5a5a; color: #e0e0e0; }
  .alert { display: none; margin: 14px 18px 0; padding: 16px 18px; border-radius: 10px;
           gap: 14px; align-items: flex-start;
           background: #3a1a10; border: 1px solid #b4551f; }
  .alert.show { display: flex; }
  .alert-icon { font-size: 26px; line-height: 1; }
  .alert-body { flex: 1; }
  .alert-title { font-size: 17px; font-weight: 700; color: #ffb27a; margin-bottom: 5px; }
  .alert-text { font-size: 13.5px; color: #f0d6c4; line-height: 1.5; }
  .alert-actions { margin-top: 11px; display: flex; align-items: center; gap: 12px;
                   flex-wrap: wrap; }
  .ok-alert { background: #10331c; border-color: #1f6b38; }
  .ok-alert .alert-title { color: #7ee2a8; }
  .ok-alert .alert-text { color: #cfe9d9; }
  .pulse { animation: pulse 2s ease-in-out infinite; }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .62; } }
</style>
</head>
<body>
<header>
  <h1>Inferencia facial ESP32-CAM</h1>
  <span id="pillSource" class="pill">fuente: —</span>
  <span id="pillVerdict" class="pill">—</span>
  <span id="pillLat" class="pill">latencia: —</span>
</header>
<div class="controls">
  <button id="btnToggle" class="ctl pause" onclick="togglePause()">Pausar inferencia</button>
  <span class="muted" id="ctlHint">El video sigue en vivo; solo se detiene el reconocimiento.</span>
</div>
<div id="banner" class="banner paused">Inferencia PAUSADA — no se está reconociendo a nadie.</div>

<!-- Aviso de conexion de la ESP32-CAM por Wi-Fi -->
<div id="alertBox" class="alert">
  <div class="alert-icon">📡</div>
  <div class="alert-body">
    <div class="alert-title" id="alertTitle">Conecta la ESP32-CAM ahora</div>
    <div class="alert-text">
      Red Wi-Fi: <b id="alertSsid">—</b> ·
      La placa no responde en la red. Enciéndela y espera unos segundos.
    </div>
    <div class="alert-actions">
      <button class="ctl" onclick="discoverNow()" id="btnDiscover">Buscar de nuevo</button>
      <span class="muted" id="discoverInfo"></span>
    </div>
  </div>
</div>

<!-- Aviso de dispositivo encontrado -->
<div id="okBox" class="alert ok-alert">
  <div class="alert-icon">✅</div>
  <div class="alert-body">
    <div class="alert-title">ESP32-CAM conectada por Wi-Fi</div>
    <div class="alert-text">IP <b id="okIp">—</b> · fuente Wi-Fi disponible.</div>
  </div>
</div>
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
      <div class="row"><span class="k">Inferencia</span><span class="v" id="pausado">—</span></div>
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
async function togglePause() {
  const btn = document.getElementById('btnToggle');
  btn.disabled = true;
  try {
    const r = await fetch('/api/toggle', {method: 'POST'});
    const j = await r.json();
    applyPausedUI(j.paused);
  } catch (e) {
    document.getElementById('ctlHint').textContent = 'No se pudo cambiar el estado.';
  } finally {
    btn.disabled = false;
  }
}

function applyPausedUI(paused) {
  const btn = document.getElementById('btnToggle');
  const banner = document.getElementById('banner');
  if (paused) {
    btn.textContent = 'Continuar inferencia';
    btn.className = 'ctl resume';
    banner.className = 'banner paused show';
    document.getElementById('ctlHint').textContent =
      'Inferencia detenida. El video continúa en vivo.';
  } else {
    btn.textContent = 'Pausar inferencia';
    btn.className = 'ctl pause';
    banner.className = 'banner paused';
    document.getElementById('ctlHint').textContent =
      'El video sigue en vivo; solo se detiene el reconocimiento.';
  }
}

async function discoverNow() {
  const btn = document.getElementById('btnDiscover');
  const info = document.getElementById('discoverInfo');
  btn.disabled = true;
  info.textContent = 'Buscando en la red…';
  try {
    const r = await fetch('/api/discover', {method: 'POST'});
    const j = await r.json();
    info.textContent = j.found
      ? 'Encontrada en ' + j.ip
      : 'No encontrada (' + (j.candidates_tried || 0) + ' direcciones probadas)';
    applyDeviceUI(j);
  } catch (e) {
    info.textContent = 'Error al buscar.';
  } finally {
    btn.disabled = false;
  }
}

function applyDeviceUI(dev) {
  const box = document.getElementById('alertBox');
  const ok = document.getElementById('okBox');
  const ssid = document.getElementById('alertSsid');
  if (dev && dev.wifi_ssid) ssid.textContent = dev.wifi_ssid;
  const srcOk = dev && dev.source_ok;
  if (dev && dev.found && srcOk) {
    // Todo bien: dispositivo en la red y hay fuente.
    box.className = 'alert';
    ok.className = 'alert ok-alert show';
    document.getElementById('okIp').textContent = dev.ip || '—';
  } else if (srcOk) {
    // Hay fuente (USB) pero la placa no responde por Wi-Fi: aviso suave.
    ok.className = 'alert ok-alert';
    box.className = 'alert show';
    box.style.background = '#2a2410';
    box.style.borderColor = '#7a6a1e';
    document.getElementById('alertTitle').textContent =
      'ESP32-CAM por cable (USB) — no responde en la Wi-Fi';
    document.querySelector('.alert-text').innerHTML =
      'Red Wi-Fi: <b>' + (dev.wifi_ssid || '—') + '</b> · ' +
      'El sistema funciona por cable. Para usar Wi-Fi, carga el firmware ' +
      '<code>esp32cam_wifi</code> en la placa.';
  } else {
    // Nada funciona: aviso fuerte, como pidio el usuario.
    ok.className = 'alert ok-alert';
    box.className = 'alert show pulse';
    box.style.background = '';
    box.style.borderColor = '';
    document.getElementById('alertTitle').textContent =
      'Conecta la ESP32-CAM ahora';
    document.querySelector('.alert-text').innerHTML =
      'Red Wi-Fi: <b>' + (dev.wifi_ssid || '—') + '</b> · ' +
      'La placa no responde. Enciéndela y espera unos segundos.';
  }
}

// Atajo: barra espaciadora alterna pausa (salvo al escribir en un campo).
document.addEventListener('keydown', (e) => {
  const tag = (e.target.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea') return;
  if (e.code === 'Space') { e.preventDefault(); togglePause(); }
});

async function tick() {
  try {
    const r = await fetch('/api/status', {cache: 'no-store'});
    const s = await r.json();
    applyPausedUI(!!s.paused);
    // Aviso de conexion: distingue "todo ok", "solo USB" y "nada conectado".
    const srcOk = s.running && !s.last_error;
    applyDeviceUI(Object.assign({}, s.device || {}, {
      wifi_ssid: s.wifi_ssid,
      found: !!(s.device && s.device.found),
      source_ok: srcOk,
      ip: (s.device && s.device.ip) || (s.source && s.source.detail) || ''
    }));
    if (!srcOk) {
      document.getElementById('alertTitle').textContent =
        s.alert || 'Conecta la ESP32-CAM ahora';
    }
    const set = (id, txt, cls) => {
      const el = document.getElementById(id);
      el.textContent = txt;
      if (cls !== undefined) el.className = 'v ' + (cls || '');
    };
    const running = s.running && !s.last_error;
    document.getElementById('running').textContent = running ? 'si' : 'no';
    document.getElementById('running').className = 'v ' + (running ? 'green' : 'red');
    set('pausado', s.paused ? 'pausada' : 'activa', s.paused ? 'amber' : 'green');
    if (s.paused) {
      set('identity', 'pausado', 'amber');
      set('face', '—', '');
      set('distance', '—');
      set('margin', '—');
      set('verdict', 'pausado', 'amber');
      set('frames', s.frames_ok + ' ok / ' + s.frames_paused + ' en pausa');
    } else {
      set('identity', s.known ? s.identity : (s.face_detected ? 'no reconocido' : '—'),
          s.known ? 'green' : 'amber');
      set('face', s.face_detected ? 'si' : 'no', s.face_detected ? 'green' : 'red');
      set('distance', s.distance === null ? '—' : s.distance.toFixed(1));
      set('margin', s.distance === null ? '—' : (s.threshold - s.distance).toFixed(1),
          s.distance !== null && s.distance <= s.threshold ? 'green' : 'red');
      set('verdict', s.verdict, s.known ? 'green' : (s.face_detected ? 'red' : 'amber'));
      set('frames', s.frames_ok + ' ok / ' + s.frames_error + ' err');
    }
    set('latmean', s.paused ? '—' : (s.latency_mean_ms || 0).toFixed(1) + ' ms');
    set('source', (s.source && s.source.kind) ? s.source.kind : '—');
    document.getElementById('thr').textContent = s.threshold;
    const ps = document.getElementById('pillSource');
    ps.textContent = 'fuente: ' + ((s.source && s.source.kind) || '—');
    ps.className = 'pill ' + (running ? 'ok' : 'bad');
    const pv = document.getElementById('pillVerdict');
    pv.textContent = s.paused ? 'en pausa' : s.verdict;
    pv.className = 'pill ' + (s.paused ? '' : (s.known ? 'ok' : 'bad'));
    document.getElementById('pillLat').textContent = s.paused
      ? 'latencia: —'
      : 'latencia: ' + (s.latency_ms || 0).toFixed(1) + ' ms';
    const ul = document.getElementById('events');
    ul.innerHTML = (s.events || []).slice().reverse()
      .map(e => '<li><b>' + e.ts.slice(11) + '</b> ' + e.kind + ' — ' + e.detail + '</li>')
      .join('');
    document.getElementById('lastError').textContent =
      s.last_error ? 'Ultimo error: ' + s.last_error : '';
  } catch (e) {
    // El sondeo de estado fallo (p.ej. el servidor se reinicia). No dejamos
    // el panel en un estado contradictorio: lo marcamos como reconectando.
    const ps = document.getElementById('pillSource');
    ps.textContent = 'reconectando…';
    ps.className = 'pill bad';
    set0('running', '—', 'amber');
    set0('pausado', '—', 'amber');
    document.getElementById('lastError').textContent =
      'Sin respuesta del servidor. Reintentando…';
  }
}

function set0(id, txt, cls) {
  const el = document.getElementById(id);
  if (el) { el.textContent = txt; if (cls !== undefined) el.className = 'v ' + cls; }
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


@app.post("/api/pause")
def api_pause() -> JSONResponse:
    """Pausa la inferencia (el video sigue)."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    _pipeline.set_paused(True)
    return JSONResponse({"paused": True})


@app.post("/api/resume")
def api_resume() -> JSONResponse:
    """Reanuda la inferencia."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    _pipeline.set_paused(False)
    return JSONResponse({"paused": False})


@app.post("/api/toggle")
def api_toggle() -> JSONResponse:
    """Alterna pausa/continuar."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    return JSONResponse({"paused": _pipeline.toggle_paused()})


@app.post("/api/discover")
def api_discover() -> JSONResponse:
    """Fuerza una busqueda inmediata de la ESP32-CAM en la red."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    from src.web.red import wifi_ssid
    result = _pipeline.probe_now()
    result["wifi_ssid"] = wifi_ssid()
    return JSONResponse(result)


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
    ap.add_argument("--wifi-ssid", default="", help="SSID a mostrar en los avisos")
    ap.add_argument("--device-ip", action="append", default=[],
                    help="IP conocida de la ESP32-CAM (repetible)")
    ap.add_argument("--no-discover", action="store_true",
                    help="No buscar la ESP32-CAM en la red")
    args = ap.parse_args()

    if args.wifi_ssid:
        os.environ["WIFI_SSID"] = args.wifi_ssid

    _config = vars(args)
    _pipeline = InferencePipeline(
        port=args.port, threshold=args.threshold, model=args.model,
        detector=args.detector, manifest=args.manifest,
        preferred=args.preferred, wifi_url=args.wifi_url,
        discover=not args.no_discover, extra_hosts=args.device_ip,
    )
    _pipeline.start()

    from src.web.red import DEVICE_MDNS, wifi_ssid
    print("=" * 64)
    print(" Web local de inferencia facial")
    print(f"   UI      : http://{args.host}:{args.http_port}/")
    print(f"   Video   : http://{args.host}:{args.http_port}/video")
    print(f"   Estado  : http://{args.host}:{args.http_port}/api/status")
    print(f"   USB     : {args.port} | umbral: {args.threshold} | fuente: {args.preferred}")
    print(f"   Wi-Fi   : SSID '{wifi_ssid()}' | buscando {DEVICE_MDNS} ...")
    print("=" * 64)

    import uvicorn
    try:
        uvicorn.run(app, host=args.host, port=args.http_port, log_level="warning")
    finally:
        _pipeline.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())