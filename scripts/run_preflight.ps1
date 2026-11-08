#Requires -Version 7.0
<#
.SYNOPSIS
    Verificacion previa (preflight) del entorno antes de compilar o ejecutar el sistema.

.DESCRIPTION
    Comprueba de forma solo lectura: PowerShell, Python y paquetes, entorno virtual,
    toolchain de Arduino/ESP32, firmware, puertos COM, red y espacio en disco.
    Cada comprobacion se clasifica como PASS, WARN, FAIL o BLOCKED.

    Codigos de salida:
      0 = sin fallos (puede haber advertencias)
      1 = al menos un FAIL
      2 = entorno incompleto pero sin fallos (solo BLOCKED/WARN)

.PARAMETER Strict
    Convierte las advertencias en fallos.

.EXAMPLE
    .\scripts\run_preflight.ps1
    .\scripts\run_preflight.ps1 -Strict
#>
[CmdletBinding()]
param(
    [Parameter()][switch]$Strict,
    [Parameter()][string]$OutDir = (Join-Path $PSScriptRoot '..\evidence\environment')
)

$ErrorActionPreference = 'Continue'
$results = [System.Collections.Generic.List[object]]::new()

function Add-Check {
    param(
        [string]$Area,
        [string]$Check,
        [ValidateSet('PASS', 'WARN', 'FAIL', 'BLOCKED', 'NOT TESTED')][string]$Status,
        [string]$Detail
    )
    $results.Add([pscustomobject]@{ Area = $Area; Check = $Check; Status = $Status; Detail = $Detail })
}

$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Push-Location $root
try {
    # 1. PowerShell
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        Add-Check 'Sistema' 'PowerShell 7+' 'PASS' "$($PSVersionTable.PSVersion)"
    }
    else {
        Add-Check 'Sistema' 'PowerShell 7+' 'FAIL' "Version detectada $($PSVersionTable.PSVersion); se requiere 7+"
    }

    # 2. Estructura
    $required = @('spec', 'scripts', 'python', 'firmware', 'tests', 'evidence', 'docs')
    $missing = $required | Where-Object { -not (Test-Path (Join-Path $root $_)) }
    if ($missing.Count -eq 0) {
        Add-Check 'Proyecto' 'Estructura de carpetas' 'PASS' 'Todas las carpetas base existen'
    }
    else {
        Add-Check 'Proyecto' 'Estructura de carpetas' 'FAIL' "Faltan: $($missing -join ', ')"
    }

    # 3. Git
    if (Test-Path (Join-Path $root '.git')) {
        Add-Check 'Proyecto' 'Repositorio Git' 'PASS' 'Repositorio inicializado'
    }
    else {
        Add-Check 'Proyecto' 'Repositorio Git' 'WARN' 'Sin repositorio Git en la raiz'
    }

    # 4. Python
    $py = Get-Command python -ErrorAction SilentlyContinue
    if ($py) {
        $pyVer = (& python --version 2>&1) -join ' '
        $ok = $pyVer -match 'Python 3\.(1[0-9]|[89])'
        Add-Check 'Python' 'Interprete Python' $(if ($ok) { 'PASS' } else { 'WARN' }) "$pyVer ($($py.Source))"
    }
    else {
        Add-Check 'Python' 'Interprete Python' 'FAIL' 'python no esta en PATH'
    }

    # 5. Entorno virtual
    $venv = Join-Path $root '.venv'
    if (Test-Path (Join-Path $venv 'Scripts\python.exe')) {
        Add-Check 'Python' 'Entorno virtual .venv' 'PASS' $venv
        $venvPy = Join-Path $venv 'Scripts\python.exe'
    }
    else {
        Add-Check 'Python' 'Entorno virtual .venv' 'WARN' 'No existe .venv; se creara en la fase de implementacion'
        $venvPy = $null
    }

    # 6. Paquetes Python
    $probe = if ($venvPy) { $venvPy } else { 'python' }
    $pkgCode = @'
import importlib.util, sys
mods = {"cv2":"opencv", "numpy":"numpy", "serial":"pyserial", "fastapi":"fastapi",
        "uvicorn":"uvicorn", "requests":"requests", "cv2.face":"opencv-contrib (LBPH)"}
missing = [label for mod, label in mods.items() if importlib.util.find_spec(mod.split(".")[0]) is None]
if "cv2" in sys.modules or importlib.util.find_spec("cv2"):
    try:
        import cv2
        if not hasattr(cv2, "face"):
            missing.append("opencv-contrib (LBPH)")
    except Exception:
        pass
