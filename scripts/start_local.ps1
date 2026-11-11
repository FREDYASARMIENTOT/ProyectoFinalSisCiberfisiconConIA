# Inicio del proyecto: variable de Wi-Fi + webapp local.
#
# Define el nombre de la Wi-Fi en una variable y arranca la web local.
# Si la ESP32-CAM no aparece en la red, la web muestra el aviso
# "Conecta la ESP32-CAM ahora" con el nombre de la Wi-Fi.
#
# Uso:
#   .\scripts\start_local.ps1
#   .\scripts\start_local.ps1 -WifiSsid "OtraRed" -Port COM11
#   .\scripts\start_local.ps1 -NoBrowser

[CmdletBinding()]
param(
    [string]$WifiSsid = "Sarmiroa",
    [string]$Port = "COM11",
    [double]$Threshold = 106.0,
    [int]$HttpPort = 8000,
    [string]$Host_ = "127.0.0.1",
    [string[]]$DeviceIp = @(),
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# --- LA VARIABLE DE LA WIFI (se propaga a la webapp y al firmware) ----------
$env:WIFI_SSID = $WifiSsid

Write-Host ""
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host " Sistema ciberfisico - inicio local" -ForegroundColor Cyan
Write-Host "==============================================================" -ForegroundColor Cyan
Write-Host ("  Wi-Fi definida : {0}" -f $WifiSsid) -ForegroundColor Yellow
Write-Host ("  Puerto serie   : {0}" -f $Port)
Write-Host ("  Umbral         : {0}" -f $Threshold)
Write-Host ("  Web            : http://{0}:{1}/" -f $Host_, $HttpPort)
Write-Host ""

# --- 1. Verificar el entorno Python ----------------------------------------
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "ERROR: no existe el entorno virtual .venv" -ForegroundColor Red
    Write-Host "  Crea el entorno con: python -m venv .venv" -ForegroundColor Red
    Write-Host "  Luego: .\.venv\Scripts\python.exe -m pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

# --- 2. Avisar del SSID del firmware ---------------------------------------
$secrets = Join-Path $root "config\secrets.h"
if (Test-Path $secrets) {
    $fwSsid = (Select-String -Path $secrets -Pattern '#define\s+WIFI_SSID\s+"([^"]*)"' `
               -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($fwSsid) {
        $fwName = [regex]::Match($fwSsid.Line, '"([^"]*)"').Groups[1].Value
        if ($fwName -ne $WifiSsid) {
            Write-Host ("AVISO: el firmware apunta a '{0}' pero aqui usamos '{1}'." -f $fwName, $WifiSsid) -ForegroundColor Yellow
            Write-Host "       Edita config\secrets.h y reflashea si quieres que coincidan." -ForegroundColor Yellow
            Write-Host ""
        }
    }
    $pw = Select-String -Path $secrets -Pattern 'PEGA_AQUI_TU_CONTRASENA' -ErrorAction SilentlyContinue
    if ($pw) {
        Write-Host "AVISO: config\secrets.h aun tiene la contrasena de ejemplo." -ForegroundColor Yellow
        Write-Host "       El Wi-Fi no funcionara hasta que la rellenes." -ForegroundColor Yellow
        Write-Host ""
    }
}

# --- 3. Estado del puerto serie --------------------------------------------
$usb = $false
try {
    $usb = [System.IO.Ports.SerialPort]::GetPortNames() -contains $Port
} catch { }
if ($usb) {
    Write-Host ("USB {0}: detectado. Se usara el CABLE (prioridad)." -f $Port) -ForegroundColor Green
} else {
    Write-Host ("USB {0}: no detectado. Se intentara Wi-Fi en '{1}'." -f $Port, $WifiSsid) -ForegroundColor Yellow
}
Write-Host ""

# --- 4. Arrancar la webapp --------------------------------------------------
$args = @(
    "-m", "src.web.app",
    "--host", $Host_,
    "--http-port", "$HttpPort",
    "--port", $Port,
    "--threshold", "$Threshold",
    "--wifi-ssid", $WifiSsid
)
foreach ($ip in $DeviceIp) { $args += @("--device-ip", $ip) }

if (-not $NoBrowser) {
    Start-Job -ScriptBlock {
        param($u)
        Start-Sleep -Seconds 4
        Start-Process $u
    } -ArgumentList ("http://{0}:{1}/" -f $Host_, $HttpPort) | Out-Null
}

Write-Host "Arrancando la webapp... (Ctrl+C para detener)" -ForegroundColor Cyan
Write-Host "Si la ESP32-CAM no aparece, la web te avisara." -ForegroundColor Cyan
Write-Host ""
& $py @args