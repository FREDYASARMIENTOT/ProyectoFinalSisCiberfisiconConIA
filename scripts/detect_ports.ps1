#Requires -Version 7.0
<#
.SYNOPSIS
    Detecta y clasifica los puertos COM y el puente USB-UART de cada dispositivo.

.DESCRIPTION
    Enumera los puertos serie presentes, extrae VID/PID del identificador PnP,
    identifica el chip puente (CH340, CH343, CH9102, CP210x, FTDI, nativo Espressif)
    y el controlador asociado. NO asume que un puerto COM sea una ESP32: un puente
    USB-UART puede pertenecer a cualquier dispositivo.

    Con -Probe abre el puerto de forma breve para comprobar si esta ocupado y si
    emite datos. Esa apertura puede reiniciar la placa si el adaptador tiene
    auto-reset; usar solo con autorizacion.

.PARAMETER Probe
    Abre cada puerto 2 s a 115200 baudios y reporta bytes recibidos.

.PARAMETER RequireSingle
    Devuelve codigo 2 si no hay exactamente un puerto candidato. Pensado para
    usarse antes de flashear.

.PARAMETER OutDir
    Carpeta de evidencias. Por defecto evidence/environment.

.EXAMPLE
    .\scripts\detect_ports.ps1
    .\scripts\detect_ports.ps1 -Probe
    .\scripts\detect_ports.ps1 -RequireSingle
#>
[CmdletBinding()]
param(
    [Parameter()][switch]$Probe,
    [Parameter()][switch]$RequireSingle,
    [Parameter()][string]$OutDir = (Join-Path $PSScriptRoot '..\evidence\environment')
)

$ErrorActionPreference = 'Stop'

# Tabla de puentes USB-UART conocidos (VID:PID en mayusculas)
$bridgeMap = @{
    '1A86:7523' = @{ Chip = 'CH340'; Vendor = 'WCH' }
    '1A86:5523' = @{ Chip = 'CH341'; Vendor = 'WCH' }
    '1A86:7522' = @{ Chip = 'CH340K'; Vendor = 'WCH' }
    '1A86:55D4' = @{ Chip = 'CH9102'; Vendor = 'WCH' }
    '1A86:55D3' = @{ Chip = 'CH343'; Vendor = 'WCH' }
    '10C4:EA60' = @{ Chip = 'CP2102/CP210x'; Vendor = 'Silicon Labs' }
    '10C4:EA70' = @{ Chip = 'CP2105'; Vendor = 'Silicon Labs' }
    '0403:6001' = @{ Chip = 'FT232R'; Vendor = 'FTDI' }
    '0403:6015' = @{ Chip = 'FT231X'; Vendor = 'FTDI' }
    '0403:6010' = @{ Chip = 'FT2232'; Vendor = 'FTDI' }
    '303A:1001' = @{ Chip = 'USB nativo Espressif (JTAG/serie)'; Vendor = 'Espressif' }
    '303A:0002' = @{ Chip = 'USB nativo Espressif'; Vendor = 'Espressif' }
    '2341:0043' = @{ Chip = 'USB nativo Arduino'; Vendor = 'Arduino' }
}

function Get-VidPid {
    param([string]$InstanceId)
    if (-not $InstanceId) { return $null }
    $m = [regex]::Match($InstanceId, 'VID_([0-9A-Fa-f]{4}).*?PID_([0-9A-Fa-f]{4})')
    if ($m.Success) { return ("{0}:{1}" -f $m.Groups[1].Value.ToUpper(), $m.Groups[2].Value.ToUpper()) }
    return $null
}

$OutFull = [System.IO.Path]::GetFullPath($OutDir)
New-Item -ItemType Directory -Force -Path $OutFull | Out-Null

# Puertos presentes segun PnP
$ports = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '\(COM(?<n>\d+)\)' } |
    ForEach-Object {
        $portName = [regex]::Match($_.Name, 'COM\d+').Value
        $vidpid = Get-VidPid -InstanceId $_.PNPDeviceID
        $bridge = if ($vidpid -and $bridgeMap.ContainsKey($vidpid)) { $bridgeMap[$vidpid] } else { $null }

        [pscustomobject]@{
            Port        = $portName
            Device      = $_.Name
            VIDPID      = if ($vidpid) { $vidpid } else { 'n/d' }
            Bridge      = if ($bridge) { $bridge.Chip } else { 'Desconocido' }
            Vendor      = if ($bridge) { $bridge.Vendor } else { 'n/d' }
            Status      = $_.Status
            InstanceId  = $_.PNPDeviceID
        }
    } | Sort-Object Port

