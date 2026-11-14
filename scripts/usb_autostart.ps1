<#
.SYNOPSIS
    Supervisor USB de la ESP32-CAM: arranca la webapp al conectar la placa.
    SDD-P5.3 - Fase B, C, D.

.DESCRIPTION
    Detecta el adaptador FTDI (VID 0403 / PID 6001) SIN abrir el puerto COM,
    arranca el servidor Python si no esta activo y abre el navegador por
    defecto UNA SOLA VEZ por evento de conexion.

    GARANTIAS DE SEGURIDAD (SDD-P5.3 seccion 3):
      - NO abre el puerto COM (solo enumera PnP).
      - NO envia comandos serie al firmware.
      - NO flashea ni escribe en Flash.
      - NO reinicia la placa.
      - NO activa GPIO4 / LED blanco.
      - NO inicializa la camara ni lanza inferencia.
      - NO mata procesos Python arbitrariamente.
      - NO cierra servidores ajenos al proyecto.

    IDENTIDAD DEL EVENTO:
      Se usa el InstanceId PnP como identidad, NO el numero COM (que puede
      cambiar de COM11 a COM12). El navegador se abre una vez por InstanceId
      presente; al desconectar y reconectar (mismo o distinto InstanceId) se
      vuelve a abrir, porque es una conexion nueva.

    Uso:
      .\scripts\usb_autostart.ps1                      # supervision continua
      .\scripts\usb_autostart.ps1 -Once                # una comprobacion
      .\scripts\usb_autostart.ps1 -Once -NoBrowser     # sin abrir navegador
      .\scripts\usb_autostart.ps1 -DurationSeconds 60  # ventana acotada
      .\scripts\usb_autostart.ps1 -SimularConectado    # para pruebas

.PARAMETER IntervalSeconds
    Intervalo de sondeo. Minimo 2 s (evita saturar). Por defecto 3 s.

.PARAMETER DebounceSeconds
    Espera de estabilizacion tras detectar el dispositivo: 2 a 5 s.
    Evita falsos positivos mientras Windows termina de enumerar.

.PARAMETER Once
    Una sola comprobacion y termina. Util para pruebas.

.PARAMETER DurationSeconds
    Si es > 0, termina tras ese tiempo.

.PARAMETER NoBrowser
    No abre el navegador (modo prueba / headless).

.PARAMETER SimularConectado
    Fuerza el estado "FTDI conectado" sin hardware. Para pruebas.
    Nunca declara HARDWARE_VERIFIED.

.PARAMETER HttpPort
    Puerto de la webapp. Por defecto 8000.

.PARAMETER LogPath
    Log JSONL. Por defecto evidence\usb\usb_autostart.jsonl.

.EXAMPLE
    .\scripts\usb_autostart.ps1 -Once
#>
[CmdletBinding()]
param(
    [int]$IntervalSeconds = 3,
    [int]$DebounceSeconds = 3,
    [switch]$Once,
    [int]$DurationSeconds = 0,
    [switch]$NoBrowser,
    [switch]$SimularConectado,
    [int]$HttpPort = 8000,
    [string]$LogPath = "evidence\usb\usb_autostart.jsonl",
    [string]$StateDir = "evidence\usb",
    [int]$ServerWaitSeconds = 30
)

$ErrorActionPreference = 'Continue'
$script:Root = Split-Path -Parent $PSScriptRoot
Set-Location $script:Root

# --- Identidad esperada del adaptador ------------------------------------
$FTDI_VID = '0403'
$FTDI_PID = '6001'
$APP_URL = "http://127.0.0.1:$HttpPort/"
$HEALTH_URL = "http://127.0.0.1:$HttpPort/api/status"

if ($IntervalSeconds -lt 2) { $IntervalSeconds = 2 }
if ($DebounceSeconds -lt 1) { $DebounceSeconds = 1 }
if ($DebounceSeconds -gt 5) { $DebounceSeconds = 5 }

# --- Rutas de estado ------------------------------------------------------
$logFull = Join-Path $script:Root $LogPath
$stateFull = Join-Path $script:Root $StateDir
$lockFile = Join-Path $stateFull "usb_autostart.lock"
$stateFile = Join-Path $stateFull "usb_autostart_state.json"
$deviceCfgFile = Join-Path $script:Root "config\usb_device.json"

