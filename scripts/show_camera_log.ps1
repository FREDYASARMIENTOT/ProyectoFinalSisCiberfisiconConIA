<#
.SYNOPSIS
    Consulta la bitacora local de actividad de la camara (SDD-P5.4).

.DESCRIPTION
    Herramienta SOLO LECTURA sobre logs\camera\camera_activity*.jsonl.

    NUNCA modifica, mueve ni borra los archivos originales.
    No abre el puerto COM, no toca la ESP32-CAM y no activa nada.

.EXAMPLE
    .\scripts\show_camera_log.ps1
    # ultimos 20 eventos

.EXAMPLE
    .\scripts\show_camera_log.ps1 -Last 50 -Level WARN,ERROR
    # solo avisos y errores

.EXAMPLE
    .\scripts\show_camera_log.ps1 -Event flash_on_requested,flash_off_requested

.EXAMPLE
    .\scripts\show_camera_log.ps1 -Since "2026-11-14 00:00" -Mode INFERENCIA_FACIAL

.EXAMPLE
    .\scripts\show_camera_log.ps1 -Resumen
    # resumen: sesiones, frames, mismatch de LED

.EXAMPLE
    .\scripts\show_camera_log.ps1 -Mismatch
    # solo eventos LED_STATE_MISMATCH