# Enriquecer con version de controlador
foreach ($p in $ports) {
    $dev = Get-CimInstance Win32_PnPSignedDriver -ErrorAction SilentlyContinue |
        Where-Object { $_.DeviceID -eq $p.InstanceId } | Select-Object -First 1
    if ($dev) {
        $p | Add-Member -NotePropertyName DriverVersion -NotePropertyValue $dev.DriverVersion -Force
        $p | Add-Member -NotePropertyName DriverProvider -NotePropertyValue $dev.DriverProviderName -Force
    }
    else {
        $p | Add-Member -NotePropertyName DriverVersion -NotePropertyValue 'n/d' -Force
        $p | Add-Member -NotePropertyName DriverProvider -NotePropertyValue 'n/d' -Force
    }
}

# Prueba opcional de apertura
$probeResults = @{}
if ($Probe) {
    foreach ($p in $ports) {
        $result = [ordered]@{ opened = $false; bytes = 0; error = ''; sample_hex = '' }
        try {
            $sp = [System.IO.Ports.SerialPort]::new($p.Port, 115200)
            $sp.ReadTimeout = 500
            $sp.DtrEnable = $false
            $sp.RtsEnable = $false
            $sp.Open()
            $result.opened = $true
            Start-Sleep -Milliseconds 300
            $sp.DiscardInBuffer()
            $buffer = [System.Collections.Generic.List[byte]]::new()
            $deadline = (Get-Date).AddSeconds(2)
            while ((Get-Date) -lt $deadline) {
                try {
                    $b = $sp.ReadByte()
                    if ($b -ge 0) { $buffer.Add([byte]$b) }
                }
                catch [System.TimeoutException] { }
            }
            $sp.Close()
            $result.bytes = $buffer.Count
            $result.sample_hex = (($buffer | Select-Object -First 48 | ForEach-Object { $_.ToString('X2') }) -join ' ')
        }
        catch {
            $result.error = $_.Exception.Message
            try { if ($sp -and $sp.IsOpen) { $sp.Close() } } catch { }
        }
        $probeResults[$p.Port] = $result
        $p | Add-Member -NotePropertyName Opened -NotePropertyValue $result.opened -Force
        $p | Add-Member -NotePropertyName BytesRead -NotePropertyValue $result.bytes -Force
        $p | Add-Member -NotePropertyName ProbeError -NotePropertyValue $result.error -Force
    }
}

# Salida
Write-Host "== Deteccion de puertos COM ==" -ForegroundColor Cyan
if ($ports.Count -eq 0) {
    Write-Host 'No se detectaron puertos COM.' -ForegroundColor Yellow
}
else {
    $ports | Select-Object Port, Device, VIDPID, Bridge, Vendor, Status, DriverProvider |
        Format-Table -AutoSize -Wrap
}

if ($Probe) {
    Write-Host 'Resultado de la prueba de apertura:' -ForegroundColor Cyan
    foreach ($p in $ports) {
        $r = $probeResults[$p.Port]
        $txt = if ($r.opened) { "abierto, $($r.bytes) bytes en 2 s" } else { "no se pudo abrir: $($r.error)" }
        Write-Host ("  {0}: {1}" -f $p.Port, $txt)
    }
}

# Evidencias
$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz'
$lines = @("# Deteccion de puertos COM - $stamp", '')
$lines += ($ports | Format-List | Out-String -Width 220).TrimEnd()
if ($Probe) {
    $lines += @('', '# Prueba de apertura')
    foreach ($k in $probeResults.Keys) {
        $r = $probeResults[$k]
        $lines += "{0}: opened={1} bytes={2} error={3} sample={4}" -f $k, $r.opened, $r.bytes, $r.error, $r.sample_hex
    }
}
$txtPath = Join-Path $OutFull '10_port_detection.txt'
$lines | Out-File -FilePath $txtPath -Encoding utf8

$jsonPath = Join-Path $OutFull '10_port_detection.json'
[ordered]@{
    generated_at = (Get-Date).ToString('o')
    probe        = [bool]$Probe
    ports        = @($ports | ForEach-Object {
            [ordered]@{
                port = $_.Port; device = $_.Device; vid_pid = $_.VIDPID
                bridge = $_.Bridge; vendor = $_.Vendor; status = $_.Status
                driver_provider = $_.DriverProvider; driver_version = $_.DriverVersion
                instance_id = $_.InstanceId
            }
        })
    probe_results = $probeResults
} | ConvertTo-Json -Depth 6 | Out-File -FilePath $jsonPath -Encoding utf8

Write-Host "Evidencias: $txtPath" -ForegroundColor Green

if ($RequireSingle) {
    if ($ports.Count -ne 1) {
        Write-Host "AMBIGUEDAD: se esperaba exactamente 1 puerto y hay $($ports.Count). No continuar con el flasheo." -ForegroundColor Red
        exit 2
    }
}
exit 0
