<#
.SYNOPSIS
    Supervisor USB de la ESP32-CAM (SDD-P4.2 Fase A).

.DESCRIPTION
    Detecta cuando se conecta o desconecta la ESP32-CAM por USB, distingue
    tres situaciones y arranca el servidor Python si hace falta.

    DIFERENCIA CRITICA (leccion L1):
      - Adaptador FTDI detectado      NO significa que haya ESP32-CAM
      - ESP32-CAM validada            requiere respuesta del protocolo
      - Firmware no reconocido        dispositivo presente pero mudo

    NO abre el puerto COM para detectar: solo enumera. Abrir el puerto es
    responsabilidad del servidor Python (un unico propietario).

.PARAMETER IntervalSeconds
    Intervalo de sondeo. Por defecto 3 s. No bajar de 1 s (evita saturar).

.PARAMETER StartServer
    Si se indica, arranca el servidor Python cuando detecte la placa.

.PARAMETER OpenBrowser
    Abre http://localhost:8000 al arrancar el servidor.

.PARAMETER Once
    Hace una sola comprobacion y termina (util para pruebas).

.PARAMETER DurationSeconds
    Si es > 0, termina despues de ese tiempo.

.EXAMPLE
    .\scripts\monitor_usb.ps1 -Once
    .\scripts\monitor_usb.ps1 -StartServer -OpenBrowser
