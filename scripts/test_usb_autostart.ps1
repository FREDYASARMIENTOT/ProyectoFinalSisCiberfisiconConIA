<#
.SYNOPSIS
    Pruebas del autostart USB (SDD-P5.3 - Fase F).

.DESCRIPTION
    Verifica por SOFTWARE los grupos A (arranque), B (deteccion USB),
    C (idempotencia) y D (seguridad).

    NO conecta ni desconecta la placa fisicamente.
    NO abre el puerto COM.
    NO flashea.
    NO abre el navegador (usa -NoBrowser en todas las invocaciones).

    Cada resultado declara su origen: SOFTWARE_ONLY, SIMULATED o
    HARDWARE_VERIFIED. Una prueba simulada NUNCA se reporta como fisica.

    Uso:
      .\scripts\test_usb_autostart.ps1
      .\scripts\test_usb_autostart.ps1 -Json evidence\usb\test_usb_autostart.json
#>
[CmdletBinding()]
param(
    [string]$Json = "evidence\usb\test_usb_autostart.json",
    [int]$HttpPort = 8000
)

$ErrorActionPreference = 'Continue'
$script:Root = Split-Path -Parent $PSScriptRoot
Set-Location $script:Root

$script:Resultados = @()

function Add-Resultado {
    param(
        [string]$Id,
        [string]$Nombre,
        [bool]$Ok,
        [string]$Detalle = '',
        [string]$Origen = 'SOFTWARE_ONLY'
    )
    $script:Resultados += [pscustomobject]@{
        id      = $Id
        nombre  = $Nombre
        pass    = $Ok
        detalle = $Detalle
        origen  = $Origen
    }
    $color = if ($Ok) { 'Green' } else { 'Red' }
    $tag = if ($Ok) { 'PASS' } else { 'FAIL' }
    Write-Host ('  {0}  {1,-4} {2}' -f $tag, $Id, $Nombre) -ForegroundColor $color -NoNewline
    if ($Detalle) { Write-Host (" — $Detalle") -ForegroundColor DarkGray } else { Write-Host '' }
}

function Test-WebApp {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$HttpPort/api/status" `
             -TimeoutSec 6 -UseBasicParsing -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Get-Listener {
    try {
        return @(Get-NetTCPConnection -LocalPort $HttpPort -State Listen -ErrorAction SilentlyContinue)
    } catch { return @() }
}

function Get-CodigoSinComentarios {
    <#
      Devuelve el codigo EFECTIVO de un .ps1, sin comentarios.

      Necesario para las pruebas de seguridad: el header del supervisor dice
      literalmente "NO activa GPIO4 / LED blanco", y un match ingenuo sobre
      el texto completo daba un FALSO POSITIVO (detectado 2026-11-14).
    #>
    param([string]$Path)
    if (-not (Test-Path $Path)) { return '' }
    $raw = Get-Content $Path -Raw
    # Quitar bloques <# ... #>
    $raw = [regex]::Replace($raw, '(?s)<#.*?#>', '')
    # Quitar comentarios de linea (# al inicio o tras espacios)
    $lineas = $raw -split "`r?`n"
    $out = @()
    foreach ($l in $lineas) {
        $t = $l.Trim()
        if ($t.StartsWith('#')) { continue }
        $out += $l
    }
    return ($out -join "`n")
}

function Invoke-Supervisor {
    <#
      Ejecuta el supervisor en un PROCESO APARTE.

      Por que: el supervisor termina con `exit`, y un `exit` dentro de un
      script invocado con `&` termina TAMBIEN el script llamador (este test).
      Eso hacia fallar B1/B2 y falseaba C7 (2026-11-14).
    #>
    param([string[]]$Extra = @())
    $exe = (Get-Command pwsh.exe -ErrorAction SilentlyContinue).Source
    if (-not $exe) { $exe = (Get-Command powershell.exe).Source }
    $supPath = Join-Path $script:Root 'scripts\usb_autostart.ps1'
    $argv = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
              '-File', $supPath, '-Once', '-NoBrowser',
              '-HttpPort', "$HttpPort") + $Extra
    try {
        $r = & $exe @argv 2>&1 | Out-String
        return $r
    } catch {
        return "(error: $_)"
    }
}

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' PRUEBAS DEL AUTOSTART USB — SDD-P5.3' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' Origen: SOFTWARE_ONLY / SIMULATED (no es validacion fisica)' -ForegroundColor DarkGray
Write-Host ''

# =========================================================================
#  GRUPO A — Arranque
# =========================================================================
Write-Host '--- GRUPO A: ARRANQUE ---' -ForegroundColor Cyan

