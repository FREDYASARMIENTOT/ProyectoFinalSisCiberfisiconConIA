#Requires -Version 7.0
<#
.SYNOPSIS
    Inventario reproducible del entorno de desarrollo (Windows) para el proyecto
    Gemelo Digital de Reconocimiento y Seguimiento Facial con ESP32-CAM.

.DESCRIPTION
    Recopila informacion de solo lectura: sistema operativo, herramientas CLI,
    puertos COM, dispositivos USB, controladores serie, toolchain de Arduino,
    entorno Python, red y discos. Escribe evidencias en texto plano y un resumen
    JSON. No modifica configuracion del sistema ni escribe en dispositivos.

.PARAMETER OutputDir
    Carpeta donde se guardan las evidencias. Por defecto evidence/environment.

.EXAMPLE
    .\scripts\inventory.ps1
    .\scripts\inventory.ps1 -OutputDir .\evidence\environment\run-01
#>
[CmdletBinding()]
param(
    [Parameter()]
    [string]$OutputDir = (Join-Path $PSScriptRoot '..\evidence\environment')
)

$ErrorActionPreference = 'Stop'
$script:Warnings = [System.Collections.Generic.List[string]]::new()

function Write-Evidence {
    param(
        [Parameter(Mandatory)][string]$Name,
        [Parameter(Mandatory)][AllowEmptyCollection()][object[]]$Lines
    )
    $path = Join-Path $script:OutFull $Name
    $Lines | Out-File -FilePath $path -Encoding utf8
    Write-Verbose "Evidencia escrita: $path"
    return $path
}

function Get-ToolVersion {
    param([string]$Name, [string[]]$VersionArgs = @('--version'))
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $cmd) {
        return [pscustomobject]@{ Tool = $Name; Found = $false; Path = ''; Version = 'NOT FOUND' }
    }
    $version = ''
    try {
        $raw = & $cmd.Source @VersionArgs 2>&1
        $version = ($raw | Where-Object { $_ -match '\S' } | Select-Object -First 1)
        if ($version -isnot [string]) { $version = [string]$version }
        $version = $version.Trim()
    }
    catch {
        $version = "ERROR: $($_.Exception.Message)"
    }
    return [pscustomobject]@{
        Tool    = $Name
        Found   = $true
        Path    = $cmd.Source
        Version = $version
    }
}

# --- Preparacion -----------------------------------------------------------
$script:OutFull = [System.IO.Path]::GetFullPath($OutputDir)
New-Item -ItemType Directory -Force -Path $script:OutFull | Out-Null
$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz'
$hostName = [System.Net.Dns]::GetHostName()

Write-Host "== Inventario de entorno ==" -ForegroundColor Cyan
Write-Host "Salida: $script:OutFull"

# --- 1. Sistema operativo --------------------------------------------------
$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$bios = Get-CimInstance Win32_BIOS -ErrorAction SilentlyContinue

$systemLines = @(
    "# Inventario de sistema - $stamp",
    "Equipo              : $hostName",
    "SO                  : $($os.Caption)",
    "Version             : $($os.Version) (build $($os.BuildNumber))",
    "Arquitectura        : $($os.OSArchitecture)",
    "Fabricante          : $($cs.Manufacturer)",
    "Modelo              : $($cs.Model)",
    "BIOS                : $($bios.SMBIOSBIOSVersion)",
    "CPU                 : $($cpu.Name) ($($cpu.NumberOfCores) nucleos / $($cpu.NumberOfLogicalProcessors) hilos)",
    "RAM total (GB)      : $([math]::Round($cs.TotalPhysicalMemory / 1GB, 1))",
    "PowerShell          : $($PSVersionTable.PSVersion) ($($PSVersionTable.PSEdition))",
    "Cultura             : $((Get-Culture).Name)",
    "Zona horaria        : $((Get-TimeZone).Id)",
    "Usuario             : $env:USERNAME",
    "Directorio actual   : $(Get-Location)",
    "Directorio del script: $PSScriptRoot"
)
$systemFile = Write-Evidence -Name '00_system.txt' -Lines $systemLines

# --- 2. Herramientas CLI ---------------------------------------------------
$toolSpecs = @(
    @{ Name = 'python';          Args = @('--version') },
    @{ Name = 'py';              Args = @('--version') },
    @{ Name = 'pip';             Args = @('--version') },
    @{ Name = 'git';             Args = @('--version') },
    @{ Name = 'code';            Args = @('--version') },
    @{ Name = 'arduino-cli';     Args = @('version') },
    @{ Name = 'pio';             Args = @('--version') },
    @{ Name = 'esptool';         Args = @('version') },
    @{ Name = 'node';            Args = @('--version') },
    @{ Name = 'npm';             Args = @('--version') },
    @{ Name = 'ffmpeg';          Args = @('-version') },
    @{ Name = 'choco';           Args = @('--version') },
    @{ Name = 'winget';          Args = @('--version') }
)