foreach ($d in @((Split-Path -Parent $logFull), $stateFull)) {
    if ($d -and -not (Test-Path $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
}

# =========================================================================
#  Utilidades
# =========================================================================
function Write-Event {
    param(
        [string]$Kind,
        [string]$Detail,
        [string]$Origin = 'SOFTWARE_ONLY',
        [string]$InstanceId = '',
        [string]$Com = ''
    )
    $row = [ordered]@{
        ts          = (Get-Date).ToString('o')
        kind        = $Kind
        detail      = $Detail
        origin      = $Origin
        instance_id = $InstanceId
        com         = $Com
        server      = $script:ServerAlive
        browser     = $script:BrowserOpened
    }
    try {
        ($row | ConvertTo-Json -Compress) | Add-Content -Path $logFull -Encoding UTF8
    } catch { }
}

function Get-FtdiDevices {
    <#
      Enumera SOLO por PnP. Nunca abre el puerto.
      Devuelve objetos con InstanceId, Com, Vid, Pid.
    #>
    $out = @()
    if ($SimularConectado) {
        $out += [pscustomobject]@{
            InstanceId   = 'SIMULADO\VID_0403+PID_6001+SIM0001\0000'
            Com          = 'COM_SIM'
            Description  = 'Simulado (prueba)'
            Vid          = $FTDI_VID
            Pid          = $FTDI_PID
            Status       = 'OK'
            EsSimulado   = $true
        }
        return $out
    }
    try {
        $devs = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue
    } catch {
        return $out
    }
    foreach ($d in $devs) {
        $id = [string]$d.DeviceID
        if ($id -notmatch 'VID_0403') { continue }
        if ($id -notmatch 'PID_6001') { continue }
        # El COM solo aparece en el nodo "USB Serial Port (COMxx)".
        $com = ''
        $m = [regex]::Match([string]$d.Name, '\((COM\d+)\)')
        if ($m.Success) { $com = $m.Groups[1].Value }
        $out += [pscustomobject]@{
            InstanceId  = $id
            Com         = $com
            Description = [string]$d.Name
            Vid         = $FTDI_VID
            Pid         = $FTDI_PID
            Status      = [string]$d.Status
            EsSimulado  = $false
        }
    }
    return $out
}

function Get-DispositivoValidado {
    <#
      Configuracion persistente del dispositivo validado.
      Si existe, solo ese InstanceId se considera la placa legitima.
    #>
    if (Test-Path $deviceCfgFile) {
        try {
            $j = Get-Content $deviceCfgFile -Raw -ErrorAction Stop | ConvertFrom-Json
            if ($j.instance_id) { return [string]$j.instance_id }
        } catch { }
    }
    return ''
}

function Get-ComDelPuerto {
    <#
      El COM NO esta en el nodo "USB Serial Converter", sino en OTRO nodo PnP
      llamado "USB Serial Port (COMxx)" cuyo DeviceID contiene el mismo
      numero de serie.

      Ejemplo real de este equipo:
        converter: USB\VID_0403&PID_6001\A5069RR4
        port     : FTDIBUS\VID_0403+PID_6001+A5069RR4A\0000   -> COM11

      Bug corregido 2026-11-14: el regex del serial exigia un separador '+'
      o '&' justo antes de la barra, pero en el InstanceId del converter el
      serial va directamente tras '\\'. El COM nunca se encontraba.
    #>
    param([string]$InstanceId)
    if ($SimularConectado) { return 'COM_SIM' }
    if (-not $InstanceId) { return '' }
    $serial = ''
    # '[+&]?' opcional: cubre USB\VID_0403&PID_6001\<serial> y variantes.
    $m = [regex]::Match($InstanceId, 'PID_6001[+&]?\\([^\\]+)$')
    if ($m.Success) { $serial = $m.Groups[1].Value.Trim() }
    try {
        $devs = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -match '\(COM\d+\)' }
        if ($serial) {
            foreach ($d in $devs) {
                if ([string]$d.DeviceID -like "*$serial*") {
                    $mc = [regex]::Match([string]$d.Name, '\((COM\d+)\)')
                    if ($mc.Success) { return $mc.Groups[1].Value }
                }
            }
        }
        # Fallback: primer puerto serie sobre VID 0403 / PID 6001 enumerado.
        foreach ($d in $devs) {
            $id = [string]$d.DeviceID
            if ($id -match 'VID_0403' -and $id -match 'PID_6001') {
                $mc = [regex]::Match([string]$d.Name, '\((COM\d+)\)')
                if ($mc.Success) { return $mc.Groups[1].Value }
            }
        }
    } catch { }
    return ''
}

function Test-WebApp {
    <# HTTP 200 real en /api/status. No basta con que el puerto abra. #>
    try {
        $r = Invoke-WebRequest -Uri $HEALTH_URL -TimeoutSec 6 -UseBasicParsing -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Get-PortOwner {
    <# PID que ESCUCHA en el puerto. No se mata: solo se identifica. #>
    param([int]$Port = 8000)
    try {
        $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
             Select-Object -First 1
        if ($c) {
            $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
            if ($p) {
                return [pscustomobject]@{
                    Pid  = $p.Id
                    Name = $p.ProcessName
                    Path = $p.Path
                }
            }
        }
    } catch { }
    return $null
}

function Test-ProcesoEsDelProyecto {
    <# Comprueba que el proceso pertenece a ESTE proyecto, por ruta. #>
    param($Proc)
    if (-not $Proc) { return $false }
    try {
        $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$($Proc.Pid)" -ErrorAction SilentlyContinue).CommandLine
        if (-not $cmd) { return $false }
        return ([string]$cmd).ToLower().Contains(([string]$script:Root).ToLower())
    } catch {
        return $false
    }
}

function Get-InstanciaUnica {
    <#
      Lock por archivo con PID. Evita dos supervisores simultaneos.
      Si el lock es viejo o el proceso murio, se toma.
    #>
    if (Test-Path $lockFile) {
        try {
            $raw = Get-Content $lockFile -Raw -ErrorAction Stop
            $j = $raw | ConvertFrom-Json
            $pidViejo = [int]$j.pid
            if ($pidViejo -gt 0) {
                $vivo = Get-Process -Id $pidViejo -ErrorAction SilentlyContinue
                if ($vivo) {
                    $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$pidViejo" -ErrorAction SilentlyContinue).CommandLine
                    if ($cmd -and ([string]$cmd) -like '*usb_autostart*') {
                        return $false   # ya hay un supervisor vivo
                    }
                }
            }
        } catch { }
    }
    try {
        ([ordered]@{
            pid        = $PID
            started_at = (Get-Date).ToString('o')
            # $PSCommandPath SI funciona dentro de una funcion; $MyInvocation
            # devolvia null y el lock quedaba con "script": null.
            script     = $PSCommandPath
        } | ConvertTo-Json -Compress) | Set-Content -Path $lockFile -Encoding UTF8
    } catch { }
    return $true
}

function Remove-InstanciaUnica {
    try {
        if (Test-Path $lockFile) {
            $j = Get-Content $lockFile -Raw | ConvertFrom-Json
            if ([int]$j.pid -eq $PID) { Remove-Item $lockFile -Force -ErrorAction SilentlyContinue }
        }
    } catch { }
}

function Get-Estado {
    if (Test-Path $stateFile) {
        try {
            return (Get-Content $stateFile -Raw -ErrorAction Stop | ConvertFrom-Json)
        } catch { }
    }
    return ([pscustomobject]@{ browser_instance = ''; last_seen = '' })
}

function Set-Estado {
    param($Estado)
    try {
        ($Estado | ConvertTo-Json -Compress) | Set-Content -Path $stateFile -Encoding UTF8
    } catch { }
}

function Start-WebApp {
    <#
      Arranca el servidor con el LANZADOR OFICIAL del proyecto (servir.py),
      que ya comprueba dependencias, reutiliza un servidor sano y espera
      /api/status. No se inventa otro mecanismo.
    #>
    param([string]$Com)
    $py = Join-Path $script:Root '.venv\Scripts\python.exe'
    if (-not (Test-Path $py)) {
        Write-Host "  ERROR: falta .venv\Scripts\python.exe" -ForegroundColor Red
        return $null
    }
    $argv = @(
        'scripts\servir.py',
        '--http-port', "$HttpPort"
    )
    if ($Com -and $Com -match '^COM\d+$') {
        $argv += @('--port', $Com)
    }
    Write-Host "  lanzando servir.py ($($argv -join ' '))" -ForegroundColor Cyan
    try {
        $p = Start-Process -FilePath $py -ArgumentList $argv `
             -WorkingDirectory $script:Root -WindowStyle Hidden -PassThru
        return $p
    } catch {
        Write-Host "  ERROR al lanzar servir.py: $_" -ForegroundColor Red
        return $null
    }
}

function Wait-WebApp {
    <# Espera HTTP 200 hasta ServerWaitSeconds. #>
    param([int]$Acotado = 0)
    $limite = if ($Acotado -gt 0) { $Acotado } else { $ServerWaitSeconds }
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt $limite) {
        if (Test-WebApp) { return $true }
        Start-Sleep -Milliseconds 900
    }
    return $false
}

function Open-AppBrowser {
    param([string]$InstanceId)
    if ($NoBrowser) { return $false }
    try {
        Start-Process $APP_URL | Out-Null
        return $true
    } catch {
        Write-Host "  no se pudo abrir el navegador: $_" -ForegroundColor Yellow
        return $false
    }
}

# =========================================================================
#  Arranque
# =========================================================================
if (-not (Get-InstanciaUnica)) {
    Write-Host "Ya hay un supervisor usb_autostart activo. Se sale." -ForegroundColor Yellow
    exit 3
}

$script:ServerAlive = $false
$script:BrowserOpened = $false
$script:LastInstance = ''
$script:LastCom = ''
$script:PrevPresent = $false
$script:BrowserFor = ''      # InstanceId para el que ya se abrio el navegador

Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' SUPERVISOR USB — autostart de la webapp (SDD-P5.3)' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host "  VID/PID        : $FTDI_VID/$FTDI_PID"
Write-Host "  intervalo      : ${IntervalSeconds}s   debounce: ${DebounceSeconds}s"
Write-Host "  URL            : $APP_URL"
Write-Host "  abrir navegador: $(-not $NoBrowser)"
Write-Host '  (NO abre el puerto COM, NO envia comandos, NO flashea)'
if ($SimularConectado) {
    Write-Host '  MODO PRUEBA: dispositivo SIMULADO — NO ES HARDWARE REAL' -ForegroundColor Yellow
}
Write-Host ''

$validado = Get-DispositivoValidado
if ($validado) {
    Write-Host "  dispositivo validado: $validado" -ForegroundColor DarkGray
    Write-Host ''
}

$inicio = Get-Date
$iter = 0
$exitCode = 0

try {
    while ($true) {
        $iter++

        # --- 1. Deteccion (sin abrir COM) ---
        $devs = Get-FtdiDevices
        $presente = ($devs.Count -gt 0)
        $inst = ''
        $com = ''
        if ($presente) {
            $d = $devs[0]
            $inst = $d.InstanceId
            $com = $d.Com
            if (-not $com) { $com = Get-ComDelPuerto -InstanceId $inst }
            $script:LastInstance = $inst
            $script:LastCom = $com
        }

        # Restriccion: si hay dispositivo validado, exigir que coincida
        if ($presente -and $validado -and $inst -ne $validado) {
            $presente = $false
            $inst = ''
            if ($iter -eq 1) {
                Write-Host "  ignorado: el FTDI presente no es el dispositivo validado" -ForegroundColor DarkYellow
            }
        }

        $script:ServerAlive = Test-WebApp

        # --- 2. Transicion de conexion (con debounce) ---
        if ($presente -and -not $script:PrevPresent) {
            # Espera de estabilizacion: Windows puede enumerar en dos pasos
            Start-Sleep -Seconds $DebounceSeconds
            $devs2 = Get-FtdiDevices
            if ($devs2.Count -eq 0) {
                Write-Host "  debounce: el dispositivo desaparecio; se ignora el evento" -ForegroundColor DarkGray
                $presente = $false
                $inst = ''
            } else {
                $inst = $devs2[0].InstanceId
                $com = $devs2[0].Com
                if (-not $com) { $com = Get-ComDelPuerto -InstanceId $inst }
                $script:BrowserFor = ''
                $origen = if ($SimularConectado) { 'SIMULATED' } else { 'HARDWARE_VERIFIED' }
                Write-Host ''
                Write-Host "  [CONECTADO] FTDI detectado" -ForegroundColor Green
                Write-Host "              instancia: $inst" -ForegroundColor DarkGray
                Write-Host "              COM      : $(if ($com) { $com } else { 'no expuesto aun' })" -ForegroundColor DarkGray
                Write-Event -Kind 'ftdi_conectado' `
                    -Detail "FTDI detectado: $(if ($com) { $com } else { 'sin COM' })" `
                    -Origin $origen -InstanceId $inst -Com $com

                # --- 3. Servidor: reutilizar o arrancar ---
                if (Test-WebApp) {
                    $script:ServerAlive = $true
                    Write-Host "  servidor ya activo: se reutiliza (no se duplica)" -ForegroundColor DarkGray
                    Write-Event -Kind 'servidor_reutilizado' -Detail 'ya respondia HTTP 200' `
                        -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                } else {
                    $owner = Get-PortOwner -Port $HttpPort
                    if ($owner) {
                        if (Test-ProcesoEsDelProyecto -Proc $owner) {
                            Write-Host "  puerto $HttpPort ocupado por el proyecto (PID $($owner.Pid)) pero sin responder; se espera" -ForegroundColor Yellow
                        } else {
                            Write-Host "  CONFLICTO: el puerto $HttpPort lo ocupa '$($owner.Name)' (PID $($owner.Pid))" -ForegroundColor Red
                            Write-Host "            NO es de este proyecto. No se mata. Autostart detenido." -ForegroundColor Red
                            Write-Event -Kind 'conflicto_puerto' `
                                -Detail "PID $($owner.Pid) $($owner.Name) no pertenece al proyecto" `
                                -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                            $exitCode = 4
                            break
                        }
                    }
                    Write-Host "  arrancando el servidor Python..." -ForegroundColor Cyan
                    $proc = Start-WebApp -Com $com
                    if ($proc) {
                        Write-Event -Kind 'servidor_arrancado' -Detail "PID $($proc.Id)" `
                            -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                        if (Wait-WebApp) {
                            $script:ServerAlive = $true
                            Write-Host "  servidor LISTO -> $APP_URL" -ForegroundColor Green
                            Write-Event -Kind 'servidor_listo' -Detail 'HTTP 200 en /api/status' `
                                -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                        } else {
                            Write-Host "  AVISO: no respondio /api/status en ${ServerWaitSeconds}s" -ForegroundColor Yellow
                            Write-Event -Kind 'servidor_sin_respuesta' -Detail "sin HTTP 200 en ${ServerWaitSeconds}s" `
                                -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                        }
                    } else {
                        Write-Host "  ERROR: no se pudo lanzar el servidor" -ForegroundColor Red
                        Write-Event -Kind 'servidor_error' -Detail 'no se pudo lanzar' `
                            -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                    }
                }

                # --- 4. Navegador: una sola vez por conexion ---
                if (Test-WebApp) {
                    $script:ServerAlive = $true
                    $estado = Get-Estado
                    if ($estado.browser_instance -ne $inst) {
                        if (Open-AppBrowser -InstanceId $inst) {
                            $script:BrowserOpened = $true
                            Write-Host "  navegador abierto (una vez para esta conexion)" -ForegroundColor Green
                            Write-Event -Kind 'navegador_abierto' -Detail $APP_URL `
                                -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                        }
                        Set-Estado ([pscustomobject]@{
                            browser_instance = $inst
                            last_seen        = (Get-Date).ToString('o')
                        })
                    } else {
                        Write-Host "  navegador ya abierto para esta conexion (no se duplica)" -ForegroundColor DarkGray
                    }
                } else {
                    Write-Host "  navegador NO abierto: el servidor no responde HTTP 200" -ForegroundColor Yellow
                }
                Write-Host ''
            }
        }
        elseif (-not $presente -and $script:PrevPresent) {
            Write-Host ''
            Write-Host "  [DESCONECTADO] FTDI retirado" -ForegroundColor Yellow
            Write-Host "                 el servidor Python SIGUE activo (no se cierra)" -ForegroundColor DarkGray
            Write-Host "                 cámara: NO CONFIRMADA · LED: NO CONFIRMADO" -ForegroundColor DarkGray
            Write-Event -Kind 'ftdi_desconectado' `
                -Detail 'dispositivo retirado; servidor se mantiene' `
                -Origin 'SOFTWARE_ONLY' -InstanceId $script:LastInstance -Com $script:LastCom
            # Al desconectar se olvida el navegador: la proxima conexion reabre.
            Set-Estado ([pscustomobject]@{
                browser_instance = ''
                last_seen        = (Get-Date).ToString('o')
            })
            $script:BrowserFor = ''
            Write-Host ''
        }

        $script:PrevPresent = $presente

        # --- 5. Condiciones de salida ---
        if ($Once) { break }
        if ($DurationSeconds -gt 0 -and ((Get-Date) - $inicio).TotalSeconds -ge $DurationSeconds) {
            Write-Host "  tiempo cumplido (${DurationSeconds}s); terminando" -ForegroundColor Cyan
            break
        }
        Start-Sleep -Seconds $IntervalSeconds
    }
}
finally {
    Remove-InstanciaUnica
}

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host " iteraciones : $iter"
Write-Host " FTDI        : $(if ($script:LastInstance) { 'detectado' } else { 'no detectado' })"
if ($script:LastCom) { Write-Host " COM         : $($script:LastCom)" }
Write-Host " servidor    : $(if (Test-WebApp) { 'ACTIVO (HTTP 200)' } else { 'no responde' })"
Write-Host " log         : $LogPath"
Write-Host '==============================================================' -ForegroundColor Cyan

exit $exitCode