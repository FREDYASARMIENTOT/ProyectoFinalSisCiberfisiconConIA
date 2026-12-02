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
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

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
  html, body { height: 100%; }
  body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif;
         background: #0f1115; color: #e6e8eb; overflow: hidden; }
  header { padding: 7px 14px; border-bottom: 1px solid #22262e; display: flex;
           align-items: center; gap: 10px; flex-wrap: wrap; }
  h1 { font-size: 14px; margin: 0; font-weight: 600; }
  .pill { font-size: 11.5px; padding: 2px 9px; border-radius: 999px;
          background: #1b1f27; border: 1px solid #2a2f3a; white-space: nowrap; }
  .pill.ok { background: #10331c; border-color: #1f6b38; color: #7ee2a8; }
  .pill.bad { background: #3a1418; border-color: #7a2430; color: #ff9aa6; }

  /* --- BARRA DE CONTROLES: UNA SOLA FILA HORIZONTAL, COMPACTA --- */
  .controls { display: flex; align-items: center; gap: 7px; flex-wrap: nowrap;
              overflow-x: auto; padding: 6px 14px; border-bottom: 1px solid #22262e;
              background: #12151b; }
  button.ctl { font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer;
               padding: 5px 11px; border-radius: 7px; border: 1px solid #2f3743;
               background: #1c2230; color: #e6e8eb; transition: filter .15s;
               white-space: nowrap; line-height: 1.35; flex: 0 0 auto; }
  button.ctl:hover { filter: brightness(1.25); }
  button.ctl:active { transform: translateY(1px); }
  button.ctl:disabled { opacity: .5; cursor: not-allowed; }
  button.ctl.pause { background: #3a2a12; border-color: #7a5a1e; color: #ffd88a; }
  button.ctl.resume { background: #10331c; border-color: #1f6b38; color: #7ee2a8; }
  button.ctl.src.on { background: #1f4d33; border-color: #2f8a55; color: #a8f0c6; }
  button.ctl.src.on.usbmode { background: #2b3d5c; border-color: #3d6fa8; color: #a8cdf0; }
  button.ctl.ledon  { background: #3a3012; border-color: #8a741e; color: #ffe08a; }
  button.ctl.ledoff { background: #23262e; border-color: #3a4150; color: #aab3c0; }
  .ctlhint { font-size: 11.5px; color: #8b94a3; white-space: nowrap;
             overflow: hidden; text-overflow: ellipsis; }

  /* --- BOTONES DE ALTERNANCIA (TOGGLE) --- */
  button.tgl { font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer;
               padding: 5px 12px; border-radius: 7px; line-height: 1.35;
               white-space: nowrap; flex: 0 0 auto; display: inline-flex;
               align-items: center; gap: 6px; transition: filter .15s;
               background: #14402a; border: 1px solid #2f8a55; color: #a8f0c6; }
  button.tgl .tglicon { font-size: 13px; line-height: 1; }
  button.tgl:hover { filter: brightness(1.22); }
  button.tgl:active { transform: translateY(1px); }
  button.tgl:disabled { opacity: .5; cursor: not-allowed; }
  /* Estado APAGADO */
  button.tgl.off { background: #23262e; border-color: #4a5260; color: #98a2b0; }
  /* Separador dentro de la barra de controles */
  .sep { width: 1px; height: 22px; background: #2f3743; flex: 0 0 auto;
         margin: 0 2px; }

  /* --- DOS COLUMNAS: VIDEO IZQUIERDA, INFO DERECHA --- */
  main { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(330px, 1fr);
         gap: 12px; padding: 12px 14px; height: calc(100vh - 92px);
         align-items: start; overflow: hidden; }
  @media (max-width: 1080px) {
    body { overflow: auto; }
    main { grid-template-columns: 1fr; height: auto; overflow: visible; }
  }
  .video-col { display: flex; flex-direction: column; gap: 9px;
               min-width: 0; height: 100%; }
  .video-wrap { background: #000; border: 1px solid #22262e; border-radius: 10px;
                overflow: hidden; position: relative; flex: 1 1 auto;
                min-height: 0; display: flex; align-items: center;
                justify-content: center; }
  img#video { display: block; max-width: 100%; max-height: 100%;
              width: auto; height: auto; object-fit: contain; }
  .info-col { display: flex; flex-direction: column; gap: 9px;
              height: 100%; overflow-y: auto; min-width: 0;
              padding-right: 3px; }
  .card { background: #151922; border: 1px solid #22262e; border-radius: 10px;
          padding: 10px 13px; }
  .card h2 { font-size: 11px; margin: 0 0 7px; color: #9aa4b2;
             text-transform: uppercase; letter-spacing: .04em; }
  .row { display: flex; justify-content: space-between; gap: 8px; padding: 3px 0;
         font-size: 13px; border-bottom: 1px dashed #22262e; }
  .row:last-child { border-bottom: 0; }
  .k { color: #9aa4b2; }
  .v { font-variant-numeric: tabular-nums; font-weight: 600; text-align: right;
       word-break: break-word; }
  .green { color: #6ee7a0; } .red { color: #ff8a95; } .amber { color: #ffcf6e; }
  ul#events { list-style: none; margin: 0; padding: 0; font-size: 11.5px;
              max-height: 190px; overflow: auto; }
  ul#events li { padding: 3px 0; border-bottom: 1px dashed #22262e; color: #c3cad6; }
  .muted { color: #6b7480; font-size: 11.5px; }
  code { background: #0c0f14; padding: 1px 5px; border-radius: 4px; font-size: 11.5px; }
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
  /* --- Panel de conexion --- */
  .netbar { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 12px; margin: 14px 18px 0; padding: 14px 16px;
            background: #151922; border: 1px solid #22262e; border-radius: 10px; }
  .netlabel { font-size: 11px; text-transform: uppercase; letter-spacing: .05em;
              color: #8b94a3; margin-bottom: 6px; }
  .netval { font-size: 15px; font-weight: 700; color: #e6e8eb; word-break: break-word; }
  .netval.ok { color: #6ee7a0; } .netval.bad { color: #ff8a95; }
  .netval.warn { color: #ffcf6e; }
  .netmeta { font-size: 11.5px; color: #8b94a3; margin-top: 3px; line-height: 1.45; }
  .netbtns { display: flex; gap: 8px; flex-wrap: wrap; }
  button.ctl.src { padding: 7px 13px; font-size: 13px; }
  button.ctl.src.on { background: #1f4d33; border-color: #2f8a55; color: #a8f0c6; }
  button.ctl.src.on.usbmode { background: #2b3d5c; border-color: #3d6fa8; color: #a8cdf0; }
  .netalert { display: none; margin: 12px 18px 0; padding: 12px 15px; border-radius: 9px;
              font-size: 13.5px; line-height: 1.55; }
  .netalert.show { display: block; }
  .netalert.info { background: #14283a; border: 1px solid #2c5f8a; color: #b9dcff; }
  .netalert.warn { background: #3a2a12; border: 1px solid #a8791e; color: #ffd88a; }
  .netalert.bad  { background: #3a1418; border: 1px solid #7a2430; color: #ff9aa6; }
  /* --- Medidor de bateria --- */
  .batwrap { display: flex; align-items: center; gap: 9px; }
  .batpct { font-size: 17px; font-weight: 700; font-variant-numeric: tabular-nums; }
  /* --- Aviso de datos no actualizados --- */
  .stalebox { display: none; margin: 14px 18px 0; padding: 15px 18px; border-radius: 10px;
              gap: 14px; align-items: flex-start;
              background: #3a2410; border: 2px solid #d98a2b; }
  .stalebox.show { display: flex; animation: pulse 2s ease-in-out infinite; }
  .staleicon { font-size: 27px; line-height: 1; }
  .stalebody { flex: 1; }
  .staletitle { font-size: 17px; font-weight: 700; color: #ffbe6e; margin-bottom: 5px; }
  .staletext { font-size: 13.5px; color: #f5e0c8; line-height: 1.55; }
  .staleactions { margin-top: 11px; }
  /* --- Aviso de Wi-Fi logrado --- */
  .wifiwin { display: none; margin: 14px 18px 0; padding: 15px 18px; border-radius: 10px;
             gap: 14px; align-items: center;
             background: #0f3a24; border: 2px solid #27a35f; }
  .wifiwin.show { display: flex; }
  .wifiwinicon { font-size: 30px; line-height: 1; }
  .wifiwinTitle { font-size: 17px; font-weight: 700; color: #7ee2a8; margin-bottom: 4px; }
  .wifiwinText { font-size: 13.5px; color: #cfe9d9; }
  /* --- LED --- */
  .ledrow { display: flex; align-items: center; gap: 9px; }
  .leddot { width: 18px; height: 18px; border-radius: 50%;
            background: #2a2f3a; border: 2px solid #3a4150;
            box-shadow: none; transition: all .18s; }
  .leddot.on { background: #ffd54a; border-color: #ffe89a;
               box-shadow: 0 0 13px 3px rgba(255,213,74,.7); }
  .ledstate { font-size: 15px; font-weight: 700; }
  button.ctl.ledon  { background: #3a3012; border-color: #8a741e; color: #ffe08a; }
  button.ctl.ledoff { background: #23262e; border-color: #3a4150; color: #aab3c0; }

  /* ---- Panel de estado en reposo (SDD-P5.4) ---- */
  .idlepanel { margin: 10px 14px 4px; padding: 10px 12px;
               background: #171a21; border: 1px solid #262b36;
               border-radius: 10px; }
  .idlerow { display: flex; align-items: center; gap: 10px;
             flex-wrap: wrap; margin-bottom: 8px; }
  .idlebadge { font-size: 13px; font-weight: 800; letter-spacing: .06em;
               padding: 3px 10px; border-radius: 999px;
               background: #1f2a3a; color: #8fb8e8;
               border: 1px solid #2f4a6e; }
  .idlebadge.run { background: #14261a; color: #7ee2a0; border-color: #2f6e45; }
  .idlebadge.err { background: #2a1618; color: #ff9aa4; border-color: #6e2f36; }
  .idlehint { font-size: 12.5px; color: #9aa4b2; }
  .idlegrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(158px, 1fr));
              gap: 4px 14px; font-size: 12.5px; }
  .idlek { color: #7c8697; }
  .idlev { color: #d7dee8; font-weight: 600; }
  .idlev.ok   { color: #7ee2a0; }
  .idlev.warn { color: #ffcf6e; }
  .idlev.bad  { color: #ff8a95; }
</style>
</head>
<body>
<header>
  <h1>Inferencia facial ESP32-CAM</h1>
  <span id="pillSource" class="pill">fuente: —</span>
  <span id="pillVerdict" class="pill">—</span>
  <span id="pillLat" class="pill">latencia: —</span>
  <span id="pillHeap" class="pill">ESP32: —</span>
</header>

<!-- ===================================================================
     PANEL DE ESTADO EN ESPERA (SDD-P5.4)
     Abrir esta pagina NO inicia nada: ni inferencia, ni entrenamiento,
     ni video, ni camara, ni iluminacion. Este panel lo deja claro y
     muestra el estado real en lugar de suponerlo.
     =================================================================== -->
<div id="idlePanel" class="idlepanel">
  <div class="idlerow">
    <span class="idlebadge" id="idleBadge">EN ESPERA</span>
    <span class="idlehint" id="idleHint">
      Ningun proceso activo. Elige un modo abajo para comenzar.
    </span>
  </div>
  <div class="idlegrid">
    <span class="idlek">Servidor web</span><span class="idlev" id="stServidor">—</span>
    <span class="idlek">Conexion USB</span><span class="idlev" id="stUsb">—</span>
    <span class="idlek">Camara</span><span class="idlev" id="stCamara">INACTIVA</span>
    <span class="idlek">Vista previa</span><span class="idlev" id="stVideo">OFF</span>
    <span class="idlek">Inferencia facial</span><span class="idlev" id="stMdFacialInf">INACTIVA</span>
    <span class="idlek">Entrenamiento facial</span><span class="idlev" id="stMdFacialTra">INACTIVO</span>
    <span class="idlek">Inferencia emocional</span><span class="idlev" id="stMdEmoInf">INACTIVA</span>
    <span class="idlek">Entrenamiento emocional</span><span class="idlev" id="stMdEmoTra">INACTIVO</span>
    <span class="idlek">Flash blanco</span><span class="idlev" id="stFlashOrden">ORDEN OFF</span>
    <span class="idlek">Flash fisico</span><span class="idlev warn" id="stFlashFisico">NO VERIFICADO</span>
    <span class="idlek">LED rojo</span><span class="idlev" id="stLedRojo">NO IDENTIFICADO</span>
    <span class="idlek">Refresco de camara</span><span class="idlev" id="stRefresco">OFF</span>
    <span class="idlek">Bitacora local</span><span class="idlev ok" id="stBitacora">—</span>
  </div>
</div>

<!-- MODOS MUTUAMENTE EXCLUYENTES + CONTROLES -->
<div class="controls">
  <span class="ctlhint" style="font-weight:600;color:#9aa4b2">MODO:</span>
  <button id="mdFacialInf" class="tgl off" onclick="setModo('INFERENCIA_FACIAL')">
    <span class="tglicon">◉</span>Inferencia facial
  </button>
  <button id="mdFacialTra" class="tgl off" onclick="setModo('ENTRENAMIENTO_FACIAL')">
    <span class="tglicon">✎</span>Entrenamiento facial
  </button>
  <button id="mdEmoInf" class="tgl off" onclick="setModo('INFERENCIA_EMOCIONAL')">
    <span class="tglicon">☺</span>Inferencia emocional
  </button>
  <button id="mdEmoTra" class="tgl off" onclick="setModo('ENTRENAMIENTO_EMOCIONAL')">
    <span class="tglicon">✍</span>Entrenamiento emocional
  </button>
  <span class="sep"></span>
  <button id="tgVideo" class="tgl off" onclick="toggleVideo()" aria-pressed="false">
    <span class="tglicon">■</span><span id="tgVideoTxt">Fotogramas: DETENIDOS</span>
  </button>
  <button id="tgConex" class="tgl" onclick="toggleConexion()" aria-pressed="false">
    <span class="tglicon">⇄</span><span id="tgConexTxt">Conexión: USB</span>
  </button>
  <button id="tgLed" class="tgl off" onclick="toggleLed()" aria-pressed="false">
    <span class="tglicon">●</span><span id="tgLedTxt">LED: APAGADO</span>
  </button>
  <!-- Accion directa e inequivoca: envia led=0 SIEMPRE, sin depender del
       estado mostrado. Es la via segura para apagar el flash blanco GPIO4. -->
  <button class="ctl" onclick="apagarFlash()" id="btnApagarFlash"
          title="Envia led=0 a la placa (GPIO4)" style="border-color:#c0392b">
    ⏻ APAGAR FLASH
  </button>
  <button id="tgRefresh" class="tgl off" onclick="cicloRefresh()" aria-pressed="false">
    <span class="tglicon">⟳</span><span id="tgRefreshTxt">Refresco web: OFF</span>
  </button>
  <button id="btnRetry" class="ctl resume" onclick="retryNow()"
          style="display:none">Reintentar</button>
  <button class="ctl" onclick="refreshNet()">Re‑escanear red</button>
  <button class="ctl" onclick="reiniciarEsp32()" id="btnReboot">Reiniciar ESP32</button>
  <span class="ctlhint" id="ctlHint">Listo</span>
</div>

<div id="staleBox" class="stalebox">
  <div class="staleicon">⚠</div>
  <div class="stalebody">
    <div class="staletitle">Datos NO actualizados — la inferencia está detenida</div>
    <div class="staletext" id="staleText">—</div>
    <div class="staleactions">
      <button class="ctl resume" onclick="reactivarTodo()">Reactivar refresco y arrancar inferencia</button>
    </div>
  </div>
</div>

<div id="netAlert" class="netalert"></div>

<main>
  <!-- COLUMNA IZQUIERDA: SOLO EL VIDEO -->
  <div class="video-col">
    <div class="video-wrap"><img id="video" alt="vista previa detenida (SDD-P5.4)"></div>
    <div class="muted">
      Recuadro <b class="red">rojo</b> = sin inferencia ·
      <b class="green">verde</b> = inferencia confirmada · umbral <span id="thr">—</span>
    </div>
  </div>

  <!-- COLUMNA DERECHA: TODA LA INFORMACION -->
  <aside class="info-col">
    <div class="card">
      <h2>Conexión</h2>
      <div class="row"><span class="k">Portátil (Wi‑Fi)</span><span class="v" id="lapSsid">—</span></div>
      <div class="row"><span class="k">ESP32‑CAM</span><span class="v" id="espSsid">—</span></div>
      <div class="row"><span class="k">Fuente activa</span><span class="v" id="activeSrc">—</span></div>
      <div class="row"><span class="k">Alimentación</span><span class="v" id="powerSrc">—</span></div>
      <div class="row"><span class="k">LED</span>
        <span class="v"><span class="leddot" id="ledDot"></span>
        <span id="ledState">—</span></span></div>
      <div class="row"><span class="k">Refresco</span><span class="v" id="refreshMeta">—</span></div>
      <div class="muted" id="activeMeta" style="margin-top:6px">—</div>
      <div class="muted" id="netHint" style="margin-top:4px">—</div>
    </div>

    <div class="card">
      <h2>Estado de inferencia</h2>
      <div class="row"><span class="k">Ejecutando</span><span class="v" id="running">—</span></div>
      <div class="row"><span class="k">Inferencia</span><span class="v" id="pausado">—</span></div>
      <div class="row"><span class="k">Identidad</span><span class="v" id="identity">—</span></div>
      <div class="row"><span class="k">Rostro</span><span class="v" id="face">—</span></div>
      <div class="row"><span class="k">Distancia</span><span class="v" id="distance">—</span></div>
      <div class="row"><span class="k">Margen</span><span class="v" id="margin">—</span></div>
      <div class="row"><span class="k">Veredicto</span><span class="v" id="verdict">—</span></div>
      <div class="row"><span class="k">Latencia</span><span class="v" id="latmean">—</span></div>
      <div class="row"><span class="k">Frames</span><span class="v" id="frames">—</span></div>
      <div class="row"><span class="k">Fuente</span><span class="v" id="source">—</span></div>
    </div>

    <div class="card">
      <h2>Sesión de conexión</h2>
      <div class="row"><span class="k">Fuente</span><span class="v" id="sesSrc">—</span></div>
      <div class="row"><span class="k">Inicio</span><span class="v" id="sesStart">—</span></div>
      <div class="row"><span class="k">Duración</span><span class="v" id="sesDur">—</span></div>
      <div class="row"><span class="k">Frames</span><span class="v" id="sesFrames">—</span></div>
      <div class="row"><span class="k">IP / RSSI</span><span class="v" id="sesIp">—</span></div>
    </div>

    <div class="card">
      <h2>Batería y autonomía</h2>
      <div class="batwrap">
        <svg id="batIcon" width="46" height="22" viewBox="0 0 46 22" aria-label="bateria">
          <rect x="1" y="3" width="38" height="16" rx="3" fill="none"
                stroke="#8b94a3" stroke-width="2"/>
          <rect x="40" y="8" width="4" height="6" rx="1" fill="#8b94a3"/>
          <rect id="batFill" x="4" y="6" width="0" height="10" rx="1.5" fill="#6ee7a0"/>
        </svg>
        <span class="batpct" id="batPct">—</span>
        <span class="muted" id="batMeta">—</span>
      </div>
      <div class="row" style="margin-top:6px"><span class="k">Consumo</span><span class="v" id="autMa">—</span></div>
      <div class="row"><span class="k">Wi‑Fi + cámara</span><span class="v" id="autWifi">—</span></div>
      <div class="row"><span class="k">+ LED</span><span class="v" id="autLed">—</span></div>
      <p class="muted" style="margin:7px 0 0" id="autNote">—</p>
    </div>

    <div class="card">
      <h2>Recursos ESP32</h2>
      <div class="row"><span class="k">Heap libre</span><span class="v" id="resHeap">—</span></div>
      <div class="row"><span class="k">Uso</span><span class="v" id="resUse">—</span></div>
      <div class="row"><span class="k">Estado</span><span class="v" id="resState">—</span></div>
      <p class="muted" style="margin:7px 0 0" id="resNote">—</p>
    </div>

    <div class="card">
      <h2>Entrenamiento de emociones</h2>
      <p class="muted" style="margin:0 0 8px">
        Captura tu rostro con cada emoción. Mínimo 20 fotos por emoción.
        Se guardan en <code>Fotografias/emociones/</code> (no toca el dataset facial).
      </p>
      <div id="emoFilas"></div>
      <div class="row" style="margin-top:6px">
        <span class="k">Progreso</span><span class="v" id="emoProg">—</span>
      </div>
      <div class="netbtns" style="margin-top:8px">
        <button class="ctl resume" id="btnEntrenar" onclick="entrenarEmociones()">
          Entrenar emociones
        </button>
        <button class="ctl" id="btnRecargar" onclick="recargarEmociones()">
          Recargar modelo
        </button>
      </div>
      <p class="muted" style="margin:7px 0 0" id="emoMsg">—</p>
    </div>

    <div class="card">
      <h2>Eventos</h2>
      <ul id="events"></ul>
    </div>
    <p class="muted" id="lastError"></p>
  </aside>
</main>

<script>
async function reiniciarEsp32() {
  const btn = document.getElementById('btnReboot');
  if (!confirm('¿Reiniciar la ESP32-CAM?\\n\\n' +
      'No borra el firmware ni la configuración: solo reinicia el programa. ' +
      'La conexión se cortará unos segundos.')) return;
  btn.disabled = true;
  btn.textContent = 'Reiniciando…';
  try {
    const r = await fetch('/api/reboot', {method: 'POST'});
    const j = await r.json();
    document.getElementById('resNote').textContent = j.detail || 'reinicio enviado';
  } catch (e) {
    document.getElementById('resNote').textContent =
      'reinicio enviado (la placa cortó la conexión al reiniciar)';
  } finally {
    setTimeout(() => {
      btn.disabled = false;
      btn.textContent = 'Reiniciar ESP32';
      const v = document.getElementById('video');
      if (v) v.src = '/video?t=' + Date.now();
    }, 12000);
  }
}

async function refreshResources() {
  try {
    const r = await fetch('/api/resources', {cache: 'no-store'});
    const j = await r.json();
    const set = (id, txt, cls) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = txt;
      el.className = 'v' + (cls ? ' ' + cls : '');
    };
    if (j.heap_free != null) {
      set('resHeap', (j.heap_free / 1024).toFixed(1) + ' KB',
          j.level === 'ok' ? 'green' : (j.level === 'ajustado' ? 'amber' : 'red'));
      const pct = Math.round((1 - j.heap_free / 327680) * 100);
      set('resUse', pct + ' %');
      set('resState', j.level === 'ok' ? 'normal'
        : (j.level === 'ajustado' ? 'ajustado' : 'CRÍTICO'),
        j.level === 'ok' ? 'green' : (j.level === 'ajustado' ? 'amber' : 'red'));
      document.getElementById('pillHeap').textContent =
        'ESP32: ' + (j.heap_free / 1024).toFixed(0) + ' KB';
      document.getElementById('pillHeap').className =
        'pill ' + (j.level === 'ok' ? 'ok' : 'bad');
      let note = j.detail || '';
      if (j.level === 'critico') {
        note += ' — Pulsa "Reiniciar ESP32" para recuperarla.';
      }
      document.getElementById('resNote').textContent = note;
    } else {
      set('resHeap', '—'); set('resUse', '—');
      set('resState', j.level === 'sin_respuesta' ? 'sin respuesta' : '—', 'amber');
      document.getElementById('pillHeap').textContent = 'ESP32: —';
      document.getElementById('pillHeap').className = 'pill bad';
      document.getElementById('resNote').textContent = j.detail || '—';
    }
  } catch (e) { /* silencioso: no ensuciar la consola */ }
}

async function retryNow() {
  const btn = document.getElementById('btnRetry');
  btn.disabled = true;
  btn.textContent = 'Reintentando…';
  try {
    await fetch('/api/retry', {method: 'POST'});
    setTimeout(() => {
      const img = document.getElementById('video');
      img.src = '/video?t=' + Date.now();
    }, 800);
  } catch (e) { /* el siguiente tick lo refleja */ }
  setTimeout(() => { btn.disabled = false; btn.textContent = 'Reintentar conexión'; }, 2500);
}

// Mantiene el estado de inferencia sincronizado con el modo activo.
function applyPausedUI(paused) {
  if (_modoActivo === 'INFERENCIA_FACIAL') {
    const b = document.getElementById('ctlHint');
    if (b && paused) b.textContent = 'Inferencia facial en pausa (modo activo)';
  }
}

async function setSource(mode) {
  if (_netBusy) return;
  _netBusy = true;
  const hint = document.getElementById('netHint');
  hint.textContent = 'Conmutando a ' + mode + '…';
  try {
    const r = await fetch('/api/source', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({mode: mode})
    });
    const j = await r.json();
    hint.textContent = j.ok ? ('Modo: ' + j.mode) : ('Error: ' + (j.error || '?'));
    // El video cambia de fuente: recargar el stream para engancharlo de nuevo.
    setTimeout(() => {
      const img = document.getElementById('video');
      img.src = '/video?t=' + Date.now();
    }, 1200);
  } catch (e) {
    hint.textContent = 'No se pudo conmutar.';
  } finally {
    _netBusy = false;
    setTimeout(refreshNet, 600);
  }
}

async function refreshNet() {
  if (window.__netBusy) return;
  window.__netBusy = true;
  try {
    const ctrl = new AbortController();
    const to = setTimeout(() => ctrl.abort(), 25000);
    let n;
    try {
      const r = await fetch('/api/network', {cache: 'no-store', signal: ctrl.signal});
      if (!r.ok) throw new Error('HTTP ' + r.status);
      n = await r.json();
    } finally {
      clearTimeout(to);
    }
    renderNet(n);
    document.getElementById('netHint').textContent = 'Actualizado';
  } catch (e) {
    // Silencioso: sin errores en consola.
    const h = document.getElementById('netHint');
    if (h) h.textContent = 'Sin respuesta de red (reintentando)';
  } finally {
    window.__netBusy = false;
  }
}

function renderNet(n) {
  const setTxt = (id, txt, cls) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = txt;
    el.className = 'v' + (cls ? ' ' + cls : '');
  };

  // Portatil
  const lap = n.laptop_wifi || {};
  setTxt('lapSsid', (lap.ssid || '(sin Wi-Fi)') +
         (lap.connected ? ' · ' + (lap.band || '') + ' ' + (lap.signal || '') : ''),
         lap.connected ? 'green' : 'red');

  // ESP32
  const esp = n.esp32_wifi || {};
  const wifiOk = n.wifi && n.wifi.tcp80;
  const bits = [];
  if (esp.ssid) bits.push(esp.ssid);
  if (esp.ip) bits.push(esp.ip);
  if (esp.rssi != null) bits.push(esp.rssi + ' dBm');
  if (esp.firmware) bits.push(esp.firmware);
  setTxt('espSsid', bits.length ? bits.join(' · ') : 'no detectada',
         wifiOk ? 'green' : (esp.ip ? 'amber' : 'red'));

  // Fuente activa
  const usb = n.usb || {};
  const usbOk = usb.enumerated && usb.responsive;
  setTxt('activeSrc', (n.active_source || n.recommended || 'none').toUpperCase(),
         (usbOk || wifiOk) ? 'green' : 'red');

  // Alimentacion y LED
  const power = n.power || {};
  setTxt('powerSrc', power.usb ? 'USB (cable)' : 'batería', 'green');
  const ledEl = document.getElementById('ledDot');
  if (ledEl && !_ledBusy) {
    ledEl.className = 'leddot' + (n.led === true ? ' on' : '');
    setTxt('ledState', n.led === true ? 'Encendido'
      : (n.led === false ? 'Apagado' : 'sin datos'),
      n.led === true ? 'amber' : '');
  }

  // Aviso accionable
  const box = document.getElementById('netAlert');
  let msg = '', cls = 'info';
  if (usbOk && wifiOk) {
    msg = 'USB y Wi‑Fi disponibles. <b>USB tiene prioridad.</b> Puedes ' +
          'desconectar el cable: el Wi‑Fi tomaría el relevo.';
  } else if (usbOk && !wifiOk) {
    msg = 'Solo <b>cable USB</b> operativo. No desconectes el cable: el ' +
          'Wi‑Fi de la ESP32 no responde.';
    cls = 'warn';
  } else if (!usbOk && wifiOk) {
    msg = 'Datos por <b>Wi‑Fi</b>. Conecta el cable USB para volver a USB.';
  } else {
    msg = 'Sin conexión. Conecta la ESP32‑CAM (red <b>' +
          (n.target_ssid || '—') + '</b>) o el cable USB.';
    cls = 'bad';
  }
  box.className = 'netalert show ' + cls;
  box.innerHTML = msg;

  // Marcar el boton de modo activo
  const pref = (window.__pref || 'auto');
  for (const [id, mode] of [['btnAuto','auto'],['btnUsb','usb'],['btnWifi','wifi']]) {
    const b = document.getElementById(id);
    if (!b) continue;
    b.className = 'ctl src' + (pref === mode ? ' on' + (mode === 'usb' ? ' usbmode' : '') : '');
  }
}

async function refreshSource() {
  try {
    const r = await fetch('/api/source', {cache: 'no-store'});
    const j = await r.json();
    window.__pref = j.preferred || 'auto';
    // CORRECCION 2026-11-14 (demo): recordar si el servidor fue arrancado con
    // una fuente FIJA (usb|wifi). Si lo fue, el auto-refresco no debe
    // revertirla a 'auto': hacerlo reactivaba la via USB y con ella los
    // pulsos de reset DTR/RTS y el reencendido del LED.
    window.__prefFija = (j.preferred === 'usb' || j.preferred === 'wifi');
    const m = document.getElementById('activeMeta');
    if (m && j.active) {
      m.textContent = m.textContent;  // se rellena en renderNet
    }
  } catch (e) { /* silencioso */ }
}

// ---------- BATERIA ----------
function renderBattery(bat, power) {
  const fill = document.getElementById('batFill');
  const pct = document.getElementById('batPct');
  const meta = document.getElementById('batMeta');
  if (!bat || bat.available !== true) {
    // Sin sensor: NO se inventa un nivel.
    fill.setAttribute('width', '0');
    fill.setAttribute('fill', '#8b94a3');
    pct.textContent = 'n/d';
    pct.style.color = '#8b94a3';
    meta.textContent = bat
      ? 'Sin sensor de batería (' + (bat.adc_raw ?? '?') + ' raw). ' +
        'La placa se alimenta por USB.'
      : 'Sin datos de batería.';
    return;
  }
  const p = Math.max(0, Math.min(100, bat.percent | 0));
  fill.setAttribute('width', String(Math.round(p * 0.32)));  // 32px de 100%
  const color = p > 50 ? '#6ee7a0' : (p > 20 ? '#ffcf6e' : '#ff8a95');
  fill.setAttribute('fill', color);
  pct.textContent = p + '%';
  pct.style.color = color;
  meta.textContent = (bat.volts != null ? bat.volts.toFixed(2) + ' V' : '') +
    ' · ADC ' + bat.adc_raw;
}

// ---------- AUTO-REFRESCO ----------
let _refreshTimer = null;
let _refreshSecs = 0;
let _staleReason = '';

function setRefresh(secs) {
  _refreshSecs = secs;
  // Sincronizar el indice del ciclo con el valor aplicado.
  const idx = _refCiclo.indexOf(secs);
  if (idx >= 0) _refIdx = idx;
  if (_refreshTimer) { clearInterval(_refreshTimer); _refreshTimer = null; }
  pintarToggle('tgRefresh', 'tgRefreshTxt', secs > 0,
               'Refresco web: ' + (secs / 60) + ' min', 'Refresco web: OFF');
  const meta = document.getElementById('refreshMeta');
  if (secs > 0) {
    if (meta) meta.textContent = 'Cada ' + (secs / 60) + ' min';
    _refreshTimer = setInterval(autoRefreshTick, secs * 1000);
  } else {
    if (meta) meta.textContent = 'Desactivado';
    hideStale();
  }
}

async function autoRefreshTick() {
  // 1) Pausar la inferencia (el video sigue).
  try { await fetch('/api/pause', {method: 'POST'}); } catch (e) {}
  // CORRECCION 2026-11-14 (demo): ANTES se forzaba aqui {mode:'auto'}. Eso
  // revertia el --preferred wifi fijado al arrancar el servidor y devolvia la
  // seleccion a USB (COM11 esta enumerado), lo que reactivaba los pulsos de
  // reset por DTR/RTS y reencendia el LED sin que el usuario lo pidiera.
  // Ahora solo se conmuta si el servidor NO fue arrancado con fuente fija.
  if (!window.__prefFija) {
    try { await fetch('/api/source', {method:'POST',
          headers:{'Content-Type':'application/json'},
          body: JSON.stringify({mode:'auto'})}); } catch (e) {}
  }
  // 2) Marcar como NO actualizada y avisar.
  showStale('Refresco automático de ' + (_refreshSecs/60) + ' min: ' +
    'la inferencia se detuvo y los datos mostrados pueden no ser actuales. ' +
    'Pulsa Reactivar para reanudar.');
}

function showStale(msg) {
  _staleReason = msg;
  const box = document.getElementById('staleBox');
  document.getElementById('staleText').textContent = msg;
  box.className = 'stalebox show';
  // Atenuar el video para que se vea que NO es actual.
  const v = document.getElementById('video');
  if (v) v.style.filter = 'grayscale(0.75) brightness(0.6)';
}

function hideStale() {
  _staleReason = '';
  document.getElementById('staleBox').className = 'stalebox';
  const v = document.getElementById('video');
  if (v) v.style.filter = '';
}

async function reactivarTodo() {
  // CORRECCION 2026-11-14 (demo): no forzar 'auto' si la fuente es fija.
  if (!window.__prefFija) {
    try {
      await fetch('/api/source', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({mode:'auto'})});
    } catch (e) {}
  }
  try {
    await fetch('/api/resume', {method: 'POST'});
    await fetch('/api/retry', {method: 'POST'});
  } catch (e) {}
  hideStale();
  const v = document.getElementById('video');
  if (v) v.src = '/video?t=' + Date.now();
  tick();
}

// ---------- LED ----------
let _ledBusy = false;
// Marca de tiempo de la ultima orden de LED: refreshLed la respeta 20 s para
// no pisar el resultado con una lectura lenta (15 s) del HTTPD mono-tarea.
let _ledOrdenTs = 0;

function renderLed(state) {
  // Sincroniza el toggle y el indicador del panel con el estado REAL.
  // CORRECCION 2026-11-14: si la placa no informa (null/undefined) NO se
  // afirma "apagado": se muestra NO VERIFICADO. Antes, un null se pintaba
  // como apagado, lo que ocultaba fallos de comunicacion.
  const conocido = (state === true || state === false);
  _ledOn = (state === true);
  if (!conocido) {
    marcarLedNoVerificado('La placa no informa del estado del flash.');
    return;
  }
  pintarToggle('tgLed', 'tgLedTxt', _ledOn, 'LED: ENCENDIDO', 'LED: APAGADO');
  const dot = document.getElementById('ledDot');
  if (dot) dot.className = 'leddot' + (_ledOn ? ' on' : '');
  const txt = document.getElementById('ledState');
  if (txt) {
    txt.textContent = _ledOn ? 'Encendido' : 'Apagado';
    txt.className = 'v ' + (_ledOn ? 'amber' : '');
  }
}

async function refreshLed() {
  // CORRECCION 2026-11-14 (v2): este refresco NO debe pisar lo que el usuario
  // acaba de ordenar. Si una operacion esta en curso o se acaba de completar,
  // se respeta el resultado de la orden y no se sobrescribe con una lectura
  // que puede llegar con 15 s de retraso (el HTTPD de la placa es mono-tarea).
  if (_ledBusy) return;
  if (Date.now() - _ledOrdenTs < 20000) return;   // 20 s de gracia
  try {
    const r = await fetch('/api/led', {cache: 'no-store'});
    const j = await r.json();
    if (j.led !== null && j.led !== undefined) renderLed(j.led);
    else marcarLedNoVerificado(j.detail || 'la placa no informa del flash.');
  } catch (e) { /* silencioso: sin datos no se afirma nada */ }
}

// ==================== CONTROLES TOGGLE ====================
// Un mismo boton alterna entre dos estados y SIEMPRE dice cual esta activo.

function pintarToggle(id, textoId, activo, textoOn, textoOff) {
  const b = document.getElementById(id);
  const t = document.getElementById(textoId);
  if (!b || !t) return;
  b.className = 'tgl' + (activo ? '' : ' off');
  b.setAttribute('aria-pressed', activo ? 'true' : 'false');
  t.textContent = activo ? textoOn : textoOff;
}

// --- Captura de fotogramas (congela el video, no la inferencia) ---
// SDD-P5.4: arranca DETENIDO. Abrir la pagina no pide /video ni inicializa la
// camara. Solo se pide el stream cuando el usuario pulsa el boton.
let _videoOn = false;
async function toggleVideo() {
  _videoOn = !_videoOn;
  const img = document.getElementById('video');
  if (_videoOn) {
    // SDD-P5.4: pedir el video es una orden explicita del usuario. Aqui si
    // se arranca el pipeline (antes arrancaba solo al abrir la pagina).
    try { await fetch('/api/resume', {method: 'POST'}); } catch (e) {}
    img.src = '/video?t=' + Date.now();
  } else {
    img.removeAttribute('src');
  }
  pintarToggle('tgVideo', 'tgVideoTxt', _videoOn,
               'Fotogramas: EN VIVO', 'Fotogramas: DETENIDOS');
  refreshIdle();
}

// --- 4. Conexion: alterna USB <-> Wi-Fi ---
let _conexWifi = false;
async function toggleConexion() {
  const b = document.getElementById('tgConex');
  b.disabled = true;
  const destino = _conexWifi ? 'usb' : 'wifi';
  try {
    const r = await fetch('/api/source', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({mode: destino})
    });
    const j = await r.json();
    if (j.ok) {
      _conexWifi = !_conexWifi;
      pintarToggle('tgConex', 'tgConexTxt', _conexWifi,
                   'Conexión: Wi‑Fi', 'Conexión: USB');
      setTimeout(() => {
        const img = document.getElementById('video');
        if (_videoOn) img.src = '/video?t=' + Date.now();
      }, 1500);
    } else {
      document.getElementById('ctlHint').textContent = j.error || 'no se pudo conmutar';
    }
  } catch (e) {
    document.getElementById('ctlHint').textContent = 'Sin respuesta del servidor';
  } finally { b.disabled = false; }
}

// --- 5. LED (flash GPIO4) ---
let _ledOn = false;
// CORRECCION 2026-11-14 (v2): el boton APAGAR debe enviar SIEMPRE led=0.
//
// Defecto real detectado con comprobacion fisica del usuario: el portal
// mostraba "LED: ENCENDIDO" y al pulsar APAGAR la luz blanca seguia (o
// volvia) encendida, porque el clic podia enviar on=true.
//
// Causa: la orden se derivaba de `!_ledOn`, no de la etiqueta visible. Si
// `_ledOn` valia false mientras la etiqueta decia ENCENDIDO (p. ej. porque
// refreshLed aun no habia sincronizado, o porque la lectura de /api/led
// tardo 15 s y dejo el valor viejo), el primer clic ENCENDIA en vez de
// apagar. El usuario veia "APAGAR" y el sistema encendia.
//
// Solucion: la intencion se decide por lo que el boton MUESTRA. Si muestra
// ENCENDIDO -> se envia 0 (apagar). Si muestra APAGADO -> se envia 1.
// Asi el clic hace exactamente lo que el usuario espera, siempre.
function ledEstaMostrandoEncendido() {
  const t = document.getElementById('tgLedTxt');
  const txt = t ? (t.textContent || '') : '';
  // Se usa la ETIQUETA como fuente de verdad de la intencion del usuario.
  if (txt.indexOf('ENCENDIDO') >= 0) return true;
  if (txt.indexOf('APAGADO') >= 0) return false;
  // Sin etiqueta reconocible (NO VERIFICADO): se asume encendido, porque
  // la accion segura es APAGAR, nunca encender por accidente.
  return true;
}

async function toggleLed() {
  const b = document.getElementById('tgLed');
  if (b) b.disabled = true;
  _ledBusy = true;
  // Intencion segura: si el boton dice ENCENDIDO, se APAGA.
  const mostrarEncendido = ledEstaMostrandoEncendido();
  const orden = !mostrarEncendido;
  try {
    const r = await fetch('/api/led', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({on: orden})
    });
    const j = await r.json();
    if (j.ok) {
      // Solo se afirma el estado que el FIRMWARE confirmo en applied.led.
      _ledOn = (j.led === true);
      pintarToggle('tgLed', 'tgLedTxt', _ledOn,
                   'LED: ENCENDIDO', 'LED: APAGADO');
      document.getElementById('ctlHint').textContent = j.detail || '';
    } else {
      // Sin confirmacion: NO se afirma nada. El toggle pasa a NO VERIFICADO.
      marcarLedNoVerificado(j.detail || 'no se pudo cambiar el LED');
    }
  } catch (e) {
    marcarLedNoVerificado('Sin respuesta del servidor');
  } finally {
    // Marca temporal: evita que refreshLed pise este resultado durante 20 s.
    _ledOrdenTs = Date.now();
    _ledBusy = false;
    if (b) b.disabled = false;
  }
}

// Accion DIRECTA: apagar el flash GPIO4. Envia on=false SIEMPRE, sin mirar
// el estado mostrado. Es la via inequivoca para el caso "la luz blanca sigue
// encendida": no depende de ninguna sincronizacion previa.
async function apagarFlash() {
  const b = document.getElementById('btnApagarFlash');
  const tgl = document.getElementById('tgLed');
  if (b) b.disabled = true;
  if (tgl) tgl.disabled = true;
  _ledBusy = true;
  const h = document.getElementById('ctlHint');
  if (h) h.textContent = 'Enviando orden de APAGADO a la placa…';
  try {
    const r = await fetch('/api/led', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({on: false})       // SIEMPRE apagar
    });
    const j = await r.json();
    if (j.ok && j.led === false) {
      _ledOn = false;
      pintarToggle('tgLed', 'tgLedTxt', false, 'LED: ENCENDIDO', 'LED: APAGADO');
      const txt = document.getElementById('ledState');
      if (txt) { txt.textContent = 'Apagado'; txt.className = 'v'; }
      const dot = document.getElementById('ledDot');
      if (dot) dot.className = 'leddot';
      if (h) h.textContent = 'Flash APAGADO y confirmado por la placa. '
        + 'Si la luz blanca sigue encendida, es un problema físico de GPIO4 '
        + '(no de software).';
    } else {
      marcarLedNoVerificado(j.detail || 'la placa no confirmo el apagado');
    }
  } catch (e) {
    marcarLedNoVerificado('Sin respuesta del servidor');
  } finally {
    _ledOrdenTs = Date.now();
    _ledBusy = false;
    if (b) b.disabled = false;
    if (tgl) tgl.disabled = false;
  }
}

// Estado NO VERIFICADO: no se sabe si el flash esta encendido o apagado.
function marcarLedNoVerificado(motivo) {
  _ledOn = false;
  pintarToggle('tgLed', 'tgLedTxt', false, 'LED: ENCENDIDO', 'LED: APAGADO');
  const t = document.getElementById('tgLedTxt');
  if (t) t.textContent = 'LED: NO VERIFICADO';
  const dot = document.getElementById('ledDot');
  if (dot) dot.className = 'leddot';
  const st = document.getElementById('ledState');
  if (st) { st.textContent = 'no verificado'; st.className = 'v warn'; }
  const h = document.getElementById('ctlHint');
  if (h) h.textContent = motivo;
}

// --- 6. Refresco de la pagina: OFF -> 1 min -> 3 min -> OFF ---
const _refCiclo = [0, 60, 180];
let _refIdx = 0;
function cicloRefresh() {
  _refIdx = (_refIdx + 1) % _refCiclo.length;
  const secs = _refCiclo[_refIdx];
  setRefresh(secs);
}

async function refreshEmociones() {
  if (window.__emoBusy) return;
  window.__emoBusy = true;
  try {
    const r = await fetch('/api/emociones/resumen', {cache: 'no-store'});
    if (!r.ok) return;
    const j = await r.json();
    renderEmociones(j);
  } catch (e) { /* silencioso */ }
  finally { window.__emoBusy = false; }
}

function renderEmociones(j) {
  const cont = document.getElementById('emoFilas');
  if (cont) {
    const c = j.por_emocion || {};
    const inst = j.instrucciones || {};
    let html = '';
    for (const e of ['triste', 'alegre', 'sorprendido']) {
      const n = c[e] || 0;
      const ok = n >= (j.minimo_recomendado || 20);
      html += '<div class="row" title="' + (inst[e] || '') + '">' +
        '<span class="k">' + e + '</span>' +
        '<span class="v ' + (ok ? 'green' : 'amber') + '">' + n + ' fotos ' +
        '<button class="ctl" style="padding:2px 8px;font-size:11px;margin-left:6px" ' +
        'onclick="capturarEmocion(&quot;' + e + '&quot;)">+20</button></span></div>';
    }
    cont.innerHTML = html;
  }
  const est = j.estado || {};
  window.__emoFast = !!est.ocupado;    // refresco rapido mientras hay tarea
  const msg = document.getElementById('emoMsg');
  if (msg) {
    if (est.ocupado) {
      msg.textContent = (est.tarea === 'captura'
        ? 'Capturando ' + est.emocion + ' ' + est.progreso + '/' + est.objetivo
        : 'Entrenando…') + ' — ' + (est.mensaje || '');
      msg.className = 'muted amber';
    } else if (est.ultimo_error) {
      msg.textContent = est.ultimo_error;
      msg.className = 'muted red';
    } else if (est.mensaje) {
      msg.textContent = est.mensaje;
      msg.className = 'muted green';
    } else {
      msg.textContent = j.modelo_existe
        ? 'Modelo entrenado y listo.'
        : 'Sin modelo: captura fotos y pulsa Entrenar.';
      msg.className = 'muted';
    }
  }
  const p = document.getElementById('emoProg');
  if (p) {
    p.textContent = (j.total || 0) + ' fotos · ' +
      (j.modelo_existe ? 'modelo OK' : 'sin modelo');
    p.className = 'v ' + (j.suficiente ? 'green' : 'amber');
  }
  const be = document.getElementById('btnEntrenar');
  if (be) be.disabled = !!est.ocupado;
}

async function capturarEmocion(emocion) {
  const msg = document.getElementById('emoMsg');
  if (msg) { msg.textContent = 'Iniciando captura de ' + emocion + '…'; msg.className = 'muted amber'; }
  try {
    const r = await fetch('/api/emociones/capturar', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({emocion: emocion, cantidad: 20})
    });
    const j = await r.json();
    if (!j.ok && msg) {
      msg.textContent = j.error || 'no se pudo iniciar';
      msg.className = 'muted red';
    }
  } catch (e) {
    if (msg) { msg.textContent = 'Sin respuesta del servidor'; msg.className = 'muted red'; }
  }
  setTimeout(refreshEmociones, 700);
}

async function entrenarEmociones() {
  const msg = document.getElementById('emoMsg');
  if (msg) { msg.textContent = 'Entrenando…'; msg.className = 'muted amber'; }
  try {
    const r = await fetch('/api/emociones/entrenar', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({minimo: 10})
    });
    const j = await r.json();
    if (!j.ok && msg) {
      msg.textContent = j.error || 'no se pudo entrenar';
      msg.className = 'muted red';
    }
  } catch (e) {
    if (msg) { msg.textContent = 'Sin respuesta del servidor'; msg.className = 'muted red'; }
  }
  setTimeout(refreshEmociones, 1500);
}

async function recargarEmociones() {
  try {
    const r = await fetch('/api/emociones/recargar', {method: 'POST'});
    const j = await r.json();
    document.getElementById('ctlHint').textContent = j.listo
      ? 'Modelo de emociones recargado' : 'Aún no hay modelo entrenado';
  } catch (e) { /* silencioso */ }
  refreshEmociones();
}

// ---- MODOS MUTUAMENTE EXCLUYENTES (SDD-EMO-02 M3) ----
// SDD-P5.4: al abrir la pagina NO hay modo elegido. El usuario decide.
let _modoActivo = 'NINGUNO';

async function setModo(modo) {
  const btn = document.getElementById('ctlHint');
  if (btn) btn.textContent = 'Cambiando a ' + modo + '…';
  try {
    // SDD-P5.4: elegir un modo es la orden explicita del usuario. Aqui se
    // arranca el pipeline si estaba en reposo; abrir la pagina no lo hace.
    try { await fetch('/api/resume', {method: 'POST'}); } catch (e) {}
    const r = await fetch('/api/modo', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({modo: modo})
    });
    const j = await r.json();
    if (j.ok) {
      _modoActivo = j.modo;
      pintarModos(j.modo);
      if (btn) btn.textContent = j.etiqueta + ': ' + j.descripcion;
      // El modo cambia QUE se hace con el frame: reconectar el stream,
      // pero SOLO si el usuario ya habia pedido el video.
      setTimeout(() => {
        const img = document.getElementById('video');
        if (img && _videoOn) img.src = '/video?t=' + Date.now();
      }, 900);
      setTimeout(refreshEmociones, 500);
      refreshIdle();
    } else if (btn) {
      btn.textContent = j.error || 'modo no valido';
    }
  } catch (e) {
    if (btn) btn.textContent = 'Sin respuesta del servidor';
  }
}

function pintarModos(activo) {
  const ids = {
    'INFERENCIA_FACIAL': 'mdFacialInf',
    'ENTRENAMIENTO_FACIAL': 'mdFacialTra',
    'INFERENCIA_EMOCIONAL': 'mdEmoInf',
    'ENTRENAMIENTO_EMOCIONAL': 'mdEmoTra'
  };
  for (const [modo, id] of Object.entries(ids)) {
    const b = document.getElementById(id);
    if (!b) continue;
    const on = (modo === activo);
    b.className = 'tgl' + (on ? '' : ' off');
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  }
}

async function refreshModo() {
  try {
    const r = await fetch('/api/modo', {cache: 'no-store'});
    if (!r.ok) return;
    const j = await r.json();
    if (j.activo && j.activo !== _modoActivo) {
      _modoActivo = j.activo;
      pintarModos(j.activo);
    }
  } catch (e) { /* silencioso */ }
}

// Atajo: barra espaciadora alterna pausa (salvo al escribir en un campo).
document.addEventListener('keydown', (e) => {
  const tag = (e.target.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea') return;
  if (e.code === 'Space') { e.preventDefault(); togglePause(); }
});

async function tick() {
  // Evitar solapamiento: si la peticion anterior sigue en curso, se salta.
  // Esto elimina los fallos en cascada que ensuciaban la consola.
  if (window.__tickBusy) return;
  window.__tickBusy = true;
  try {
    const ctrl = new AbortController();
    const to = setTimeout(() => ctrl.abort(), 6000);
    let s;
    try {
      const r = await fetch('/api/status', {cache: 'no-store', signal: ctrl.signal});
      if (!r.ok) throw new Error('HTTP ' + r.status);
      s = await r.json();
    } finally {
      clearTimeout(to);
    }
    window.__fails = 0;
    applyPausedUI(!!s.paused);
    // Aviso de conexion: distingue "todo ok", "solo USB" y "nada conectado".
    const srcOk = s.running && !s.last_error;

    const set = (id, txt, cls) => {
      const el = document.getElementById(id);
      if (!el) return;                 // tolerante a IDs ausentes
      el.textContent = txt;
      if (cls !== undefined) el.className = 'v ' + (cls || '');
    };
    const running = s.running && !s.last_error;
    document.getElementById('running').textContent = running ? 'si' : 'no';
    document.getElementById('running').className = 'v ' + (running ? 'green' : 'red');

    // Limite de intentos alcanzado: mostrar boton Reintentar y el aviso.
    const btnRetry = document.getElementById('btnRetry');
    if (s.stopped_after_attempts) {
      btnRetry.style.display = '';
      document.getElementById('ctlHint').textContent =
        'Se detuvo tras ' + s.attempts + '/' + s.max_attempts +
        ' intentos sin imagen. Pulsa Reintentar para volver a probar.';
    } else {
      btnRetry.style.display = 'none';
      if (!s.paused) {
        document.getElementById('ctlHint').textContent =
          'El video sigue en vivo; solo se detiene el reconocimiento.';
      }
      if (s.attempts > 0 && !running) {
        document.getElementById('ctlHint').textContent =
          'Reintento ' + s.attempts + '/' + s.max_attempts + ' en curso…';
      }
    }
    // CORRECCION 2026-11-14 (demo): si NO hay fotograma valido, nunca se
    // afirma "sin rostro". Se muestra el motivo real (sin imagen, fotograma
    // invalido, camara no disponible).
    const img = s.imagen || {estado: 'sin_imagen', detalle: ''};
    const msgImg = {
      'sin_imagen': 'Esperando imagen de camara',
      'frame_invalido': 'Fotograma invalido',
      'camara_no_disp': 'Camara no disponible'
    };
    if (img.estado !== 'ok') {
      const txt = msgImg[img.estado] || 'Esperando imagen de camara';
      set('identity', '—');
      set('face', '—', 'amber');
      set('distance', '—');
      set('margin', '—');
      set('verdict', txt, 'amber');
      set('frames', s.frames_ok + ' ok / ' + s.frames_error + ' err');
      const pv0 = document.getElementById('pillVerdict');
      pv0.textContent = txt;
      pv0.className = 'pill';
      if (s.running) {
        document.getElementById('ctlHint').textContent =
          txt + (img.detalle ? ' — ' + img.detalle : '');
      }
    } else if (s.paused) {
      set('identity', 'pausado', 'amber');
      set('face', '—', '');
      set('distance', '—');
      set('margin', '—');
      set('verdict', 'pausado', 'amber');
      set('frames', s.frames_ok + ' ok / ' + s.frames_paused + ' en pausa');
    } else {
      // Solo aqui hay imagen valida: se puede hablar de rostro.
      set('identity', s.known ? s.identity : (s.face_detected ? 'no reconocido' : '—'),
          s.known ? 'green' : 'amber');
      set('face', s.face_detected ? 'si' : 'no', s.face_detected ? 'green' : 'red');
      set('distance', s.distance === null ? '—' : s.distance.toFixed(1));
      set('margin', s.distance === null ? '—' : (s.threshold - s.distance).toFixed(1),
          s.distance !== null && s.distance <= s.threshold ? 'green' : 'red');
      set('verdict', s.face_detected ? s.verdict : 'No se detecta rostro en el fotograma actual',
          s.known ? 'green' : (s.face_detected ? 'red' : 'amber'));
      set('frames', s.frames_ok + ' ok / ' + s.frames_error + ' err');
    }
    set('latmean', s.paused ? '—' : (s.latency_mean_ms || 0).toFixed(1) + ' ms');
    set('source', (s.source && s.source.kind) ? s.source.kind : '—');
    document.getElementById('thr').textContent = s.threshold;
    const ps = document.getElementById('pillSource');
    ps.textContent = 'fuente: ' + ((s.source && s.source.kind) || '—');
    ps.className = 'pill ' + (running ? 'ok' : 'bad');
    const pv = document.getElementById('pillVerdict');
    // CORRECCION 2026-11-14: sin fotograma valido la pildora muestra el motivo,
    // nunca "sin_rostro" (que afirmaria haber analizado una imagen inexistente).
    const imgP = s.imagen || {estado: 'sin_imagen'};
    const msgP = {'sin_imagen': 'esperando imagen',
                  'frame_invalido': 'fotograma invalido',
                  'camara_no_disp': 'camara no disponible'};
    if (s.paused) {
      pv.textContent = 'en pausa';
      pv.className = 'pill';
    } else if (imgP.estado !== 'ok') {
      pv.textContent = msgP[imgP.estado] || 'esperando imagen';
      pv.className = 'pill';
    } else {
      pv.textContent = s.verdict;
      pv.className = 'pill ' + (s.known ? 'ok' : 'bad');
    }
    document.getElementById('pillLat').textContent = s.paused
      ? 'latencia: —'
      : 'latencia: ' + (s.latency_ms || 0).toFixed(1) + ' ms';
    const ul = document.getElementById('events');
    ul.innerHTML = (s.events || []).slice().reverse()
      .map(e => '<li><b>' + e.ts.slice(11) + '</b> ' + e.kind + ' — ' + e.detail + '</li>')
      .join('');

    // --- Fuente activa (se movio al panel de red) ---
    const usb = (s.source && s.source.kind === 'usb');
    set('activeSrc', (s.source && s.source.kind ? s.source.kind.toUpperCase() : '—'),
        s.source && s.source.kind ? (usb ? 'ok' : 'ok') : 'bad');
    set('activeMeta', s.source && s.source.detail ? s.source.detail : '—');

    // --- Bateria y alimentacion ---
    renderBattery(s.battery, s.power);
    // LED: reflejar el estado real que reporta la placa.
    if (!_ledBusy) renderLed(s.led);
    set('powerSrc', 'USB (cable)', 'ok');
    set('powerMeta', 'Datos por ' +
      ((s.source && s.source.kind) ? s.source.kind.toUpperCase() : '—') +
      ' · el cable alimenta y ' +
      ((s.source && s.source.kind === 'wifi') ? 'NO se usa para datos' : 'también transporta datos'));

    // --- AVISO: Wi-Fi de la ESP32 logrado (se refleja en la pildora y el panel) ---
    const wifiOkNow = s.source && s.source.kind === 'wifi';
    if (wifiOkNow) {
      const ps = document.getElementById('pillSource');
      ps.textContent = 'fuente: Wi‑Fi 🎉';
      ps.className = 'pill ok';
    }

    // --- Marcar obsoleto si la inferencia lleva parada por refresco ---
    if (s.paused && _refreshSecs > 0 && !_staleReason) {
      // pausa manual o por refresco sin aviso previo
    }
    // --- Sesion de conexion: inicio, fin y duracion ---
    const ses = (s.sessions || {}).active_session;
    if (ses) {
      set('sesSrc', (ses.source || '').toUpperCase(),
          ses.source === 'wifi' ? 'green' : 'green');
      set('sesStart', (ses.started || '').slice(11, 19) || '—');
      set('sesDur', ses.duration_human || '—');
      set('sesFrames', String(ses.frames || 0));
      set('sesIp', (ses.ip || '—') + (ses.rssi != null ? ' · ' + ses.rssi + ' dBm' : ''));
    } else {
      set('sesSrc', 'sin sesión', 'amber');
      ['sesStart','sesDur','sesFrames','sesIp'].forEach(id => set(id, '—'));
    }

    // --- Autonomia estimada (declarada como estimacion) ---
    const a = s.autonomia || {};
    if (a.consumo_ma) {
      set('autMa', a.consumo_ma + ' mA');
      set('autBat', (a.bateria_mah || '—') + ' mAh');
      const esc = a.escenarios || {};
      set('autWifi', (esc.camara_mas_wifi_tx != null ? esc.camara_mas_wifi_tx + ' h' : '—'));
      set('autLed', (esc.todo_con_led != null ? esc.todo_con_led + ' h' : '—'));
      document.getElementById('autNote').textContent =
        'ESTIMACIÓN con valores declarados. El consumo real y la capacidad ' +
        'de la batería NO se han medido en este proyecto.';
    }
    document.getElementById('lastError').textContent =
      s.last_error ? 'Ultimo error: ' + s.last_error : '';
  } catch (e) {
    // El sondeo de estado fallo (servidor local caido o reiniciandose).
    // No se genera error en consola: se degrada la UI con elegancia.
    window.__fails = (window.__fails || 0) + 1;
    if (window.__fails < 2) { window.__tickBusy = false; return; }
    const ps = document.getElementById('pillSource');
    ps.textContent = 'sin conexión al servidor local';
    ps.className = 'pill bad';
    const pv = document.getElementById('pillVerdict');
    pv.textContent = '—';
    pv.className = 'pill bad';
    document.getElementById('pillLat').textContent = 'latencia: —';
    ['running','pausado','identity','face','distance','margin','verdict',
     'latmean','frames','source'].forEach(id => set0(id, '—', 'amber'));
    document.getElementById('lastError').textContent =
      'El servidor local (127.0.0.1:8000) no responde. ' +
      'El video mostrado está CONGELADO y no es actual.';
    const box = document.getElementById('netAlert');
    box.className = 'netalert show bad';
    box.innerHTML = 'Servidor local detenido. Reinícialo con ' +
      '<code>INICIAR.cmd</code> (doble clic) o <code>Ctrl+Shift+B</code> en VS Code.';
  } finally {
    window.__tickBusy = false;
  }
}

function set0(id, txt, cls) {
  const el = document.getElementById(id);
  if (el) { el.textContent = txt; if (cls !== undefined) el.className = 'v ' + cls; }
}
// =====================================================================
//  PANEL DE ESTADO EN REPOSO (SDD-P5.4)
//  Refleja lo que el backend reporta. NO inicia nada: solo pinta.
// =====================================================================
function pintarIdle(s) {
  const badge = document.getElementById('idleBadge');
  const hint  = document.getElementById('idleHint');
  if (!badge) return;

  // CORRECCION 2026-11-14 (demo): el estado del panel se deriva del estado
  // REAL del pipeline (`estado`), no del flag `arrancado`. El flag podia
  // quedar en True con el hilo muerto y el panel mostraba EN EJECUCION /
  // INFERENCIA FACIAL: ACTIVA sin que nada estuviera capturando.
  const estadoReal = (s && s.estado) ? String(s.estado) : 'IDLE';
  const arrancado = (estadoReal === 'RUNNING') && (s && s.running === true);
  const pausado = (s && s.paused === true);
  // Bandera global para que el resto del JS sepa si hay proceso activo
  // (SDD-P5.4 Fase F: el sondeo de recursos solo corre si esto es true).
  window.__arrancado = arrancado;
  if (arrancado && !pausado) {
    badge.textContent = 'EN EJECUCION';
    badge.className = 'idlebadge run';
    if (hint) hint.textContent = 'Hay un proceso activo. Puedes detenerlo con DETENER.';
  } else if (arrancado && pausado) {
    badge.textContent = 'PAUSADO';
    badge.className = 'idlebadge';
    if (hint) hint.textContent = 'Proceso en pausa. Reanuda o detiene.';
  } else {
    badge.textContent = 'EN ESPERA';
    badge.className = 'idlebadge';
    if (hint) hint.textContent = 'Ningun proceso activo. Elige un modo abajo para comenzar.';
  }

  const setv = (id, txt, cls) => {
    const el = document.getElementById(id);
    if (el) { el.textContent = txt; el.className = 'idlev' + (cls ? ' ' + cls : ''); }
  };

  setv('stServidor', 'DISPONIBLE', 'ok');
  // USB: el backend no puede validar la placa por si solo; se informa el
  // estado real de la fuente sin afirmar que este "conectada y validada".
  const src = (s && s.source) || {};
  if (src.kind === 'usb') setv('stUsb', 'USB (en uso)', 'ok');
  else if (src.kind === 'wifi') setv('stUsb', 'Wi-Fi (en uso)', 'ok');
  else setv('stUsb', 'NO VALIDADA', 'warn');

  setv('stCamara', arrancado ? 'ACTIVA' : 'INACTIVA', arrancado ? 'ok' : null);
  setv('stVideo', _videoOn ? 'EN VIVO' : 'OFF', _videoOn ? 'ok' : null);

  // CORRECCION 2026-11-14 (v2): tres estados distintos por modo, para que el
  // usuario entienda que puede tener el modo ELEGIDO sin estar EN EJECUCION:
  //   ACTIVA       -> el modo esta seleccionado y el proceso capturando
  //   SELECCIONADO -> elegido pero sin INICIAR (o la placa aun no arranca)
  //   INACTIVA     -> no es el modo elegido
  const modo = _modoActivo || 'NINGUNO';
  const enMarcha = (s && s.modo && s.modo.ejecutando === true);
  const mapa = {
    'INFERENCIA_FACIAL': 'stMdFacialInf',
    'ENTRENAMIENTO_FACIAL': 'stMdFacialTra',
    'INFERENCIA_EMOCIONAL': 'stMdEmoInf',
    'ENTRENAMIENTO_EMOCIONAL': 'stMdEmoTra'
  };
  for (const [k, id] of Object.entries(mapa)) {
    const elegido = (k === modo);
    if (elegido && enMarcha) setv(id, 'ACTIVA', 'ok');
    else if (elegido) setv(id, 'SELECCIONADO (sin iniciar)', 'warn');
    else setv(id, k.indexOf('ENTRENAMIENTO') === 0 ? 'INACTIVO' : 'INACTIVA', null);
  }

  // Flash: se distingue ORDEN, LOGICO y FISICO. Nunca se afirma lo fisico.
  const ledLogico = (s && s.led === true);
  setv('stFlashOrden', ledLogico ? 'ORDEN ON' : 'ORDEN OFF', ledLogico ? 'warn' : null);
  setv('stFlashFisico', 'NO VERIFICADO', 'warn');
  setv('stRefresco', arrancado ? 'ON' : 'OFF', arrancado ? 'ok' : null);
}

async function refreshIdle() {
  try {
    const r = await fetch('/api/status', {cache: 'no-store'});
    if (!r.ok) throw new Error('status');
    const s = await r.json();
    pintarIdle(s);
  } catch (e) {
    const b = document.getElementById('idleBadge');
    if (b) { b.textContent = 'SIN SERVIDOR'; b.className = 'idlebadge err'; }
    const sv = document.getElementById('stServidor');
    if (sv) { sv.textContent = 'NO RESPONDE'; sv.className = 'idlev bad'; }
  }
}

async function refreshBitacora() {
  try {
    const r = await fetch('/api/bitacora', {cache: 'no-store'});
    if (!r.ok) return;
    const j = await r.json();
    const el = document.getElementById('stBitacora');
    if (!el) return;
    const kb = Math.round((j.total_bytes || 0) / 1024);
    el.textContent = 'ACTIVA (' + kb + ' KB, ' + (j.historicos || 0) + ' hist.)';
    el.className = 'idlev ok';
  } catch (e) { /* silencioso */ }
}

setInterval(tick, 1000);
tick();
// Red cada 20 s (abre puertos: no conviene abusar) y recursos cada 10 s.
setInterval(refreshNet, 20000);
refreshNet();
refreshSource();
// SDD-P5.4 Fase F: NO sondear la placa en reposo. /api/resources consulta
// la ESP32-CAM; hacerlo cada 10 s en IDLE es consumo innecesario. Solo se
// sondea cuando hay un proceso activo, y como maximo cada 30 s.
setInterval(() => { if (window.__arrancado) refreshResources(); }, 30000);
if (window.__arrancado) refreshResources();
// Emociones: cada 2 s mientras hay una tarea, si no cada 15 s.
setInterval(() => {
  if (window.__emoFast) refreshEmociones();
}, 2000);
setInterval(refreshEmociones, 15000);
refreshEmociones();
refreshModo();
setInterval(refreshModo, 10000);
// SDD-P5.4: panel de reposo y bitacora. Solo LEEN estado; no inician nada.
refreshIdle();
setInterval(refreshIdle, 2000);
refreshBitacora();
setInterval(refreshBitacora, 30000);
// Reconectar el MJPEG si el navegador lo corta.
// SDD-P5.4: SOLO si el usuario pidio el video. Antes este listener reintentaba
// /video cada 1.5 s aunque el video estuviera en OFF, generando trafico
// continuo y pudiendo arrancar el stream sin que nadie lo pidiera.
document.getElementById('video').addEventListener('error', () => {
  if (!_videoOn) return;
  const img = document.getElementById('video');
  setTimeout(() => {
    if (_videoOn) img.src = '/video?t=' + Date.now();
  }, 1500);
});
</script>
</body>
</html>
"""

app = FastAPI(title="Inferencia facial ESP32-CAM", version="1.0")

_pipeline: InferencePipeline | None = None
# SDD-P5.4: el pipeline se construye en reposo. Este flag dice si su hilo
# esta realmente en marcha. Solo pasa a True cuando el usuario lo pide
# (POST /api/resume) y vuelve a False al detener (POST /api/stop).
_arrancado: bool = False
_config: dict = {}
_network_ip: dict = {"ip": ""}


def _pipeline_en_marcha() -> bool:
    """Estado REAL del hilo de inferencia, frente al flag `_arrancado`.

    El flag `_arrancado` solo cambia via /api/resume (->True) y /api/stop
    (->False). Pero el hilo del pipeline puede terminar por si solo: si la
    camara agota los reintentos (ver pipeline._run) o si el bucle exterior
    sale, el hilo muere y `state.running` queda False SIN que pase por
    /api/stop. En ese caso `_arrancado` quedaria obsoleto (True) y el panel
    mostraria RUNNING aunque nada este capturando.

    Aqui se concilia: se considera "en marcha" solo si el hilo existe, sigue
    vivo **y** el pipeline dice que esta corriendo. Cualquier otra combinacion
    es un estado real parado, aunque el flag diga lo contrario.
    """
    hilo = getattr(_pipeline, "_thread", None)
    return bool(
        hilo is not None
        and hilo.is_alive()
        and _pipeline is not None
        and _pipeline.state.running
    )


def _reconciliar_arrancado() -> None:
    """Alinea el flag `_arrancado` con el estado real del pipeline.

    Si el hilo murio por si solo (camara fallida) pero `_arrancado` quedo en
    True, lo devolvemos a False para que el panel vuelva a coherencia (IDLE /
    ningun boton encendido) y /api/resume pueda arrancar de nuevo.
    """
    global _arrancado
    if _pipeline is not None and not _pipeline_en_marcha():
        _arrancado = False


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(INDEX_HTML)


@app.get("/api/status")
def api_status() -> JSONResponse:
    if _pipeline is None:
        return JSONResponse({"running": False, "last_error": "pipeline no iniciado"},
                            status_code=503)
    _reconciliar_arrancado()
    snap = _pipeline.snapshot()
    # SDD-P5.4: se distingue el estado del HILO de la maquina de estados.
    #   arrancado=False, estado=IDLE  -> reposo real, nada capturando
    # El flag se concilia recien con el estado real del hilo, de modo que un
    # hilo que murio por fallo de camara tambien refleja IDLE (coherencia).
    snap["arrancado"] = _arrancado
    snap["estado"] = "RUNNING" if _pipeline_en_marcha() else "IDLE"
    # Mientras el pipeline NO corre, no hay modo elegido. El pipeline conserva
    # internamente su modo por defecto para no tocar su logica, pero la web
    # debe mostrar que no hay nada seleccionado (ningun boton encendido).
    # CORRECCION 2026-11-14 (v2): se distingue el MODO SELECCIONADO del PROCESO
    # EN MARCHA. Antes, si el pipeline no corria, se forzaba "NINGUNO" y el
    # usuario no veia el modo que acababa de elegir: parecia que su clic no
    # hacia nada (visto en la trazabilidad T1). Ahora:
    #   modo.activo    = lo que el usuario selecciono (se conserve o no corriendo)
    #   modo.ejecutando= True solo si el proceso esta realmente en marcha
    # Asi el panel puede decir "Inferencia facial: SELECCIONADO (sin iniciar)".
    if isinstance(snap.get("modo"), dict):
        snap["modo"]["ejecutando"] = _pipeline_en_marcha()
        if not _pipeline_en_marcha() and snap["modo"].get("activo") == "NINGUNO":
            snap["modo"]["etiqueta"] = "Ninguno"
            snap["modo"]["descripcion"] = "Ningun modo seleccionado."
    # =====================================================================
    #  CORRECCION 2026-11-14 (demo): estado de imagen EXPLICITO.
    # =====================================================================
    # El requisito exige NO afirmar "sin rostro" cuando no hay fotograma
    # valido. El veredicto del pipeline ("sin_rostro") solo tiene sentido si
    # existe una imagen real y decodificada. Aqui se publica el estado de
    # imagen para que la UI muestre el mensaje correcto:
    #   sin_imagen      -> "Esperando imagen de camara"
    #   frame_invalido  -> "Fotograma invalido"
    #   camara_no_disp  -> "Camara no disponible"
    #   ok              -> se puede hablar de rostro (si/no)
    img = _estado_imagen(snap)
    snap["imagen"] = img
    if img["estado"] != "ok":
        # Sin fotograma valido el veredicto NO es "sin rostro": es el motivo.
        snap["verdict"] = img["estado"]
        snap["face_detected"] = False
        snap["known"] = False
        snap["distance"] = None
    snap["led"] = _led_real()
    return JSONResponse(snap)


def _led_real() -> bool | None:
    """Estado del LED de la placa. None = no se puede confirmar.

    CORRECCION 2026-11-14 (demo): antes se devolvia el valor del pipeline
    (`state.led`), que podia quedar en True residual y hacer creer que el LED
    estaba encendido. Ahora, si no hay dato real, se informa None (sin datos)
    en vez de inventar un estado.
    """
    if _pipeline is None:
        return None
    try:
        v = _pipeline.state.led
    except Exception:
        return None
    return v if isinstance(v, bool) else None


def _estado_imagen(snap: dict) -> dict:
    """Clasifica el estado de la imagen segun datos REALES del pipeline."""
    if not _pipeline_en_marcha():
        return {"estado": "sin_imagen", "detalle": "Proceso detenido (IDLE)."}
    src = snap.get("source") or {}
    frames_ok = int(snap.get("frames_ok") or 0)
    frames_err = int(snap.get("frames_error") or 0)
    if snap.get("stopped_after_attempts"):
        return {"estado": "camara_no_disp",
                "detalle": snap.get("alert") or "La camara no respondio."}
    if frames_ok <= 0:
        if frames_err > 0:
            return {"estado": "sin_imagen",
                    "detalle": "Aun no se ha recibido ningun fotograma valido."}
        return {"estado": "sin_imagen", "detalle": "Esperando primer fotograma."}
    if not src.get("kind") or src.get("kind") == "none":
        return {"estado": "camara_no_disp", "detalle": "Sin fuente de camara."}
    if src.get("frames", 0) > 0 and src.get("frames_corrupt", 0) > 0 and frames_ok <= 1:
        # Solo se recibieron fotogramas corruptos desde el ultimo valido.
        return {"estado": "frame_invalido",
                "detalle": "El ultimo fotograma no se pudo decodificar."}
    return {"estado": "ok", "detalle": f"{frames_ok} fotograma(s) valido(s)."}


@app.get("/api/events")
def api_events() -> JSONResponse:
    if _pipeline is None:
        return JSONResponse([])
    return JSONResponse(_pipeline.snapshot().get("events", []))


@app.get("/api/bitacora")
def api_bitacora() -> JSONResponse:
    """Estado de la bitacora local (SDD-P5.4 Fase E).

    La bitacora vive SOLO en el PC. La ESP32-CAM no almacena nada.
    """
    from src.web import bitacora as _b
    return JSONResponse({
        **_b.resumen_archivos(),
        "sesion": _b.session_id(),
        "esquema": _b.SCHEMA_VERSION,
    })


@app.post("/api/pause")
def api_pause() -> JSONResponse:
    """Pausa la inferencia (el video sigue)."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    _pipeline.set_paused(True)
    return JSONResponse({"paused": True})


@app.post("/api/resume")
def api_resume() -> JSONResponse:
    """Reanuda la inferencia.

    SDD-P5.4: este es el UNICO sitio que arranca el pipeline. Si estaba en
    reposo (IDLE) al abrir la web, aqui se inicia el hilo. Asi el primer clic
    del usuario funciona como antes y nada arranca por su cuenta.
    """
    global _arrancado
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    # Conciliar: si el flag quedo obsoleto (True) pero el hilo en realidad NO
    # corre (murio por fallo de camara), tratarlo como un arranque en fresco.
    _reconciliar_arrancado()
    arrancado_ahora = False
    if not _arrancado:
        _pipeline.start()
        _arrancado = True
        arrancado_ahora = True
    _pipeline.set_paused(False)
    try:
        from src.web import bitacora as _b
        _b.log("process_start_requested" if arrancado_ahora
               else "process_start_accepted",
               component="proceso", level="INFO", flush=True,
               process_state="RUNNING",
               camera_state="INICIALIZANDO" if arrancado_ahora else "ACTIVA",
               video_state="ON", device_connection="VALIDADO")
    except Exception:
        pass
    return JSONResponse({"paused": False, "arrancado": True,
                         "arrancado_ahora": arrancado_ahora})


@app.post("/api/stop")
def api_stop() -> JSONResponse:
    """Detiene la inferencia y deja el pipeline en reposo (IDLE).

    SDD-P5.4: apaga el LED por la ruta centralizada, para el hilo y libera la
    camara. La web vuelve al estado inicial sin reiniciar el servidor.
    """
    global _arrancado
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    # 1) Orden explicita de apagar el flash (unica ruta de escritura).
    aviso_led = ""
    led_ok = False
    try:
        from src.web.network_state import esp32_led as _led_off
        ip = _ip_esp32()
        if ip:
            r_led = _led_off(ip, False)
            led_ok = bool(r_led.get("ok")) and r_led.get("led") is False
            if not led_ok:
                aviso_led = r_led.get("detail") or "no se pudo confirmar el apagado"
        else:
            aviso_led = "sin IP de la ESP32: apagado no verificado"
    except Exception as exc:
        aviso_led = f"no se pudo confirmar el apagado del LED: {type(exc).__name__}"
    # 2) Parar el pipeline.
    _pipeline.stop()
    _arrancado = False
    # CORRECCION 2026-11-14 (demo): DETENER vuelve a modo NINGUNO para que el
    # panel no muestre ningun modo activo y el sistema quede en reposo real.
    try:
        _pipeline.set_modo("NINGUNO")
    except Exception:
        pass
    with _pipeline._lock:
        # Solo se afirma "apagado" si la placa lo confirmo; si no, queda
        # como desconocido (None) para que la web muestre NO VERIFICADO.
        _pipeline.state.led = False if led_ok else None
    try:
        from src.web import bitacora as _b
        _b.log("process_stopped", component="proceso", level="INFO", flush=True,
               process_state="IDLE", camera_state="INACTIVA", video_state="OFF",
               **_b.estado_flash(False, False))
    except Exception:
        pass
    return JSONResponse({"ok": True, "arrancado": False, "estado": "IDLE",
                         "aviso_led": aviso_led})


@app.post("/api/toggle")
def api_toggle() -> JSONResponse:
    """Alterna pausa/continuar."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    return JSONResponse({"paused": _pipeline.toggle_paused()})


@app.get("/api/network")
def api_network() -> JSONResponse:
    """Estado de red: SSID del portatil, SSID/IP de la ESP32, sondas USB/WiFi."""
    from src.web.network_state import network_snapshot
    known = _network_ip.get("ip", "")
    # La webapp puede poseer COM11: se lo indicamos a la sonda para que no
    # lo interprete como "sin respuesta".
    st = _pipeline.snapshot() if _pipeline else {}
    owner_active = bool(st.get("running"))
    owner_source = (st.get("source") or {}).get("kind", "")
    snap = network_snapshot(port=_config.get("port", "COM11"), known_ip=known,
                            owner_active=owner_active, owner_source=owner_source,
                            owner_frames=st.get("frames_ok", 0))
    if snap.get("esp32_wifi", {}).get("ip"):
        _network_ip["ip"] = snap["esp32_wifi"]["ip"]
    return JSONResponse(snap)


def _ip_esp32() -> str:
    """IP de la ESP32-CAM para hablar con la placa.

    CORRECCION 2026-11-14: antes solo se miraba `_network_ip` (que rellena el
    descubrimiento) y el `--device-ip`. Con el pipeline en IDLE el
    descubrimiento no corre, asi que `_network_ip` quedaba vacio y el boton
    del LED respondia "No se conoce la IP" aunque la placa estuviera
    accesible. Ahora se prueban, en orden: la IP conocida, la URL Wi-Fi
    configurada y las IPs pasadas por linea de comandos.
    """
    ip = _network_ip.get("ip", "")
    if ip:
        return ip
    # De la URL Wi-Fi configurada (--wifi-url http://IP/mjpeg)
    wurl = (_config.get("wifi_url") or "")
    if wurl:
        try:
            from urllib.parse import urlparse
            host = urlparse(wurl).hostname or ""
            if host:
                _network_ip["ip"] = host
                return host
        except Exception:
            pass
    for cand in (_config.get("device_ip") or []):
        if cand:
            _network_ip["ip"] = cand
            return cand
    # Ultimo recurso: la IP que el pipeline tenga del descubrimiento.
    try:
        if _pipeline is not None:
            st = _pipeline.snapshot()
            dev = st.get("device") or {}
            if dev.get("ip"):
                _network_ip["ip"] = dev["ip"]
                return dev["ip"]
    except Exception:
        pass
    return ""


@app.post("/api/led")
def api_led(payload: dict | None = None) -> JSONResponse:
    """Enciende o apaga el flash GPIO4 de la ESP32-CAM.

    Usa la API autenticada del firmware dual: GET /api/control?led=0|1 con
    Authorization: Bearer. El firmware responde {accepted, applied:{led}}.

    CORRECCION 2026-11-14: se VERIFICA que la placa confirme el estado pedido.
    Si no confirma (timeout, 401, respuesta incoherente), se devuelve
    ok=False y la web muestra NO VERIFICADO en vez de afirmar un estado que
    nadie ha comprobado.
    """
    from src.web.network_state import esp32_led, esp32_status
    from src.web.secrets_local import has_token

    on = None
    if isinstance(payload, dict) and "on" in payload:
        on = bool(payload.get("on"))
    if on is None:
        return JSONResponse({"error": "falta 'on' (true|false)"}, status_code=400)
    if not has_token():
        return JSONResponse(
            {"ok": False, "verificado": False,
             "detail": "Falta DEVICE_TOKEN en config/secrets.h"},
            status_code=503)

    ip = _ip_esp32()
    if not ip:
        return JSONResponse(
            {"ok": False, "verificado": False,
             "detail": "No se conoce la IP de la ESP32-CAM. "
                       "Arranca con --wifi-url http://<ip>/mjpeg "
                       "o pulsa 'Re-escanear red'."},
            status_code=503)

    result = esp32_led(ip, on)
    result["verificado"] = False
    result["ip"] = ip

    # --- Verificacion posterior: la placa informa del estado REAL ---------
    # applied.led ya viene del firmware; se confirma ademas leyendo
    # /api/status para descartar que una orden posterior lo haya revertido.
    if result.get("ok"):
        st = esp32_status(ip, timeout=4.0)
        if st.get("reachable"):
            led_real = st.get("led")
            result["led"] = led_real
            result["verificado"] = (led_real == on)
            if not result["verificado"]:
                result["ok"] = False
                result["detail"] = (
                    f"la placa respondio pero su estado es "
                    f"{'encendido' if led_real else 'apagado'}, no el pedido")
            else:
                result["detail"] = ("flash apagado y confirmado" if not on
                                    else "flash encendido y confirmado")
        else:
            # Respondio a la orden pero no se pudo releer el estado.
            result["verificado"] = False
            result["detail"] = ("orden aceptada por la placa, estado no "
                                "reconfirmado (la placa no respondio a la "
                                "lectura)")

    # Reflejar en el estado interno SOLO lo que la placa confirmo.
    if _pipeline is not None:
        with _pipeline._lock:
            _pipeline.state.led = (result.get("led")
                                   if result.get("verificado") else None)

    # Bitacora: se registra la ORDEN y lo que la placa confirmo.
    try:
        from src.web import bitacora as _b
        _b.log("flash_on_requested" if on else "flash_off_requested",
               component="iluminacion", level="INFO", flush=True,
               **_b.estado_flash(on, result.get("led")
                                 if result.get("verificado") else None))
    except Exception:
        pass
    return JSONResponse(result, status_code=200)


@app.get("/api/led")
def api_led_state() -> JSONResponse:
    """Estado actual del flash leido de la PLACA (no del estado interno).

    CORRECCION 2026-11-14: usa la resolucion robusta de IP y devuelve
    verificado=False cuando la placa no responde, para que la web muestre
    NO VERIFICADO en lugar de afirmar un estado no comprobado.
    """
    from src.web.network_state import esp32_status
    ip = _ip_esp32()
    if not ip:
        return JSONResponse({"led": None, "verificado": False,
                             "detail": "sin IP de la ESP32-CAM"})
    st = esp32_status(ip, timeout=4.0)
    if not st.get("reachable"):
        return JSONResponse({"led": None, "verificado": False, "ip": ip,
                             "detail": st.get("detail", "la placa no responde")})
    led = st.get("led")
    return JSONResponse({"led": led, "verificado": led in (True, False),
                         "ip": ip})


@app.post("/api/reboot")
def api_reboot() -> JSONResponse:
    """Reinicia la ESP32-CAM (medida drastica contra la saturacion)."""
    from src.web.network_state import esp32_reboot
    ip = _network_ip.get("ip", "") or (_config.get("device_ip") or [""])[0]
    if not ip:
        return JSONResponse({"ok": False, "detail": "sin IP de la ESP32"},
                            status_code=503)
    result = esp32_reboot(ip)
    return JSONResponse(result)


@app.get("/api/resources")
def api_resources() -> JSONResponse:
    """Recursos de la ESP32 y evaluacion de saturacion."""
    from src.web.network_state import esp32_status, health_assessment
    ip = _network_ip.get("ip", "") or (_config.get("device_ip") or [""])[0]
    if not ip:
        return JSONResponse({"level": "desconocido", "detail": "sin IP"})
    st = esp32_status(ip, timeout=5.0)
    if not st.get("reachable"):
        return JSONResponse({"level": "sin_respuesta",
                             "detail": st.get("detail", "no responde")})
    heap = st.get("heap_free")
    body = health_assessment(heap)
    body["reachable"] = True
    body["rssi"] = st.get("rssi")
    return JSONResponse(body)


@app.post("/api/emociones/toggle")
def api_emociones_toggle() -> JSONResponse:
    """Activa/desactiva la inferencia de emociones (independiente del facial)."""
    if _pipeline is None:
        return JSONResponse({"ok": False, "activo": False,
                             "detalle": "pipeline no iniciado"}, status_code=503)
    activo = _pipeline.toggle_emociones()
    detalle = ""
    if activo and not _pipeline.emociones_listo():
        detalle = ("Emociones activadas, pero el modelo aún no existe. "
                   "Captura fotos y entrena: "
                   "src\\capturar_emociones.py --emocion triste")
    return JSONResponse({"ok": True, "activo": activo, "detalle": detalle})


@app.get("/api/emociones/resumen")
def api_emociones_resumen() -> JSONResponse:
    """Estado del dataset y modelo de emociones (datos para la UI de captura)."""
    from src.web.emociones_web import resumen
    r = resumen()
    r["modelo_listo"] = _pipeline.emociones_listo() if _pipeline else False
    return JSONResponse(r)


@app.post("/api/emociones/capturar")
def api_emociones_capturar(payload: dict | None = None) -> JSONResponse:
    """Captura N fotos de una emocion usando LA MISMA camara de la inferencia."""
    from src.web.emociones_web import lanzar_captura
    if _pipeline is None:
        return JSONResponse({"ok": False, "error": "pipeline no iniciado"},
                            status_code=503)
    emocion = ""
    cantidad = 25
    if isinstance(payload, dict):
        emocion = str(payload.get("emocion", "")).lower()
        try:
            cantidad = max(1, min(200, int(payload.get("cantidad", 25))))
        except Exception:
            cantidad = 25
    if not emocion:
        return JSONResponse({"ok": False, "error": "falta 'emocion'"}, status_code=400)
    r = lanzar_captura(emocion, cantidad, _pipeline.ultimo_frame,
                       _pipeline.set_guia)
    return JSONResponse(r, status_code=200 if r.get("ok") else 409)


@app.post("/api/emociones/entrenar")
def api_emociones_entrenar(payload: dict | None = None) -> JSONResponse:
    """Entrena el modelo de emociones con las fotos capturadas."""
    from src.web.emociones_web import lanzar_entrenamiento
    minimo = 10
    if isinstance(payload, dict):
        try:
            minimo = max(3, min(100, int(payload.get("minimo", 10))))
        except Exception:
            minimo = 10
    r = lanzar_entrenamiento(minimo)
    return JSONResponse(r, status_code=200 if r.get("ok") else 409)


@app.post("/api/emociones/recargar")
def api_emociones_recargar() -> JSONResponse:
    """Recarga el modelo de emociones tras entrenarlo, sin reiniciar la web."""
    if _pipeline is None:
        return JSONResponse({"ok": False, "error": "pipeline no iniciado"},
                            status_code=503)
    ok = _pipeline.recargar_emociones()
    return JSONResponse({"ok": ok, "listo": _pipeline.emociones_listo()})


@app.post("/api/modo")
def api_modo(payload: dict | None = None) -> JSONResponse:
    """Cambia el modo de operacion (mutuamente excluyente).

    Modos: INFERENCIA_FACIAL | ENTRENAMIENTO_FACIAL |
           INFERENCIA_EMOCIONAL | ENTRENAMIENTO_EMOCIONAL
    Activar uno desactiva los otros tres.
    """
    if _pipeline is None:
        return JSONResponse({"ok": False, "error": "pipeline no iniciado"},
                            status_code=503)
    modo = ""
    if isinstance(payload, dict):
        modo = str(payload.get("modo", ""))
    if not modo:
        return JSONResponse({"ok": False, "error": "falta 'modo'"}, status_code=400)
    r = _pipeline.set_modo(modo)
    return JSONResponse(r, status_code=200 if r.get("ok") else 400)


@app.get("/api/modo")
def api_modo_get() -> JSONResponse:
    """Modo activo y disponibles."""
    from src.web.pipeline import MODOS
    if _pipeline is None:
        return JSONResponse({"activo": "", "disponibles": {}}, status_code=503)
    return JSONResponse({
        "activo": _pipeline.state.modo,
        "etiqueta": _pipeline.state.modo_etiqueta,
        "descripcion": _pipeline.state.modo_descripcion,
        "disponibles": {k: v["etiqueta"] for k, v in MODOS.items()},
    })


@app.get("/api/hardware")
def api_hardware() -> JSONResponse:
    """Estado del hardware desacoplado (SDD-P4.2 Fase C).

    Devuelve el estado real del dispositivo: si no hay placa, lo dice; si es
    el simulador, lo marca como SIMULADO para no confundirlo con hardware.
    """
    from src.camera.camera_manager import CameraManager
    from src.hardware.device_manager import DeviceManager
    from src.orchestration.process_manager import ProcessManager

    dm = DeviceManager.obtener()
    cm = CameraManager.obtener()
    pm = ProcessManager.obtener()

    # Sondeo USB real (con cache interno, sin saturar).
    usb = dm.sondeo_usb()
    snap = dm.snapshot()
    return JSONResponse({
        "dispositivo": snap,
        "usb": usb,
        "camara": cm.snapshot(),
        "procesos": pm.snapshot(),
        "modo_operacion": ("SIMULADO" if snap["es_simulado"]
                           else ("ESPERA_DE_HARDWARE" if not snap["disponible"]
                                 else "HARDWARE")),
        "led_confirmado": snap["led"].get("confirmado", False),
    })


@app.post("/api/hardware/simulador")
def api_hardware_simulador(payload: dict | None = None) -> JSONResponse:
    """Activa el dispositivo SIMULADO para desarrollar sin placa."""
    from src.hardware.device_manager import DeviceManager
    presente = True
    fallo = 0.0
    if isinstance(payload, dict):
        presente = bool(payload.get("presente", True))
        try:
            fallo = float(payload.get("fallo_camara", 0.0))
        except Exception:
            fallo = 0.0
    dm = DeviceManager.obtener()
    r = dm.usar_simulador(presente=presente, fallo_camara=fallo)
    return JSONResponse({**r.as_dict(), "aviso":
                         "DISPOSITIVO SIMULADO — NO ES HARDWARE REAL"})


@app.post("/api/hardware/desconectar")
def api_hardware_desconectar() -> JSONResponse:
    """Simula o registra la desconexion: libera todo con orden."""
    from src.camera.camera_manager import CameraManager
    from src.hardware.device_manager import DeviceManager
    from src.orchestration.process_manager import ProcessManager
    detenidos = ProcessManager.obtener().detener_todo("por desconexion")
    res = CameraManager.obtener().detener("desconexion")
    DeviceManager.obtener().desconectar()
    return JSONResponse({"ok": True, "procesos_detenidos": detenidos,
                         "camara": res.as_dict()})


@app.post("/api/proceso/iniciar")
def api_proceso_iniciar(payload: dict | None = None) -> JSONResponse:
    """Inicia UNO de los cuatro procesos (exclusion mutua)."""
    from src.camera.camera_manager import CameraManager
    from src.hardware.device_manager import DeviceManager
    from src.orchestration.process_manager import PROCESOS, ProcessManager

    nombre = ""
    if isinstance(payload, dict):
        nombre = str(payload.get("proceso", "")).upper()
    if nombre not in PROCESOS:
        return JSONResponse({"ok": False, "error": f"proceso invalido: {nombre}",
                             "disponibles": list(PROCESOS)}, status_code=400)

    pm = ProcessManager.obtener()
    ok, motivo = pm.puede_iniciar(nombre)
    if not ok:
        return JSONResponse({"ok": False, "error": motivo}, status_code=409)

    dm = DeviceManager.obtener()
    if not dm.disponible():
        return JSONResponse({
            "ok": False,
            "error": "hardware no disponible",
            "mensaje": ("Para iniciar este proceso necesitas conectar la "
                        "ESP32-CAM por USB, o activar el dispositivo simulado."),
            "requiere_hardware": True,
        }, status_code=503)

    if PROCESOS[nombre]["requiere_camara"]:
        cm = CameraManager.obtener()
        r = cm.abrir(nombre)
        if not r.ok:
            pm.error(nombre, r.detalle)
            return JSONResponse({"ok": False, "error": r.detalle},
                                status_code=503)

    # Iluminacion solo si el proceso la necesita (regla de la Fase 6).
    if PROCESOS[nombre]["requiere_led"] and dm.hw is not None:
        dm.hw.led(True)

    res = pm.iniciar(nombre)
    pm.marcar_activo(nombre)
    return JSONResponse({**res, "requiere_led": PROCESOS[nombre]["requiere_led"]})


@app.post("/api/proceso/detener")
def api_proceso_detener(payload: dict | None = None) -> JSONResponse:
    """Detiene un proceso: apaga LED, para video y libera la camara."""
    from src.camera.camera_manager import CameraManager
    from src.hardware.device_manager import DeviceManager
    from src.orchestration.process_manager import ProcessManager

    nombre = ""
    if isinstance(payload, dict):
        nombre = str(payload.get("proceso", "")).upper()
    dm = DeviceManager.obtener()
    if dm.hw is not None:
        dm.hw.led(False)                 # unica ruta de escritura del LED
    cam = CameraManager.obtener().detener(nombre)
    res = ProcessManager.obtener().detener(nombre)
    return JSONResponse({**res, "camara": cam.as_dict(), "led": "apagado"})


@app.post("/api/proceso/pausar")
def api_proceso_pausar(payload: dict | None = None) -> JSONResponse:
    """Pausa: se detienen capturas y se apaga el LED; la sesion es recuperable."""
    from src.hardware.device_manager import DeviceManager
    from src.orchestration.process_manager import ProcessManager
    nombre = ""
    if isinstance(payload, dict):
        nombre = str(payload.get("proceso", "")).upper()
    dm = DeviceManager.obtener()
    if dm.hw is not None:
        dm.hw.led(False)
    res = ProcessManager.obtener().pausar(nombre)
    return JSONResponse(res)


@app.post("/api/proceso/reanudar")
def api_proceso_reanudar(payload: dict | None = None) -> JSONResponse:
    """Reanuda: valida camara, reactiva iluminacion si toca y continua."""
    from src.hardware.device_manager import DeviceManager
    from src.orchestration.process_manager import PROCESOS, ProcessManager
    nombre = ""
    if isinstance(payload, dict):
        nombre = str(payload.get("proceso", "")).upper()
    pm = ProcessManager.obtener()
    res = pm.reanudar(nombre)
    if res.get("ok") and nombre in PROCESOS and PROCESOS[nombre]["requiere_led"]:
        dm = DeviceManager.obtener()
        if dm.hw is not None:
            dm.hw.led(True)
    return JSONResponse(res)


@app.get("/api/procesos")
def api_procesos() -> JSONResponse:
    """Estado de los cuatro procesos."""
    from src.orchestration.process_manager import ProcessManager
    return JSONResponse(ProcessManager.obtener().snapshot())


@app.get("/api/emociones/v2/resumen")
def api_emociones_v2_resumen() -> JSONResponse:
    """Resumen del entrenamiento emocional con versionado (SDD-P4.2)."""
    from src.training.emotional import dataset as ds
    return JSONResponse(ds.resumen())


@app.post("/api/emociones/v2/sesion")
def api_emociones_v2_sesion(payload: dict | None = None) -> JSONResponse:
    """Crea una sesion de captura persistente para una clase."""
    from src.training.emotional import dataset as ds
    clase = ""
    objetivo = ds.OBJETIVO_POR_CLASE
    if isinstance(payload, dict):
        clase = str(payload.get("clase", "")).lower()
        try:
            objetivo = max(1, min(1000, int(payload.get("objetivo", objetivo))))
        except Exception:
            pass
    r = ds.nueva_sesion(clase, objetivo)
    return JSONResponse(r, status_code=200 if r.get("ok") else 400)


@app.post("/api/emociones/v2/cerrar")
def api_emociones_v2_cerrar(payload: dict | None = None) -> JSONResponse:
    """Cierra una sesion de captura."""
    from src.training.emotional import dataset as ds
    sid = ""
    if isinstance(payload, dict):
        sid = str(payload.get("sesion", ""))
    r = ds.cerrar_sesion(sid)
    return JSONResponse(r, status_code=200 if r.get("ok") else 404)


@app.get("/api/emociones/v2/muestras")
def api_emociones_v2_muestras(clase: str = "") -> JSONResponse:
    """Lista las muestras capturadas (metadatos; no expone las imagenes)."""
    from src.training.emotional import dataset as ds
    rows = ds.listar_muestras(clase)
    return JSONResponse({"total": len(rows), "muestras": rows,
                         "conteo": ds.conteo()})


@app.post("/api/emociones/v2/eliminar")
def api_emociones_v2_eliminar(payload: dict | None = None) -> JSONResponse:
    """Elimina UNA muestra concreta."""
    from src.training.emotional import dataset as ds
    proc = ""
    if isinstance(payload, dict):
        proc = str(payload.get("procesado", ""))
    if not proc:
        return JSONResponse({"ok": False, "error": "falta 'procesado'"},
                            status_code=400)
    r = ds.eliminar_muestra(proc)
    return JSONResponse(r, status_code=200 if r.get("ok") else 404)


@app.post("/api/emociones/v2/entrenar")
def api_emociones_v2_entrenar(payload: dict | None = None) -> JSONResponse:
    """Entrena una VERSION NUEVA (nunca sobrescribe la anterior)."""
    from src.training.emotional import dataset as ds
    minimo = 20
    if isinstance(payload, dict):
        try:
            minimo = max(3, min(500, int(payload.get("minimo", 20))))
        except Exception:
            pass
    r = ds.entrenar(min_por_clase=minimo)
    return JSONResponse(r, status_code=200 if r.get("ok") else 409)


@app.get("/api/emociones/v2/versiones")
def api_emociones_v2_versiones() -> JSONResponse:
    """Historial de versiones de modelo entrenadas."""
    from src.training.emotional import dataset as ds
    return JSONResponse({"versiones": ds.versiones()})


@app.post("/api/retry")
def api_retry() -> JSONResponse:
    """Reinicia el contador de intentos tras la parada por limite."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    return JSONResponse(_pipeline.retry_now())


@app.post("/api/source")
def api_source(payload: dict | None = None) -> JSONResponse:
    """Conmuta la fuente activa: auto | usb | wifi."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    mode = ""
    if isinstance(payload, dict):
        mode = str(payload.get("mode", "")).lower()
    if not mode:
        return JSONResponse({"error": "falta 'mode' (auto|usb|wifi)"}, status_code=400)
    result = _pipeline.switch_source(mode)
    return JSONResponse(result, status_code=200 if result.get("ok") else 400)


@app.get("/api/source")
def api_source_get() -> JSONResponse:
    """Fuente activa y modo preferido."""
    if _pipeline is None:
        return JSONResponse({"error": "pipeline no iniciado"}, status_code=503)
    return JSONResponse({
        "active": _pipeline.current_source_kind(),
        "preferred": _pipeline.preferred,
        "paused": _pipeline.is_paused(),
    })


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


def _frame_espera(mensaje: str, detalle: str = "") -> bytes:
    """Genera un frame de espera para que el video NUNCA se quede negro.

    Si el pipeline aun no produce frames, el usuario debe ver algo que le
    explique que esta pasando, no un rectangulo negro mudo.
    """
    img = np.full((480, 640, 3), 18, np.uint8)
    cv2.putText(img, "ESP32-CAM", (200, 200), cv2.FONT_HERSHEY_SIMPLEX,
                0.9, (90, 100, 115), 2, cv2.LINE_AA)
    cv2.putText(img, mensaje, (60, 250), cv2.FONT_HERSHEY_SIMPLEX,
                0.62, (200, 210, 225), 2, cv2.LINE_AA)
    if detalle:
        cv2.putText(img, detalle[:70], (40, 285), cv2.FONT_HERSHEY_SIMPLEX,
                    0.45, (140, 150, 165), 1, cv2.LINE_AA)
    cv2.putText(img, datetime.now().strftime("%H:%M:%S"), (270, 330),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (110, 120, 135), 1, cv2.LINE_AA)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    return buf.tobytes() if ok else b""


def _mjpeg():
    """Generador MJPEG. NUNCA deja el video en negro.

    Correccion SDD-EMO-02 M1:
      - se compara el CONTENIDO (!=) en vez de la identidad (is not): antes,
        si el frame no cambiaba de objeto, no se enviaba nada y el navegador
        se quedaba con un rectangulo negro para siempre;
      - si no hay frame real, se envia un frame de espera con el estado.
    """
    while True:
        if _pipeline is None:
            time.sleep(0.5)
            continue

        buf = _pipeline.annotated_jpeg()
        if not buf:
            # Sin frame real: mandar uno de espera para no dejar negro.
            st = _pipeline.snapshot()
            if st.get("stopped_after_attempts"):
                msg, det = "Camara no disponible", "Pulsa Reiniciar ESP32 o Reintentar"
            elif st.get("attempts"):
                msg = f"Conectando a la camara ({st['attempts']}/{st.get('max_attempts','?')})"
                det = (st.get("last_error") or "")[:70]
            elif st.get("paused"):
                msg, det = "Inferencia en pausa", "El video se reanuda al continuar"
            else:
                msg, det = "Esperando imagen de la ESP32-CAM", ""
            buf = _frame_espera(msg, det)
            time.sleep(0.35)
        else:
            time.sleep(0.02)

        yield b"--frame\r\n"
        yield b"Content-Type: image/jpeg\r\n"
        yield f"Content-Length: {len(buf)}\r\n\r\n".encode()
        yield buf
        yield b"\r\n"


@app.get("/video")
def video():
    return StreamingResponse(_mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame")


def main() -> int:
    global _pipeline, _config, _arrancado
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
    ap.add_argument("--max-attempts", type=int, default=10,
                    help="Intentos antes de detenerse y notificar (0 = sin limite)")
    args = ap.parse_args()

    if args.wifi_ssid:
        os.environ["WIFI_SSID"] = args.wifi_ssid

    _config = vars(args)
    _pipeline = InferencePipeline(
        port=args.port, threshold=args.threshold, model=args.model,
        detector=args.detector, manifest=args.manifest,
        preferred=args.preferred, wifi_url=args.wifi_url,
        discover=not args.no_discover, extra_hosts=args.device_ip,
        max_attempts=args.max_attempts,
    )
    # =====================================================================
    #  SDD-P5.4 — ARRANQUE EN REPOSO (IDLE)
    # =====================================================================
    # ANTES: _pipeline.start() arrancaba el hilo de inferencia al iniciar el
    # servidor. Consecuencia: al abrir la web (o al conectar el USB, que
    # arranca el servidor) la inferencia ya estaba corriendo, la camara
    # capturando y el video en vivo SIN que el usuario pidiera nada.
    #
    # AHORA: el pipeline se CONSTRUYE pero NO se arranca. Queda en IDLE.
    # El hilo solo se inicia cuando el usuario pulsa un modo o pide video
    # (POST /api/resume). El descubrimiento de la placa tampoco corre solo.
    #
    # No se pierde funcionalidad: /api/resume arranca el pipeline si hace
    # falta, asi que el primer clic del usuario lo pone en marcha igual.
    # =====================================================================
    print("   Estado inicial : IDLE (sin inferencia, sin camara, sin video)")

    # SDD-P5.4 Fase E: bitacora persistente SOLO en el PC.
    from src.web import bitacora as _bit
    _bit.iniciar_sesion()
    _bit.log("web_started", component="servidor", level="INFO", flush=True,
             source="arranque", mode="NINGUNO", process_state="IDLE",
             camera_state="INACTIVA", video_state="OFF",
             device_connection="NO_VALIDADO",
             **_bit.estado_flash(None, None))
    print(f"   Bitacora       : {_bit.ARCHIVO}")

    from src.web.red import DEVICE_MDNS, wifi_ssid
    print("=" * 64)
    print(" Web local de inferencia facial")
    print(f"   UI      : http://{args.host}:{args.http_port}/")
    print(f"   Video   : http://{args.host}:{args.http_port}/video")
    print(f"   Estado  : http://{args.host}:{args.http_port}/api/status")
    print(f"   USB     : {args.port} | umbral: {args.threshold} | fuente: {args.preferred}")
    print(f"   Wi-Fi   : SSID '{wifi_ssid()}' | buscando {DEVICE_MDNS} ...")
    print(f"   Intentos: {args.max_attempts} antes de detenerse y notificar")
    print("=" * 64)

    import uvicorn
    try:
        uvicorn.run(app, host=args.host, port=args.http_port, log_level="warning")
    finally:
        _pipeline.stop()
        try:
            from src.web import bitacora as _bit2
            _bit2.log("web_stopped", component="servidor", level="INFO",
                      flush=True, process_state="IDLE")
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())