$toolRows = foreach ($spec in $toolSpecs) { Get-ToolVersion -Name $spec.Name -VersionArgs $spec.Args }
$toolLines = @("# Herramientas CLI - $stamp", '')
$toolLines += ($toolRows | Format-Table -AutoSize | Out-String -Width 200).TrimEnd()
$toolLines += @('', '# Rutas resueltas', '')
$toolLines += ($toolRows | ForEach-Object { "{0,-14} : {1}" -f $_.Tool, $(if ($_.Found) { $_.Path } else { 'NO DISPONIBLE' }) })
$toolsFile = Write-Evidence -Name '01_tools.txt' -Lines $toolLines

# --- 3. Puertos serie ------------------------------------------------------
$comm = Get-ItemProperty 'HKLM:\HARDWARE\DEVICEMAP\SERIALCOMM' -ErrorAction SilentlyContinue
$commRows = @()
if ($comm) {
    $comm.PSObject.Properties |
        Where-Object { $_.Name -notmatch '^PS(Path|ParentPath|ChildName|Drive|Provider)$' } |
        ForEach-Object { $commRows += [pscustomobject]@{ Device = $_.Name; Port = $_.Value } }
}

$pnpPorts = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '\(COM\d+\)' } |
    Select-Object Name, DeviceID, PNPDeviceID, Status

$serialLines = @("# Puertos serie - $stamp", '')
$serialLines += '# Registro SERIALCOMM'
if ($commRows.Count -gt 0) {
    $serialLines += ($commRows | Format-Table -AutoSize | Out-String -Width 200).TrimEnd()
}
else {
    $serialLines += '(sin entradas en el registro SERIALCOMM)'
}
$serialLines += @('', '# Dispositivos PnP con puerto COM')
if ($pnpPorts) {
    $serialLines += ($pnpPorts | Format-List | Out-String -Width 200).TrimEnd()
}
else {
    $serialLines += '(ningun dispositivo PnP con puerto COM)'
    $script:Warnings.Add('No se detectaron puertos COM en el sistema.')
}
$serialFile = Write-Evidence -Name '02_serial_ports.txt' -Lines $serialLines

# --- 4. Dispositivos USB ---------------------------------------------------
$usb = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.Class -in @('USB', 'USBDevice', 'Ports') } |
    Select-Object Status, Class, FriendlyName, InstanceId |
    Sort-Object Class, FriendlyName

$usbLines = @("# Dispositivos USB y de puertos presentes - $stamp", '')
$usbLines += ($usb | Format-Table -AutoSize -Wrap | Out-String -Width 220).TrimEnd()
$usbFile = Write-Evidence -Name '03_usb_devices.txt' -Lines $usbLines

# --- 5. Controladores serie ------------------------------------------------
$drvLines = @("# Controladores de puerto serie instalados - $stamp", '')
try {
    $pnpOut = pnputil /enum-drivers 2>&1
    $blocks = ($pnpOut -join "`n") -split "`r?`n`r?`n"
    $drvRows = foreach ($b in $blocks) {
        if ($b -match 'ch34|cp210|ftdi|silab|usbser|prolific|wch') {
            [pscustomobject]@{
                Published = ([regex]::Match($b, '(?:Nombre publicado|Published Name)\s*:\s*(.+)')).Groups[1].Value.Trim()
                Original  = ([regex]::Match($b, '(?:Nombre original|Original Name)\s*:\s*(.+)')).Groups[1].Value.Trim()
                Provider  = ([regex]::Match($b, '(?:Proveedor|Provider)\s*:\s*(.+)')).Groups[1].Value.Trim()
            }
        }
    }
    if ($drvRows) { $drvLines += ($drvRows | Format-Table -AutoSize | Out-String -Width 200).TrimEnd() }
    else { $drvLines += '(no se encontraron controladores USB-serie conocidos)' }
}
catch {
    $drvLines += "ERROR al consultar pnputil: $($_.Exception.Message)"
    $script:Warnings.Add("pnputil fallo: $($_.Exception.Message)")
}
$driversFile = Write-Evidence -Name '04_serial_drivers.txt' -Lines $drvLines

# --- 6. Toolchain Arduino --------------------------------------------------
$arduino15 = Join-Path $env:LOCALAPPDATA 'Arduino15'
$esp32CoreDir = Join-Path $arduino15 'packages\esp32\hardware\esp32'
$arduinoLines = @("# Toolchain Arduino / ESP32 - $stamp", '')
$arduinoLines += "Arduino15 existe      : $(Test-Path $arduino15)  ($arduino15)"
$arduinoLines += "Arduino15/packages    : $(Test-Path (Join-Path $arduino15 'packages'))"
$arduinoLines += "Nucleo ESP32          : $(Test-Path $esp32CoreDir)"
if (Test-Path $esp32CoreDir) {
    $vers = Get-ChildItem $esp32CoreDir -Directory | Select-Object -ExpandProperty Name
    $arduinoLines += "Versiones instaladas  : $($vers -join ', ')"
}
$cfg = Join-Path $arduino15 'arduino-cli.yaml'
if (Test-Path $cfg) {
    $arduinoLines += @('', '# arduino-cli.yaml', (Get-Content $cfg | Out-String).TrimEnd())
}
$sketchbook = Join-Path $env:USERPROFILE 'Documents\Arduino'
$arduinoLines += "Sketchbook            : $sketchbook (existe: $(Test-Path $sketchbook))"
$arduinoFile = Write-Evidence -Name '05_arduino_toolchain.txt' -Lines $arduinoLines