#>
[CmdletBinding()]
param(
    [int]$IntervalSeconds = 3,
    [switch]$StartServer,
    [switch]$OpenBrowser,
    [switch]$Once,
    [int]$DurationSeconds = 0,
    [string]$LogPath = "logs\supervisor_usb.jsonl",
    [int]$HttpPort = 8000
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# --- Adaptador del proyecto: FTDI FT232R ---------------------------------
$FTDI_VID = '0403'
$FTDI_PID = '6001'

function Get-SerialDevices {
    <# Enumera sin abrir. Devuelve objetos con VID/PID y si es FTDI. #>
    $out = @()
    try {
        $devices = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
                   Where-Object { $_.Name -match '\(COM\d+\)' }
        foreach ($d in $devices) {
            $com = [regex]::Match($d.Name, '\((COM\d+)\)').Groups[1].Value
            $vid = ''; $pid = ''
            if ($d.DeviceID -match 'VID_([0-9A-Fa-f]{4})') { $vid = $Matches[1].ToLower() }
            if ($d.DeviceID -match 'PID_([0-9A-Fa-f]{4})') { $pid = $Matches[1].ToLower() }
            $out += [pscustomobject]@{
                Com         = $com
                Name        = $d.Name
                Vid         = $vid
                Pid         = $pid
                EsFtdi      = ($vid -eq $FTDI_VID -and $pid -eq $FTDI_PID)
                DeviceID    = $d.DeviceID
                Status      = $d.Status
            }
        }
    } catch { }
    return $out
}

function Test-ServerAlive {
    <# Comprueba si el servidor Python responde en el puerto. #>
    param([int]$Port = 8000)
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/status" `
             -TimeoutSec 5 -UseBasicParsing -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Get-ServerProcess {
    <# Identifica el proceso que escucha en el puerto, sin matarlo. #>
    param([int]$Port = 8000)
    try {
        $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
             Select-Object -First 1
        if ($c) {
            $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
            if ($p) { return [pscustomobject]@{ Pid = $p.Id; Name = $p.ProcessName } }
        }
    } catch { }
    return $null
}

function Write-Event {
    param([string]$Kind, [string]$Detail, [string]$Origin = 'SOFTWARE_ONLY')
    $row = [ordered]@{
        ts      = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')
        kind    = $Kind
        detail  = $Detail
        origin  = $Origin
        com     = $script:lastCom
        server  = $script:serverAlive
    }
    $dir = Split-Path -Parent $LogPath
    if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    ($row | ConvertTo-Json -Compress) | Add-Content -Path $LogPath -Encoding UTF8
}

function Start-PythonServer {
    <# Arranca el servidor si no existe. No abre dos instancias. #>
    $existente = Get-ServerProcess -Port $HttpPort
    if ($existente) {
        Write-Host ("  servidor ya activo (PID {0}); se reutiliza" -f $existente.Pid) -ForegroundColor DarkGray
        return $true
    }
    $py = Join-Path $root '.venv\Scripts\python.exe'
    if (-not (Test-Path $py)) {
        Write-Host "  ERROR: no existe .venv\Scripts\python.exe" -ForegroundColor Red
        Write-Event -Kind 'server_error' -Detail 'falta el entorno virtual'
        return $false
    }
    Write-Host "  arrancando el servidor Python..." -ForegroundColor Cyan
    $args = @('-m','src.web.app','--port','COM_AUTO','--http-port',"$HttpPort")
    $p = Start-Process -FilePath $py -ArgumentList $args -WorkingDirectory $root `
         -PassThru -WindowStyle Minimized
    Write-Event -Kind 'server_start' -Detail "PID $($p.Id)" -Origin 'SOFTWARE_ONLY'

    # Esperar a que responda DE VERDAD (no solo a que abra el puerto)
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 1000
        if (Test-ServerAlive -Port $HttpPort) {
            Write-Host "  servidor LISTO -> http://localhost:$HttpPort" -ForegroundColor Green
            return $true
        }
    }
    Write-Host "  AVISO: el servidor no respondio en 30 s" -ForegroundColor Yellow
    return $false
}

# --- Bucle principal -----------------------------------------------------
$script:lastCom = ''
$script:serverAlive = $false
$script:lastState = ''

Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' SUPERVISOR USB — ESP32-CAM (SDD-P4.2)' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host "  intervalo     : ${IntervalSeconds}s"
Write-Host "  arrancar srv  : $($StartServer.IsPresent)"
Write-Host "  abrir navegador: $($OpenBrowser.IsPresent)"
Write-Host "  (NO abre COM11 para detectar; solo enumera)"
Write-Host ''

$inicio = Get-Date
$iter = 0

while ($true) {
    $iter++
    $devices = Get-SerialDevices
    $ftdi = $devices | Where-Object { $_.EsFtdi } | Select-Object -First 1
    $serverAlive = Test-ServerAlive -Port $HttpPort
    $script:serverAlive = $serverAlive

    # --- Determinar el estado (3 situaciones distintas) ---
    if ($ftdi) {
        $script:lastCom = $ftdi.Com
        $estado = 'FTDI_DETECTADO'
        $detalle = "$($ftdi.Name)"
        $color = 'Yellow'
    } else {
        $script:lastCom = ''
        if ($devices.Count -gt 0) {
            $estado = 'OTROS_PUERTOS'
            $detalle = "$($devices.Count) puerto(s) ajenos: $(($devices | ForEach-Object { $_.Com }) -join ', ')"
            $color = 'DarkGray'
        } else {
            $estado = 'SIN_DISPOSITIVO'
            $detalle = 'ningun puerto serie'
            $color = 'DarkGray'
        }
    }

    # Solo reportar cambios de estado (no inundar)
    if ($estado -ne $script:lastState) {
        Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $estado) -ForegroundColor $color
        Write-Host ("           {0}" -f $detalle) -ForegroundColor DarkGray
        Write-Event -Kind $estado.ToLower() -Detail $detalle
        if ($estado -eq 'FTDI_DETECTADO') {
            Write-Host "           NOTA: FTDI no es lo mismo que ESP32-CAM validada." -ForegroundColor DarkYellow
            Write-Host "           La validacion la hace el servidor por protocolo." -ForegroundColor DarkYellow
        }
        $script:lastState = $estado
    }

    # --- Arranque del servidor si procede ---
    if ($StartServer -and -not $serverAlive) {
        if (Start-PythonServer) {
            if ($OpenBrowser) {
                Write-Host "  abriendo el navegador..." -ForegroundColor Cyan
                Start-Process "http://localhost:$HttpPort"
                Write-Event -Kind 'browser_open' -Detail "http://localhost:$HttpPort"
            }
        }
    }

    # --- Condiciones de salida ---
    if ($Once) { break }
    if ($DurationSeconds -gt 0 -and ((Get-Date) - $inicio).TotalSeconds -ge $DurationSeconds) {
        Write-Host ''
        Write-Host "  tiempo cumplido (${DurationSeconds}s); terminando" -ForegroundColor Cyan
        break
    }
    Start-Sleep -Seconds $IntervalSeconds
}

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host (" iteraciones : {0}" -f $iter)
Write-Host (" ultimo COM  : {0}" -f $(if ($script:lastCom) { $script:lastCom } else { 'ninguno' }))
Write-Host (" servidor    : {0}" -f $(if (Test-ServerAlive -Port $HttpPort) { 'ACTIVO' } else { 'inactivo' }))
Write-Host (" log         : {0}" -f $LogPath)
Write-Host '==============================================================' -ForegroundColor Cyan