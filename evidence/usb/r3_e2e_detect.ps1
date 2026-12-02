# Test TEMPORAL end-to-end de deteccion (sin CIM). Extrae del supervisor real
# (scripts/usb_autostart.ps1) las funciones Get-PnpDevicesNoCim, Get-FtdiDevices
# y Get-ComDelPuerto con conteo de llaves y confirma que con la ESP32-CAM presente
# devuelve la instancia USB + el puerto COM real, sin colgarse.
$ErrorActionPreference = 'Stop'
$f = 'D:\Proyectos\ProyectoFinalSisCiberfisiconConIA\scripts\usb_autostart.ps1'
$raw = Get-Content $f -Raw

function Extract-Func([string]$startLine, [string]$endLine) {
    # devuelve el cuerpo desde $startLine hasta el '}' que cierra (indice 0).
    $si = $raw.IndexOf($startLine)
    if ($si -lt 0) { return $null }
    $brace = $raw.IndexOf('{', $si)
    $depth = 1
    $i = $brace + 1
    while ($i -lt $raw.Length -and $depth -gt 0) {
        if ($raw[$i] -eq '{') { $depth++ }
        elseif ($raw[$i] -eq '}') { $depth-- }
        $i++
    }
    # incluye el '}' final -> texto cerrado
    return $raw.Substring($si, $i - $si)
}

$bodies = @()
# clase C# y Add-Type (para el tipo DshR3Primitives con PnpDevices)
# captura del bloque C# ($src = @' ... '@) por IndexOf, sin enums de regex.
$marker = '$src = @'''
$csStart0 = $raw.IndexOf($marker)
if ($csStart0 -lt 0) { Write-Host 'NO_C'; exit 3 }
$csStart = $csStart0 + $marker.Length
$csEnd = $raw.IndexOf("'@", $csStart)
if ($csEnd -lt 0) { Write-Host 'NO_C'; exit 3 }
$cs = $raw.Substring($csStart, $csEnd - $csStart)
Add-Type -TypeDefinition $cs -ErrorAction Stop
function Invoke-R3Static {
    param([string]$Method, [object[]]$Argumentos = @())
    $tipo = [System.AppDomain]::CurrentDomain.GetAssemblies() | ForEach-Object { $_.GetType('DshR3Primitives') } | Where-Object { $_ } | Select-Object -First 1
    return $tipo.GetMethod($Method).Invoke($null, $Argumentos)
}
$helper = Extract-Func 'function Get-PnpDevicesNoCim {' $null
if (-not $helper) { Write-Host 'NO_HELPER'; exit 3 }
. ([scriptblock]::Create($helper))

$script:SimularConectado = $false
$script:FTDI_VID = 'VID_0403'
$script:FTDI_PID = 'PID_6001'

$g1 = Extract-Func 'function Get-FtdiDevices {' $null
$g2 = Extract-Func 'function Get-ComDelPuerto {' $null
if (-not $g1 -or -not $g2) { Write-Host 'NO_GETTERS'; exit 3 }
. ([scriptblock]::Create($g1))
. ([scriptblock]::Create($g2))

$sw=[System.Diagnostics.Stopwatch]::StartNew()
$devs = @(Get-FtdiDevices)
$sw.Stop()
"Get-FtdiDevices: n=$($devs.Count)  ms=$($sw.ElapsedMilliseconds)"
$devs | ForEach-Object { "   dev: ID=$($_.InstanceId) COM=$($_.Com) desc=$($_.Description) status=$($_.Status)" }
if ($devs.Count -eq 0) { Write-Host 'FALLO: sin FTDI detectado'; exit 2 }
$inst = $devs[0].InstanceId
$com = Get-ComDelPuerto -InstanceId $inst
"Get-ComDelPuerto('$inst') => '$com'"
if ($com -notmatch '^COM\d+$' -and $com -ne 'COM_SIM') { Write-Host "FALLO: COM inesperado '$com'"; exit 2 }
"OK_COM=$com"
exit 0
