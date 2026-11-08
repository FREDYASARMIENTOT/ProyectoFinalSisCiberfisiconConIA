#Requires -Version 7.0
<#
.SYNOPSIS
    Respalda la flash completa de la ESP32 en bloques, con verificacion de integridad.

.DESCRIPTION
    La lectura de 4 MB en una sola operacion puede fallar con "Read more than expected"
    en adaptadores FTDI. Este script lee la flash por bloques (256 KB por defecto),
    reintenta cada bloque y concatena el resultado. No escribe en el dispositivo.

.PARAMETER Port
    Puerto serie confirmado (obligatorio). No hay valor por defecto.

.PARAMETER Output
    Archivo .bin de salida.

.PARAMETER Chip
    Tipo de chip para esptool. Por defecto esp32.

.PARAMETER ChunkSize
    Tamano de bloque en bytes (hex o decimal). Por defecto 0x40000 (256 KB).

.PARAMETER TotalSize
    Tamano total a leer. Por defecto 0x400000 (4 MB).

.EXAMPLE
    .\scripts\backup_flash.ps1 -Port COM11 -Output evidence\firmware\original.bin
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Port,
    [Parameter(Mandatory)][string]$Output,
    [string]$Chip = 'esp32',
    [long]$ChunkSize = 0x40000,
    [long]$TotalSize = 0x400000
)

$ErrorActionPreference = 'Stop'
$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$esptool = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $esptool)) { throw "No existe el interprete del venv: $esptool" }

$outFull = [System.IO.Path]::GetFullPath((Join-Path $root $Output))
$outDir = Split-Path $outFull -Parent
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$chunkDir = Join-Path $outDir ('_chunks_' + [System.IO.Path]::GetFileNameWithoutExtension($outFull))
New-Item -ItemType Directory -Force -Path $chunkDir | Out-Null

$logPath = [System.IO.Path]::ChangeExtension($outFull, '.log')
$log = [System.Collections.Generic.List[string]]::new()
function Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $msg
    $log.Add($line)
    Write-Host $line
}

Log "Respaldo de flash: puerto=$Port chip=$Chip total=0x$($TotalSize.ToString('X')) chunk=0x$($ChunkSize.ToString('X'))"
Log "Salida: $outFull"

$count = [math]::Ceiling($TotalSize / $ChunkSize)
$chunks = @()

for ($i = 0; $i -lt $count; $i++) {
    $addr = [long]$i * $ChunkSize
    $size = [math]::Min($ChunkSize, $TotalSize - $addr)
    $chunkFile = Join-Path $chunkDir ('chunk_{0:D2}_{1:X}.bin' -f $i, $addr)
    $ok = $false

    for ($attempt = 1; $attempt -le 2 -and -not $ok; $attempt++) {
        Log "Bloque $($i + 1)/$count @0x$($addr.ToString('X')) intento $attempt"
        $output = & $esptool -m esptool --chip $Chip --port $Port read-flash $addr $size $chunkFile 2>&1
        $code = $LASTEXITCODE
        if ($code -eq 0 -and (Test-Path $chunkFile) -and (Get-Item $chunkFile).Length -eq $size) {
            $ok = $true
        }
        else {
            Log "  fallo (exit=$code): $($output | Select-Object -Last 2)"
            Start-Sleep -Seconds 1
        }
    }

    if (-not $ok) {
        Log "ERROR: no se pudo leer el bloque @0x$($addr.ToString('X')). Se conservan los bloques previos."
        $log | Out-File -FilePath $logPath -Encoding utf8
        throw "Respaldo incompleto en 0x$($addr.ToString('X'))"
    }
    $chunks += $chunkFile
}

# Concatenar
if (Test-Path $outFull) { Remove-Item $outFull -Force }
$fs = [System.IO.File]::Create($outFull)
try {
    foreach ($c in $chunks) {
        $bytes = [System.IO.File]::ReadAllBytes($c)
        $fs.Write($bytes, 0, $bytes.Length)
    }
}
finally { $fs.Dispose() }

$actual = (Get-Item $outFull).Length
$hash = (Get-FileHash $outFull -Algorithm SHA256).Hash
Log "Archivo generado: $outFull ($actual bytes)"
Log "SHA256: $hash"

if ($actual -ne $TotalSize) {
    Log "ADVERTENCIA: tamano $actual distinto de $TotalSize"
}

$log | Out-File -FilePath $logPath -Encoding utf8
Log "Log: $logPath"
exit 0
