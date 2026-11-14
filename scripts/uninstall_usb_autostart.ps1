<#
.SYNOPSIS
    Desinstala el autostart USB de la ESP32-CAM (SDD-P5.3 - Fase E).

.DESCRIPTION
    Elimina UNICAMENTE lo que creo el instalador:

      - La tarea programada del proyecto (por nombre exacto).
      - Los archivos de estado y bloqueo del supervisor.

    NO toca:
      - El servidor Python en ejecucion (el usuario decide si lo detiene).
      - Datos, modelos, fotografias ni evidencias del proyecto.
      - Otras tareas programadas de Windows.
      - El registro de Windows.

    Igual que el instalador, es dry-run por defecto y exige
    -ConfirmarDesinstalacion para tocar el sistema.

.PARAMETER TaskName
    Nombre de la tarea. Debe coincidir con el del instalador.

.PARAMETER ConfirmarDesinstalacion
    Obligatorio para borrar de verdad.

.EXAMPLE
    .\scripts\uninstall_usb_autostart.ps1
    # dry-run: solo muestra lo que haria

.EXAMPLE
    .\scripts\uninstall_usb_autostart.ps1 -ConfirmarDesinstalacion
#>
[CmdletBinding()]
param(
    [string]$TaskName = "ESP32CAM_USB_Autostart",
    [switch]$ConfirmarDesinstalacion,
    [switch]$BorrarEstado
)

$ErrorActionPreference = 'Continue'
$script:Root = Split-Path -Parent $PSScriptRoot
$stateDir = Join-Path $script:Root 'evidence\usb'

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' DESINSTALADOR — autostart USB ESP32-CAM (SDD-P5.3)' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ''
Write-Host ('  nombre de tarea : {0}' -f $TaskName)
Write-Host ('  carpeta estado  : {0}' -f $stateDir)
Write-Host ''

# --- 1. Estado de la tarea ----------------------------------------------
$t = $null
try { $t = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue } catch { }

if ($t) {
    Write-Host ('  tarea detectada : SI (estado: {0})' -f $t.State) -ForegroundColor Yellow
} else {
    Write-Host '  tarea detectada : NO (no hay nada que eliminar)' -ForegroundColor DarkGray
}

# --- 2. Archivos de estado ----------------------------------------------
$lockFile = Join-Path $stateDir 'usb_autostart.lock'
$stateFile = Join-Path $stateDir 'usb_autostart_state.json'
$archivos = @()
if (Test-Path $lockFile) { $archivos += $lockFile }
if (Test-Path $stateFile) { $archivos += $stateFile }
if ($archivos.Count -gt 0) {
    Write-Host ('  archivos estado : {0}' -f ($archivos.Count)) -ForegroundColor DarkGray
    foreach ($a in $archivos) { Write-Host ('      {0}' -f (Split-Path -Leaf $a)) -ForegroundColor DarkGray }
} else {
    Write-Host '  archivos estado : ninguno' -ForegroundColor DarkGray
}

# Log: se conserva salvo que se pida borrarlo
$logFile = Join-Path $stateDir 'usb_autostart.jsonl'
if (Test-Path $logFile) {
    Write-Host ('  log             : se CONSERVA ({0} lineas)' -f ((Get-Content $logFile -ErrorAction SilentlyContinue | Measure-Object).Count)) -ForegroundColor DarkGray
}
Write-Host ''

# --- 3. Plan ------------------------------------------------------------
Write-Host '  PLAN:'
Write-Host '    - Eliminar la tarea programada del proyecto (si existe)'
Write-Host '    - Eliminar los archivos de bloqueo/estado del supervisor'
if ($BorrarEstado) { Write-Host '    - Eliminar TAMBIEN el log (pedido con -BorrarEstado)' }
Write-Host '    NO toca : el servidor Python, datos, modelos, fotos ni otras tareas'
Write-Host ''

if (-not $ConfirmarDesinstalacion) {
    Write-Host '  MODO DRY-RUN — no se ha modificado nada.' -ForegroundColor Yellow
    Write-Host ''
    Write-Host '  Para desinstalar de verdad ejecuta:' -ForegroundColor Cyan
    Write-Host '    .\scripts\uninstall_usb_autostart.ps1 -ConfirmarDesinstalacion' -ForegroundColor White
    Write-Host ''
    Write-Host '  Para borrar tambien el log:' -ForegroundColor Cyan
    Write-Host '    .\scripts\uninstall_usb_autostart.ps1 -ConfirmarDesinstalacion -BorrarEstado' -ForegroundColor White
    Write-Host ''
    exit 0
}

# --- 4. Desinstalacion real ---------------------------------------------
Write-Host '  Desinstalando...' -ForegroundColor Cyan

if ($t) {
    try {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction Stop
        Write-Host '    tarea eliminada' -ForegroundColor Green
    } catch {
        Write-Host ("    ERROR al eliminar la tarea: {0}" -f $_) -ForegroundColor Red
    }
} else {
    Write-Host '    (no habia tarea)' -ForegroundColor DarkGray
}

foreach ($a in $archivos) {
    try {
        Remove-Item $a -Force -ErrorAction Stop
        Write-Host ('    eliminado: {0}' -f (Split-Path -Leaf $a)) -ForegroundColor Green
    } catch {
        Write-Host ("    no se pudo eliminar {0}: {1}" -f (Split-Path -Leaf $a), $_) -ForegroundColor Yellow
    }
}

if ($BorrarEstado -and (Test-Path $logFile)) {
    try {
        Remove-Item $logFile -Force -ErrorAction Stop
        Write-Host '    log eliminado' -ForegroundColor Green
    } catch {
        Write-Host ("    no se pudo eliminar el log: {0}" -f $_) -ForegroundColor Yellow
    }
} elseif (Test-Path $logFile) {
    Write-Host '    log conservado (usa -BorrarEstado para borrarlo)' -ForegroundColor DarkGray
}

Write-Host ''
$restante = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($restante) {
    Write-Host '  AVISO: la tarea sigue existiendo.' -ForegroundColor Yellow
    exit 2
}
Write-Host '  DESINSTALACION COMPLETA' -ForegroundColor Green
Write-Host ''
exit 0