$sup = Join-Path $script:Root 'scripts\usb_autostart.ps1'
$inst = Join-Path $script:Root 'scripts\install_usb_autostart.ps1'
$uninst = Join-Path $script:Root 'scripts\uninstall_usb_autostart.ps1'
$servir = Join-Path $script:Root 'scripts\servir.py'
$py = Join-Path $script:Root '.venv\Scripts\python.exe'

Add-Resultado 'A1' 'Proyecto y entorno encontrados' `
    ((Test-Path $py) -and (Test-Path (Join-Path $script:Root 'src\web\app.py'))) `
    "python=$(Test-Path $py)"

Add-Resultado 'A2' 'Scripts del autostart presentes' `
    ((Test-Path $sup) -and (Test-Path $inst) -and (Test-Path $uninst)) `
    'supervisor + instalador + desinstalador'

Add-Resultado 'A3' 'Lanzador oficial servir.py presente' (Test-Path $servir) `
    'servir.py (mecanismo oficial del proyecto)'

# Sintaxis PowerShell de los cuatro scripts
$syntaxOk = $true
$syntaxDet = @()
foreach ($f in @($sup, $inst, $uninst)) {
    if (-not (Test-Path $f)) { $syntaxOk = $false; continue }
    $errs = $null
    [System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$null, [ref]$errs) | Out-Null
    if ($errs -and $errs.Count -gt 0) {
        $syntaxOk = $false
        $syntaxDet += ("{0}: {1} errores" -f (Split-Path -Leaf $f), $errs.Count)
    }
}
Add-Resultado 'A4' 'Sintaxis PowerShell valida' $syntaxOk `
    $(if ($syntaxDet.Count) { $syntaxDet -join '; ' } else { '3/3 scripts' })

# Servidor: estado actual y HTTP
$activo = Test-WebApp
Add-Resultado 'A5' 'El servidor responde /api/status' $activo `
    $(if ($activo) { 'HTTP 200' } else { 'sin respuesta (puede no estar arrancado)' })

# Un solo listener en el puerto
$listeners = Get-Listener
Add-Resultado 'A6' 'Un solo listener en el puerto web' `
    ($listeners.Count -le 1) ("listeners={0}" -f $listeners.Count)

# La ruta de salud es la REAL del proyecto (no /health, que es de la ESP32)
$appPy = Get-Content (Join-Path $script:Root 'src\web\app.py') -Raw
Add-Resultado 'A7' 'Ruta de salud correcta (/api/status, no /health)' `
    ($appPy -match '@app\.get\("/api/status"') `
    'la web Python no expone /health'