# --- 7. Entorno Python -----------------------------------------------------
$pyCode = @'
import sys, platform, importlib.metadata as md
print("executable :", sys.executable)
print("version    :", sys.version.replace("\n", " "))
print("platform   :", platform.platform())
print("venv       :", sys.prefix != sys.base_prefix)
mods = ["opencv-python", "opencv-contrib-python", "numpy", "pyserial", "fastapi",
        "uvicorn", "python-docx", "pymupdf", "pillow", "scikit-learn", "requests",
        "esptool", "pytest", "flask"]
for m in mods:
    try:
        print(f"{m:24} : {md.version(m)}")
    except md.PackageNotFoundError:
        print(f"{m:24} : NOT INSTALLED")
'@
$pyOut = & python -c $pyCode 2>&1
$pyLines = @("# Entorno Python - $stamp", '') + ($pyOut | ForEach-Object { [string]$_ })
$pythonFile = Write-Evidence -Name '06_python_env.txt' -Lines $pyLines

# --- 8. Red ----------------------------------------------------------------
$adapters = Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object Status -eq 'Up'
$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notmatch '^127\.' }
$netLines = @("# Red - $stamp", '')
$netLines += '# Adaptadores activos'
$netLines += ($adapters | Select-Object Name, InterfaceDescription, LinkSpeed | Format-Table -AutoSize -Wrap | Out-String -Width 200).TrimEnd()
$netLines += @('', '# Direcciones IPv4')
$netLines += ($ips | Select-Object InterfaceAlias, IPAddress, PrefixLength | Format-Table -AutoSize | Out-String -Width 200).TrimEnd()
$netFile = Write-Evidence -Name '07_network.txt' -Lines $netLines

# --- 9. Discos -------------------------------------------------------------
$diskLines = @("# Discos - $stamp", '')
$diskLines += (Get-PSDrive -PSProvider FileSystem |
    Select-Object Name,
        @{ n = 'FreeGB'; e = { [math]::Round($_.Free / 1GB, 1) } },
        @{ n = 'UsedGB'; e = { [math]::Round($_.Used / 1GB, 1) } } |
    Format-Table -AutoSize | Out-String -Width 120).TrimEnd()
$diskFile = Write-Evidence -Name '08_disks.txt' -Lines $diskLines

# --- 10. Resumen JSON ------------------------------------------------------
$summary = [ordered]@{
    generated_at      = (Get-Date).ToString('o')
    host              = $hostName
    os                = "$($os.Caption) $($os.Version) build $($os.BuildNumber)"
    powershell        = [string]$PSVersionTable.PSVersion
    tools             = @($toolRows | ForEach-Object {
            [ordered]@{ tool = $_.Tool; found = $_.Found; path = $_.Path; version = $_.Version }
        })
    com_ports         = @($commRows | ForEach-Object { [ordered]@{ device = $_.Device; port = $_.Port } })
    usb_devices       = @($usb | ForEach-Object {
            [ordered]@{ status = $_.Status; class = $_.Class; name = $_.FriendlyName; instance_id = $_.InstanceId }
        })
    arduino15_present = (Test-Path $arduino15)
    esp32_core_present = (Test-Path $esp32CoreDir)
    esp32_core_versions = @(if (Test-Path $esp32CoreDir) { Get-ChildItem $esp32CoreDir -Directory | Select-Object -ExpandProperty Name })
    warnings          = @($script:Warnings)
    evidence_files    = @($systemFile, $toolsFile, $serialFile, $usbFile, $driversFile, $arduinoFile, $pythonFile, $netFile, $diskFile |
            ForEach-Object { [System.IO.Path]::GetFileName($_) })
}
$jsonPath = Join-Path $script:OutFull 'environment_summary.json'
$summary | ConvertTo-Json -Depth 6 | Out-File -FilePath $jsonPath -Encoding utf8
Write-Evidence -Name '09_summary.txt' -Lines @(
    "# Resumen de inventario - $stamp",
    "JSON: $jsonPath",
    '',
    ($summary | ConvertTo-Json -Depth 4)
) | Out-Null

# --- Salida por consola ----------------------------------------------------
Write-Host ''
$toolRows | Select-Object Tool, Found, Version | Format-Table -AutoSize
Write-Host "Puertos COM detectados: $((@($commRows | ForEach-Object { $_.Port }) -join ', '))"
if ($script:Warnings.Count -gt 0) {
    Write-Host 'Advertencias:' -ForegroundColor Yellow
    $script:Warnings | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
}
Write-Host "Evidencias en: $script:OutFull" -ForegroundColor Green
Write-Host "Resumen JSON : $jsonPath"
exit 0
