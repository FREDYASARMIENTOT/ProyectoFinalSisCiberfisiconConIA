<#
.SYNOPSIS
    Instala el autostart USB de la ESP32-CAM como tarea del Programador de
    tareas de Windows (SDD-P5.3 - Fase E).

.DESCRIPTION
    Registra UNA tarea de USUARIO que ejecuta scripts\usb_autostart.ps1 al
    iniciar sesion. La tarea:

      - Se ejecuta sin privilegios de administrador (RunLevel = Limited).
      - Usa rutas absolutas del proyecto (nunca rutas temporales).
      - Evita instancias duplicadas (MultipleInstances = IgnoreNew).
      - Se registra de forma IDEMPOTENTE: ejecutarla N veces deja UNA tarea.

    IMPORTANTE: este script NO se ejecuta por si solo. Muestra lo que hara y
    exige -ConfirmarInstalacion para tocar el sistema. Sin ese flag solo
    imprime el plan (dry-run), que es el modo por defecto.

    La tarea SOLO abre el servidor y el navegador. Nunca flashea, nunca
    envia comandos serie, nunca activa GPIO4 ni inicia la camara.

.PARAMETER TaskName
    Nombre de la tarea. Por defecto "ESP32CAM_USB_Autostart".

.PARAMETER ConfirmarInstalacion
    Obligatorio para crear la tarea de verdad. Sin el, solo dry-run.

.PARAMETER UsarPwsh
    Usa pwsh.exe (PowerShell 7). Si no esta, cae a powershell.exe (5.1).

.EXAMPLE
    .\scripts\install_usb_autostart.ps1
    # dry-run: solo muestra el plan

.EXAMPLE
    .\scripts\install_usb_autostart.ps1 -ConfirmarInstalacion
    # crea la tarea (requiere autorizacion expresa del usuario)
#>
[CmdletBinding()]
param(
    [string]$TaskName = "ESP32CAM_USB_Autostart",
    [switch]$ConfirmarInstalacion,
    [string]$HttpPort = 8000
)

$ErrorActionPreference = 'Stop'
$script:Root = Split-Path -Parent $PSScriptRoot
$supervisor = Join-Path $script:Root 'scripts\usb_autostart.ps1'
$stateDir = Join-Path $script:Root 'evidence\usb'

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' INSTALADOR — autostart USB ESP32-CAM (SDD-P5.3)' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ''

# --- 1. Comprobaciones previas -------------------------------------------
if (-not (Test-Path $supervisor)) {
    Write-Host "ERROR: no existe el supervisor:" -ForegroundColor Red
    Write-Host "       $supervisor" -ForegroundColor Red
    exit 1
}
Write-Host ('  supervisor      : {0}' -f $supervisor)
Write-Host ('  proyecto        : {0}' -f $script:Root)
Write-Host ('  usuario         : {0}\{1}' -f $env:USERDOMAIN, $env:USERNAME)
Write-Host ('  nombre de tarea : {0}' -f $TaskName)
Write-Host ('  disparador      : al iniciar sesion')
Write-Host ('  puerto web      : {0}' -f $HttpPort)
Write-Host ''

# --- 2. Elegir interprete ------------------------------------------------
$pwshCmd = Get-Command pwsh.exe -ErrorAction SilentlyContinue
$psCmd = Get-Command powershell.exe -ErrorAction SilentlyContinue
if ($pwshCmd) {
    $exe = $pwshCmd.Source
} elseif ($psCmd) {
    $exe = $psCmd.Source
} else {
    Write-Host 'ERROR: no se encontro PowerShell.' -ForegroundColor Red
    exit 1
}
Write-Host ('  interprete      : {0}' -f $exe)

$argLine = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass ' +
           ('-File "{0}" -HttpPort {1}' -f $supervisor, $HttpPort)
Write-Host ('  argumentos      : {0}' -f $argLine)
Write-Host ''