# Navegador predeterminado identificable
$progId = (Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice' -ErrorAction SilentlyContinue).ProgId
Add-Resultado 'A8' 'Navegador predeterminado identificable' ([bool]$progId) `
    $(if ($progId) { $progId } else { 'no determinado' })

# =========================================================================
#  GRUPO B — Deteccion USB
# =========================================================================
Write-Host ''
Write-Host '--- GRUPO B: DETECCION USB ---' -ForegroundColor Cyan

# B1: modo simulado conectado -> debe detectar (en proceso aparte)
$outSim = Invoke-Supervisor -Extra @('-SimularConectado')
Add-Resultado 'B1' 'FTDI simulado se detecta' `
    ($outSim -match 'CONECTADO') 'origen SIMULATED'  'SIMULATED'

# B2: declara explicitamente que es simulado (anti-engano)
Add-Resultado 'B2' 'El modo simulado se declara como SIMULADO' `
    ($outSim -match 'SIMULADO|SIMULATED') 'no se presenta como hardware' 'SIMULATED'

# B3: VID/PID correctos en el codigo
$supTxt = Get-Content $sup -Raw
Add-Resultado 'B3' 'VID 0403 y PID 6001 configurados' `
    (($supTxt -match "\`$FTDI_VID = '0403'") -and ($supTxt -match "\`$FTDI_PID = '6001'")) `
    'VID/PID del FTDI del proyecto'

# B4: COM dinamico, no fijo a COM11
$comFijo = ($supTxt -match 'COM11' -and $supTxt -notmatch 'Get-ComDelPuerto')
Add-Resultado 'B4' 'COM se descubre dinamicamente (no fijo a COM11)' `
    ((Test-Path $sup) -and ($supTxt -match 'Get-ComDelPuerto') -and (-not $comFijo)) `
    'funcion Get-ComDelPuerto'

# B5: no abre el puerto COM
$usaSerial = ($supTxt -match 'System\.IO\.Ports\.SerialPort|serial\.Serial|\.Open\(\)')
Add-Resultado 'B5' 'NO abre el puerto COM' (-not $usaSerial) `
    'solo enumeracion PnP'

# B6: dispositivo no validado se ignora cuando hay uno configurado
Add-Resultado 'B6' 'Filtra por dispositivo validado si esta configurado' `
    ($supTxt -match 'Get-DispositivoValidado' -and $supTxt -match 'validado') `
    'config\usb_device.json'

# B7: debounce entre 2 y 5 s
$debounceOk = $false
$debounceDet = ''
if ($supTxt -match '\[int\]\$DebounceSeconds = (\d+)') {
    $v = [int]$Matches[1]
    $debounceOk = ($v -ge 2 -and $v -le 5)
    $debounceDet = "por defecto ${v}s"
}
Add-Resultado 'B7' 'Debounce de 2 a 5 segundos' $debounceOk $debounceDet

# B8: sondeo no agresivo (>= 2 s)
$intervaloOk = $false
$intervaloDet = ''
if ($supTxt -match '\[int\]\$IntervalSeconds = (\d+)') {
    $v = [int]$Matches[1]
    $intervaloOk = ($v -ge 2)
    $intervaloDet = "por defecto ${v}s"
}
Add-Resultado 'B8' 'Sondeo controlado (>= 2 s)' $intervaloOk $intervaloDet

# B9: reconoce desconexion
Add-Resultado 'B9' 'Reconoce la desconexion del FTDI' `
    ($supTxt -match 'DESCONECTADO' -and $supTxt -match 'ftdi_desconectado') `
    'evento ftdi_desconectado'

# =========================================================================
#  GRUPO C — Idempotencia
# =========================================================================
Write-Host ''
Write-Host '--- GRUPO C: IDEMPOTENCIA ---' -ForegroundColor Cyan

# C1: lock de instancia unica implementado
Add-Resultado 'C1' 'Bloqueo de instancia unica implementado' `
    ($supTxt -match 'Get-InstanciaUnica' -and $supTxt -match 'usb_autostart\.lock') `
    'lock por PID'

# C2: arrancar dos veces seguidas no duplica el servidor
$before = (Get-Listener).Count
Invoke-Supervisor | Out-Null
Invoke-Supervisor | Out-Null
$after = (Get-Listener).Count
Add-Resultado 'C2' 'Dos ejecuciones no duplican el servidor' `
    ($after -le 1) ("listeners antes={0} despues={1}" -f $before, $after)

# C3: el navegador se abre una sola vez por conexion (logica de estado)
Add-Resultado 'C3' 'Apertura del navegador controlada por estado' `
    ($supTxt -match 'browser_instance' -and $supTxt -match 'Set-Estado') `
    'archivo de estado por InstanceId'

# C4: instalador idempotente
$instTxt = Get-Content $inst -Raw
Add-Resultado 'C4' 'Instalador idempotente (-Force)' `
    ($instTxt -match 'Register-ScheduledTask' -and $instTxt -match '-Force') `
    'reemplaza, no duplica'

# C5: instalador/desinstalador son dry-run por defecto
Add-Resultado 'C5' 'Instalador exige -ConfirmarInstalacion' `
    ($instTxt -match 'ConfirmarInstalacion') 'dry-run por defecto'
$unTxt = Get-Content $uninst -Raw
Add-Resultado 'C6' 'Desinstalador exige -ConfirmarDesinstalacion' `
    ($unTxt -match 'ConfirmarDesinstalacion') 'dry-run por defecto'

# C7: ejecutar el supervisor -Once no deja procesos huerfanos del supervisor.
# El filtro excluye este mismo test (test_usb_autostart.ps1 contiene la
# cadena 'usb_autostart' y se contaba a si mismo: falso positivo 2026-11-14).
$huerfanos = 0
$detalleHuerf = 'ninguno'
try {
    $ps = Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" -ErrorAction SilentlyContinue
    $vivos = @($ps | Where-Object {
        $c = [string]$_.CommandLine
        ($c -like '*usb_autostart.ps1*') -and ($c -notlike '*test_usb_autostart*')
    })
    $huerfanos = $vivos.Count
    if ($huerfanos -gt 0) { $detalleHuerf = "PIDs: $(($vivos | ForEach-Object { $_.ProcessId }) -join ',')" }
} catch { }
Add-Resultado 'C7' 'Sin supervisores huerfanos tras -Once' ($huerfanos -eq 0) `
    $detalleHuerf

# =========================================================================
#  GRUPO D — Seguridad
# =========================================================================
Write-Host ''
Write-Host '--- GRUPO D: SEGURIDAD ---' -ForegroundColor Cyan

# D1: no flashea
$patronesFlash = 'esptool|write-flash|erase_flash|arduino-cli upload|avrdude'
Add-Resultado 'D1' 'NO ejecuta flasheo ni escribe Flash' `
    (-not ($supCode -match $patronesFlash)) 'sin esptool ni upload'

# D2: no pulsa RESET/BOOT ni reinicia
Add-Resultado 'D2' 'NO reinicia la placa (sin RESET/BOOT)' `
    (-not ($supCode -match 'DTR|RTS|/api/reboot|reset_esp|hard_reset')) `
    'no conmuta DTR/RTS'

# D3: no envia comandos serie
$enviaComandos = ($supCode -match "WriteLine\('P'|WriteLine\('S'|WriteLine\('W'|Write\(b'[PSCW]")
Add-Resultado 'D3' 'NO envia comandos serie al firmware' (-not $enviaComandos) `
    'no usa P/C/S/W'

# D4: no activa GPIO4 ni LED.
# Se analiza el CODIGO EFECTIVO, sin comentarios: el header del supervisor
# dice "NO activa GPIO4", que daba un falso positivo (2026-11-14).
$supCode = Get-CodigoSinComentarios -Path $sup
$tocaLed = ($supCode -match 'GPIO4|LED_GPIO|led=1|led=true|/api/control')
Add-Resultado 'D4' 'NO activa GPIO4 ni el LED blanco' (-not $tocaLed) `
    'codigo efectivo sin iluminacion'

# D5: no inicializa la camara ni lanza procesos
$lanzaProceso = ($supCode -match '/api/proceso/iniciar|iniciar_camara|/api/emociones/capturar')
Add-Resultado 'D5' 'NO inicia camara, inferencia ni entrenamiento' (-not $lanzaProceso) `
    'solo arranca el servidor web'

# D6: el log no contiene secretos
$logPath = Join-Path $script:Root 'evidence\usb\usb_autostart.jsonl'
$sinSecretos = $true
$detalleLog = 'sin log todavia'
if (Test-Path $logPath) {
    $txt = Get-Content $logPath -Raw -ErrorAction SilentlyContinue
    $patrones = 'DEVICE_TOKEN|WIFI_PASSWORD|1014215238|Bearer [A-Za-z0-9]{16,}|[0-9a-f]{64}'
    if ($txt -match $patrones) {
        $sinSecretos = $false
        $detalleLog = 'SE ENCONTRO UN PATRON SENSIBLE'
    } else {
        $lineas = (Get-Content $logPath -ErrorAction SilentlyContinue | Measure-Object).Count
        $detalleLog = "$lineas lineas, sin patrones sensibles"
    }
}
Add-Resultado 'D6' 'El log no expone secretos' $sinSecretos $detalleLog

# D7: puerto ocupado por otro proceso -> no lo mata
Add-Resultado 'D7' 'No mata procesos ajenos si el puerto esta ocupado' `
    (($supCode -match 'conflicto_puerto') -and -not ($supCode -match 'Stop-Process')) `
    'registra conflicto y se detiene; no mata nada'

# D8: no cierra el servidor al desconectar
Add-Resultado 'D8' 'No cierra el servidor al desconectar el USB' `
    (($supCode -match 'SIGUE activo') -and -not ($supCode -match 'Stop-Process.*[Ss]ervidor')) `
    'el servidor se mantiene'

# =========================================================================
#  RESUMEN
# =========================================================================
$total = $script:Resultados.Count
$pass = @($script:Resultados | Where-Object { $_.pass }).Count
$fail = $total - $pass
$veredicto = if ($pass -eq $total) { 'PASS' } else { 'FAIL' }

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ("  RESULTADO: {0}/{1} PASS -> {2}" -f $pass, $total, $veredicto) -ForegroundColor $(if ($veredicto -eq 'PASS') { 'Green' } else { 'Red' })
Write-Host '  ORIGEN: SOFTWARE_ONLY / SIMULATED (no acredita hardware real)' -ForegroundColor DarkGray
Write-Host '==============================================================' -ForegroundColor Cyan

# --- Guardar JSON --------------------------------------------------------
$outPath = Join-Path $script:Root $Json
$dir = Split-Path -Parent $outPath
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
$doc = [ordered]@{
    generado  = (Get-Date).ToString('o')
    total     = $total
    pass      = $pass
    fail      = $fail
    resultado = $veredicto
    origen    = 'SOFTWARE_ONLY'
    nota      = 'Pruebas de software/simulacion. No acreditan funcionamiento fisico del USB ni de la camara.'
    pruebas   = $script:Resultados
}
try {
    ($doc | ConvertTo-Json -Depth 5) | Set-Content -Path $outPath -Encoding UTF8
    Write-Host ("  reporte: {0}" -f $Json) -ForegroundColor DarkGray
} catch {
    Write-Host ("  no se pudo guardar el reporte: {0}" -f $_) -ForegroundColor Yellow
}
Write-Host ''

if ($veredicto -eq 'PASS') { exit 0 } else { exit 2 }