#>
[CmdletBinding()]
param(
    [int]$Last = 20,
    [string[]]$Level = @(),
    [string[]]$Event = @(),
    [string]$Mode = '',
    [string]$Since = '',
    [switch]$Resumen,
    [switch]$Mismatch,
    [switch]$Errores,
    [string]$LogDir = "logs\camera"
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root $LogDir

if (-not (Test-Path $dir)) {
    Write-Host "No existe la carpeta de bitacora: $dir" -ForegroundColor Yellow
    Write-Host "Todavia no se ha generado ningun evento." -ForegroundColor DarkGray
    exit 1
}

$archivos = @(Get-ChildItem $dir -Filter 'camera_activity*.jsonl' -ErrorAction SilentlyContinue |
              Sort-Object LastWriteTime)
if ($archivos.Count -eq 0) {
    Write-Host "No hay archivos de bitacora en $dir" -ForegroundColor Yellow
    exit 1
}

# --- Cargar y parsear (solo lectura) -------------------------------------
$eventos = @()
foreach ($a in $archivos) {
    try {
        Get-Content $a.FullName -Encoding UTF8 -ErrorAction Stop | ForEach-Object {
            $l = $_.Trim()
            if (-not $l) { return }
            try { $eventos += ($l | ConvertFrom-Json) } catch { }
        }
    } catch {
        Write-Host ("  aviso: no se pudo leer {0}" -f $a.Name) -ForegroundColor Yellow
    }
}

if ($eventos.Count -eq 0) {
    Write-Host "Los archivos existen pero no contienen eventos validos." -ForegroundColor Yellow
    exit 1
}

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' BITACORA DE ACTIVIDAD DE CAMARA (SDD-P5.4)' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ("  carpeta : {0}" -f $dir)
Write-Host ("  archivos: {0}" -f $archivos.Count)
Write-Host ("  eventos : {0}" -f $eventos.Count)
Write-Host '  (solo lectura: no se modifica nada)'
Write-Host ''

# --- Filtros -------------------------------------------------------------
$f = $eventos
if ($Level.Count -gt 0) {
    $f = @($f | Where-Object { $Level -contains $_.level })
}
if ($Event.Count -gt 0) {
    $f = @($f | Where-Object { $Event -contains $_.event })
}
if ($Mode) {
    $f = @($f | Where-Object { $_.mode -eq $Mode })
}
if ($Since) {
    $dt = $null
    try { $dt = [datetime]::Parse($Since) } catch { Write-Host "  fecha invalida: $Since" -ForegroundColor Yellow }
    if ($dt) { $f = @($f | Where-Object { try { [datetime]$_.timestamp_local -ge $dt } catch { $false } }) }
}
if ($Errores) {
    $f = @($f | Where-Object { $_.level -in @('WARN','ERROR','CRITICAL') })
}
if ($Mismatch) {
    $f = @($f | Where-Object { $_.event -eq 'led_state_mismatch' })
}

# --- Modo resumen --------------------------------------------------------
if ($Resumen) {
    Write-Host '--- SESIONES ---' -ForegroundColor Cyan
    $sesiones = $f | Group-Object session_id | Sort-Object Name
    foreach ($s in $sesiones) {
        $ini = ($s.Group | Sort-Object timestamp_local | Select-Object -First 1)
        $fin = ($s.Group | Sort-Object timestamp_local | Select-Object -Last 1)
        $dur = 'n/d'
        try {
            $d = ([datetime]$fin.timestamp_local) - ([datetime]$ini.timestamp_local)
            $dur = ('{0:N1} min' -f $d.TotalMinutes)
        } catch { }
        Write-Host ("  {0}  {1} eventos  duracion {2}" -f $s.Name, $s.Count, $dur)
        Write-Host ("      inicio {0}  fin {1}" -f $ini.timestamp_local, $fin.timestamp_local) -ForegroundColor DarkGray
    }
    Write-Host ''
    Write-Host '--- ULTIMA SESION ---' -ForegroundColor Cyan
    $ultima = ($f | Sort-Object timestamp_local | Select-Object -Last 1).session_id
    Write-Host ("  {0}" -f $ultima)

    Write-Host ''
    Write-Host '--- FRAMES (agregados) ---' -ForegroundColor Cyan
    $batches = @($f | Where-Object { $_.event -eq 'frame_capture_batch' })
    if ($batches.Count -eq 0) {
        Write-Host '  sin lotes de frames registrados'
    } else {
        $ok = 0; $err = 0
        foreach ($b in $batches) {
            $ok += [int]($b.frame_count_ok); $err += [int]($b.frame_count_error)
        }
        $tot = $ok + $err
        $pct = if ($tot -gt 0) { 100.0 * $ok / $tot } else { 0 }
        Write-Host ("  lotes: {0}" -f $batches.Count)
        Write-Host ("  frames OK : {0}" -f $ok)
        Write-Host ("  frames ERR: {0}" -f $err)
        Write-Host ("  exito     : {0:N1} %" -f $pct)
    }

    Write-Host ''
    Write-Host '--- NIVELES ---' -ForegroundColor Cyan
    $f | Group-Object level | Sort-Object Name | ForEach-Object {
        Write-Host ("  {0,-10} {1}" -f $_.Name, $_.Count)
    }

    Write-Host ''
    Write-Host '--- LED_STATE_MISMATCH ---' -ForegroundColor Cyan
    $mm = @($f | Where-Object { $_.event -eq 'led_state_mismatch' })
    if ($mm.Count -eq 0) {
        Write-Host '  ninguno registrado' -ForegroundColor DarkGray
    } else {
        Write-Host ("  {0} evento(s):" -f $mm.Count) -ForegroundColor Yellow
        $mm | Select-Object -Last 10 | ForEach-Object {
            Write-Host ("    {0}  logico={1} fisico={2}" -f $_.timestamp_local, $_.flash_logical_state, $_.flash_physical_state) -ForegroundColor Yellow
        }
    }

    Write-Host ''
    Write-Host '--- ERRORES Y AVISOS ---' -ForegroundColor Cyan
    $bad = @($f | Where-Object { $_.level -in @('WARN','ERROR','CRITICAL') })
    if ($bad.Count -eq 0) {
        Write-Host '  ninguno' -ForegroundColor DarkGray
    } else {
        $bad | Group-Object event | Sort-Object Count -Descending | ForEach-Object {
            Write-Host ("  {0,-28} {1}" -f $_.Name, $_.Count)
        }
    }
    Write-Host ''
    Write-Host '==============================================================' -ForegroundColor Cyan
    exit 0
}

# --- Listado de eventos --------------------------------------------------
if ($f.Count -eq 0) {
    Write-Host '  Ningun evento coincide con los filtros.' -ForegroundColor Yellow
    exit 0
}

$mostrar = @($f | Sort-Object timestamp_local | Select-Object -Last $Last)
Write-Host ("--- ULTIMOS {0} EVENTOS (de {1} filtrados) ---" -f $mostrar.Count, $f.Count) -ForegroundColor Cyan
Write-Host ''

foreach ($e in $mostrar) {
    $color = switch ($e.level) {
        'ERROR'    { 'Red' }
        'CRITICAL' { 'Red' }
        'WARN'     { 'Yellow' }
        'DEBUG'    { 'DarkGray' }
        default    { 'Gray' }
    }
    $hora = ''
    try { $hora = ([datetime]$e.timestamp_local).ToString('MM-dd HH:mm:ss') } catch { $hora = [string]$e.timestamp_local }
    Write-Host ("{0}  {1,-7} {2,-26}" -f $hora, $e.level, $e.event) -ForegroundColor $color -NoNewline
    $extra = @()
    if ($e.mode -and $e.mode -ne 'NINGUNO') { $extra += "modo=$($e.mode)" }
    if ($e.process_state) { $extra += "proc=$($e.process_state)" }
    if ($e.camera_state) { $extra += "cam=$($e.camera_state)" }
    if ($e.video_state) { $extra += "video=$($e.video_state)" }
    if ($e.flash_command_state) { $extra += "orden=$($e.flash_command_state)" }
    if ($e.flash_logical_state) { $extra += "logico=$($e.flash_logical_state)" }
    if ($e.flash_physical_state) { $extra += "fisico=$($e.flash_physical_state)" }
    if ($e.frame_count_ok -ne $null) { $extra += "frames=$($e.frame_count_ok)/$($e.frame_count_error)" }
    if ($e.error_message) { $extra += "msg=$($e.error_message)" }
    if ($extra.Count -gt 0) { Write-Host ("  " + ($extra -join ' ')) -ForegroundColor DarkGray }
    else { Write-Host '' }
}

Write-Host ''
Write-Host ("  (bitacora: {0} archivos, {1} eventos totales)" -f $archivos.Count, $eventos.Count) -ForegroundColor DarkGray
exit 0