print("MISSING:" + ",".join(sorted(set(missing))))
'@
    $pkgOut = (& $probe -c $pkgCode 2>&1) -join ' '
    if ($pkgOut -match 'MISSING:\s*$') {
        Add-Check 'Python' 'Paquetes requeridos' 'PASS' 'cv2 + face, numpy, pyserial, fastapi, uvicorn, requests'
    }
    else {
        Add-Check 'Python' 'Paquetes requeridos' 'WARN' ($pkgOut -replace 'MISSING:', 'Faltan: ')
    }

    # 7. Toolchain Arduino
    $cli = Get-Command arduino-cli -ErrorAction SilentlyContinue
    if ($cli) {
        $ver = (& arduino-cli version 2>&1 | Select-Object -First 1) -join ''
        Add-Check 'Firmware' 'arduino-cli' 'PASS' "$ver ($($cli.Source))"
    }
    else {
        Add-Check 'Firmware' 'arduino-cli' 'BLOCKED' 'No instalado/en PATH; se instalara de forma local en tools/'
    }

    $esp32Dir = Join-Path $env:LOCALAPPDATA 'Arduino15\packages\esp32\hardware\esp32'
    if (Test-Path $esp32Dir) {
        $vers = (Get-ChildItem $esp32Dir -Directory | Select-Object -ExpandProperty Name) -join ', '
        Add-Check 'Firmware' 'Nucleo ESP32' 'PASS' "Instalado: $vers"
    }
    else {
        Add-Check 'Firmware' 'Nucleo ESP32' 'BLOCKED' 'No hay nucleo esp32 en Arduino15'
    }

    $sketch = Join-Path $root 'firmware\esp32cam\esp32cam.ino'
    if (Test-Path $sketch) {
        Add-Check 'Firmware' 'Sketch ESP32-CAM' 'PASS' $sketch
    }
    else {
        Add-Check 'Firmware' 'Sketch ESP32-CAM' 'BLOCKED' 'Aun no existe firmware/esp32cam/esp32cam.ino'
    }

    # 8. Puertos COM
    $comPorts = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'COM\d+' } |
        ForEach-Object { [regex]::Match($_.Name, 'COM\d+').Value } |
        Sort-Object -Unique)
    if ($comPorts.Count -eq 0) {
        Add-Check 'Hardware' 'Puertos COM' 'WARN' 'Ningun puerto COM presente'
    }
    elseif ($comPorts.Count -eq 1) {
        Add-Check 'Hardware' 'Puertos COM' 'WARN' "Solo $($comPorts[0]); identidad de placa sin confirmar"
    }
    else {
        Add-Check 'Hardware' 'Puertos COM' 'WARN' "Varios puertos: $($comPorts -join ', '); requiere seleccion explicita"
    }

    # 9. Red
    $usable = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notmatch '^127\.' -and $_.IPAddress -notmatch '^169\.254\.' })
    if ($usable.Count -gt 0) {
        Add-Check 'Red' 'IPv4 utilizable' 'PASS' (($usable | ForEach-Object { "$($_.InterfaceAlias)=$($_.IPAddress)" }) -join '; ')
    }
    else {
        Add-Check 'Red' 'IPv4 utilizable' 'WARN' 'Solo direcciones APIPA/loopback; sin LAN operativa'
    }

    # 10. Disco
    $free = (Get-PSDrive -PSProvider FileSystem | Where-Object Name -eq 'D').Free
    if ($free -gt 5GB) {
        Add-Check 'Sistema' 'Espacio libre D:' 'PASS' "$([math]::Round($free / 1GB, 1)) GB"
    }
    else {
        Add-Check 'Sistema' 'Espacio libre D:' 'WARN' "$([math]::Round($free / 1GB, 1)) GB"
    }
}
finally {
    Pop-Location
}

# Salida
Write-Host '== Preflight del proyecto ==' -ForegroundColor Cyan
$results | Format-Table -AutoSize -Wrap

$counts = $results | Group-Object Status | ForEach-Object { "$($_.Name)=$($_.Count)" }
Write-Host ("Resumen: " + ($counts -join '  '))

$failed = @($results | Where-Object Status -eq 'FAIL')
if ($Strict) { $failed += @($results | Where-Object Status -eq 'WARN') }

# Evidencia
$OutFull = [System.IO.Path]::GetFullPath($OutDir)
New-Item -ItemType Directory -Force -Path $OutFull | Out-Null
$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz'
$lines = @("# Preflight - $stamp", "Raiz: $root", '')
$lines += ($results | Format-Table -AutoSize -Wrap | Out-String -Width 200).TrimEnd()
$lines += @('', "Resumen: $($counts -join '  ')")
$path = Join-Path $OutFull '11_preflight.txt'
$lines | Out-File -FilePath $path -Encoding utf8
Write-Host "Evidencia: $path" -ForegroundColor Green

if ($failed.Count -gt 0) { exit 1 }
$blocked = @($results | Where-Object Status -eq 'BLOCKED')
if ($blocked.Count -gt 0) { exit 2 }
exit 0