# --- 3. Estado actual de la tarea ---------------------------------------
$existente = $null
try {
    $existente = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
} catch { }
if ($existente) {
    Write-Host ('  AVISO: la tarea ya existe (estado: {0}).' -f $existente.State) -ForegroundColor Yellow
    Write-Host '         La instalacion es idempotente: se reemplazara, no se duplicara.' -ForegroundColor Yellow
} else {
    Write-Host '  la tarea NO existe todavia.' -ForegroundColor DarkGray
}
Write-Host ''

# --- 4. Plan -------------------------------------------------------------
Write-Host '  PLAN:'
Write-Host '    Accion  : ejecutar el supervisor USB del proyecto'
Write-Host '    Trigger : al iniciar sesion del usuario actual'
Write-Host '    Nivel   : limitado (SIN privilegios de administrador)'
Write-Host '    Duplicad: MultipleInstances = IgnoreNew (una sola instancia)'
Write-Host '    Efecto  : al conectar la ESP32-CAM arranca la web y abre el navegador'
Write-Host '    NO hace : flashear, enviar comandos serie, activar GPIO4, iniciar camara'
Write-Host ''

if (-not $ConfirmarInstalacion) {
    Write-Host '  MODO DRY-RUN — no se ha modificado nada en Windows.' -ForegroundColor Yellow
    Write-Host ''
    Write-Host '  Para instalar de verdad, ejecuta EXACTAMENTE:' -ForegroundColor Cyan
    Write-Host ''
    Write-Host ('    .\scripts\install_usb_autostart.ps1 -ConfirmarInstalacion') -ForegroundColor White
    Write-Host ''
    Write-Host '  Para desinstalar:' -ForegroundColor Cyan
    Write-Host ('    .\scripts\uninstall_usb_autostart.ps1 -ConfirmarDesinstalacion') -ForegroundColor White
    Write-Host ''
    exit 0
}

# --- 5. Instalacion real -------------------------------------------------
Write-Host '  Instalando la tarea...' -ForegroundColor Cyan

$action = New-ScheduledTaskAction -Execute $exe -Argument $argLine -WorkingDirectory $script:Root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User ("{0}\{1}" -f $env:USERDOMAIN, $env:USERNAME)
$principal = New-ScheduledTaskPrincipal `
    -UserId ("{0}\{1}" -f $env:USERDOMAIN, $env:USERNAME) `
    -LogonType Interactive `
    -RunLevel Limited

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 2 `
    -RestartInterval (New-TimeSpan -Minutes 1)

try {
    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Principal $principal `
        -Settings $settings `
        -Description 'SDD-P5.3: al conectar la ESP32-CAM por USB arranca la web local (localhost:8000). No flashea, no envia comandos serie, no activa GPIO4.' `
        -Force | Out-Null
} catch {
    Write-Host ("ERROR al registrar la tarea: {0}" -f $_) -ForegroundColor Red
    Write-Host '  Comprueba que el Programador de tareas este disponible.' -ForegroundColor Red
    exit 2
}

Write-Host ''
$t = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($t) {
    Write-Host '  TAREA INSTALADA' -ForegroundColor Green
    Write-Host ('    nombre : {0}' -f $t.TaskName)
    Write-Host ('    estado : {0}' -f $t.State)
    Write-Host ('    accion : {0}' -f $t.Actions[0].Execute)
    Write-Host ('    args   : {0}' -f $t.Actions[0].Arguments)
} else {
    Write-Host '  AVISO: no se pudo confirmar la tarea tras registrarla.' -ForegroundColor Yellow
}
Write-Host ''
Write-Host '  Puedes probarla ahora sin reiniciar sesion:' -ForegroundColor Cyan
Write-Host ('    Start-ScheduledTask -TaskName "{0}"' -f $TaskName) -ForegroundColor White
Write-Host ''
Write-Host '  Log del supervisor:' -ForegroundColor Cyan
Write-Host ('    {0}' -f (Join-Path $stateDir 'usb_autostart.jsonl')) -ForegroundColor White
Write-Host ''
exit 0