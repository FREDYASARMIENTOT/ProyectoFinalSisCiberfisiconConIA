#Requires -Version 7.0
<#
.SYNOPSIS
    Respalda la flash completa de la ESP32 por bloques y verifica integridad.

.DESCRIPTION
    La lectura de 4 MB en una sola operacion falla con "Read more than expected"
    en adaptadores FTDI. Este script lee bloques de 64 KB (tamano que se comprobo
    estable), reintenta, concatena, calcula SHA-256 y verifica:
      - numero de bloques y tamano de cada uno,
      - tamano total esperado vs real,
      - cabecera de imagen ESP en 0x1000 (0xE9) y tabla de particiones en 0x8000,
      - relectura de 3 bloques y comparacion byte a byte con el respaldo.

    No escribe en el dispositivo.

.PARAMETER Port
    Puerto serie confirmado (obligatorio). No hay valor por defecto.

.PARAMETER Output
    Archivo .bin de salida.

.PARAMETER Chip
    Tipo de chip para esptool. Por defecto esp32.

.PARAMETER ChunkSize
    Tamano de bloque en bytes. Por defecto 0x10000 (64 KB).

.PARAMETER TotalSize
    Tamano total a leer. Por defecto 0x400000 (4 MB).

.PARAMETER Resume
    Conserva los bloques ya leidos (tamano correcto) y continua desde el primero faltante.
    Util si el adaptador USB se desconecta a mitad del proceso.

.PARAMETER PauseMs
    Pausa entre bloques en milisegundos. Por defecto 500.

.PARAMETER WaitPortSeconds
    Si el puerto no esta presente, espera hasta este tiempo a que reaparezca. Por defecto 60.

.EXAMPLE
    .\scripts\backup_flash.ps1 -Port COM11 -Output evidence\environment\flash_backup\original_flash.bin -Resume
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Port,
    [Parameter(Mandatory)][string]$Output,
    [string]$Chip = 'esp32',
    [long]$ChunkSize = 0x10000,
    [long]$TotalSize = 0x400000,
    [switch]$Resume,
    [int]$PauseMs = 500,
    [int]$WaitPortSeconds = 60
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
$manifestPath = [System.IO.Path]::ChangeExtension($outFull, '.chunks.sha256')
$reportPath = Join-Path $outDir 'FLASH_BACKUP_REPORT.md'
$log = [System.Collections.Generic.List[string]]::new()
function Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $msg
    $log.Add($line)
    Write-Host $line
}

Log "Respaldo de flash: puerto=$Port chip=$Chip total=0x$($TotalSize.ToString('X')) chunk=0x$($ChunkSize.ToString('X'))"
Log "Salida: $outFull"

$count = [math]::Ceiling($TotalSize / $ChunkSize)
$chunkFiles = [System.Collections.Generic.List[string]]::new()

function Test-PortPresent([string]$p) {
    $dev = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match "\($p\)" }
    return [bool]$dev
}

for ($i = 0; $i -lt $count; $i++) {
    $addr = [long]$i * $ChunkSize
    $size = [math]::Min($ChunkSize, $TotalSize - $addr)
    $chunkFile = Join-Path $chunkDir ('chunk_{0:D3}_{1:X8}.bin' -f $i, $addr)

    if ($Resume -and (Test-Path $chunkFile) -and (Get-Item $chunkFile).Length -eq $size) {
        Log "Bloque $($i + 1)/$count @0x$($addr.ToString('X8')) ya existe ($size bytes); se reutiliza"
        $chunkFiles.Add($chunkFile)
        continue
    }

    if (-not (Test-PortPresent $Port)) {
        Log "Puerto $Port ausente. Esperando hasta $WaitPortSeconds s a que reaparezca..."
        $deadline = (Get-Date).AddSeconds($WaitPortSeconds)
        while ((Get-Date) -lt $deadline -and -not (Test-PortPresent $Port)) { Start-Sleep -Seconds 2 }
        if (-not (Test-PortPresent $Port)) {
            $log | Out-File -FilePath $logPath -Encoding utf8
            throw "Puerto $Port no presente. Reconecte el adaptador y ejecute de nuevo con -Resume."
        }
        Log "Puerto $Port disponible de nuevo."
    }

    $ok = $false

    for ($attempt = 1; $attempt -le 3 -and -not $ok; $attempt++) {
        Log "Bloque $($i + 1)/$count @0x$($addr.ToString('X8')) intento $attempt"
        $output = & $esptool -m esptool --chip $Chip --port $Port read-flash $addr $size $chunkFile 2>&1
        $code = $LASTEXITCODE
        if ($code -eq 0 -and (Test-Path $chunkFile) -and (Get-Item $chunkFile).Length -eq $size) {
            $ok = $true
        }
        else {
            Log "  fallo (exit=$code): $($output | Select-Object -Last 2)"
            Start-Sleep -Seconds 3
        }
    }

    if (-not $ok) {
        Log "ERROR: no se pudo leer el bloque @0x$($addr.ToString('X')). Respaldo incompleto."
        $log | Out-File -FilePath $logPath -Encoding utf8
        throw "Respaldo incompleto en 0x$($addr.ToString('X')). Reconecte y use -Resume."
    }
    $chunkFiles.Add($chunkFile)
    if ($PauseMs -gt 0) { Start-Sleep -Milliseconds $PauseMs }
}

# Manifiesto de bloques
$manifest = foreach ($c in $chunkFiles) {
    "{0}  {1}" -f (Get-FileHash $c -Algorithm SHA256).Hash, [System.IO.Path]::GetFileName($c)
}
$manifest | Out-File -FilePath $manifestPath -Encoding ascii

# Concatenar en orden
if (Test-Path $outFull) { Remove-Item $outFull -Force }
$fs = [System.IO.File]::Create($outFull)
try {
    foreach ($c in $chunkFiles) {
        $bytes = [System.IO.File]::ReadAllBytes($c)
        $fs.Write($bytes, 0, $bytes.Length)
    }
}
finally { $fs.Dispose() }

$actual = (Get-Item $outFull).Length
$hash = (Get-FileHash $outFull -Algorithm SHA256).Hash
Log "Archivo generado: $outFull ($actual bytes)"
Log "SHA-256: $hash"

# --- Verificaciones -------------------------------------------------------
$verifications = [System.Collections.Generic.List[object]]::new()
function Verify([string]$Name, [bool]$Ok, [string]$Detail) {
    $status = if ($Ok) { 'PASS' } else { 'FAIL' }
    $verifications.Add([pscustomobject]@{ Check = $Name; Status = $status; Detail = $Detail })
    Log ("{0}: {1} ({2})" -f $status, $Name, $Detail)
}

Verify 'Numero de bloques' ($chunkFiles.Count -eq $count) "$($chunkFiles.Count)/$count"
Verify 'Tamano total' ($actual -eq $TotalSize) "esperado=$TotalSize real=$actual"

$bytesAll = [System.IO.File]::ReadAllBytes($outFull)
$magicApp = if ($bytesAll.Length -gt 0x1001) { $bytesAll[0x1000] } else { -1 }
Verify 'Cabecera de imagen ESP en 0x1000' ($magicApp -eq 0xE9) ("0x{0:X2}" -f $magicApp)
$pt0 = if ($bytesAll.Length -gt 0x8002) { $bytesAll[0x8000] } else { -1 }
$pt1 = if ($bytesAll.Length -gt 0x8002) { $bytesAll[0x8001] } else { -1 }
Verify 'Tabla de particiones en 0x8000' ($pt0 -eq 0xAA -and $pt1 -eq 0x50) ("0x{0:X2} 0x{1:X2}" -f $pt0, $pt1)

# Relectura de 3 bloques y comparacion
$spotAddresses = @(0x000000, 0x010000, ($TotalSize - $ChunkSize))
foreach ($addr in $spotAddresses) {
    $size = [math]::Min($ChunkSize, $TotalSize - $addr)
    $probe = Join-Path $chunkDir ('verify_{0:X8}.bin' -f $addr)
    & $esptool -m esptool --chip $Chip --port $Port read-flash $addr $size $probe 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $probe)) {
        Verify ("Relectura @0x{0:X8}" -f $addr) $false 'no se pudo releer'
        continue
    }
    $probeBytes = [System.IO.File]::ReadAllBytes($probe)
    $expected = [byte[]]::new($size)
    [System.Array]::Copy($bytesAll, [int]$addr, $expected, 0, [int]$size)
    $equal = [System.Linq.Enumerable]::SequenceEqual([byte[]]$probeBytes, [byte[]]$expected)
    Verify ("Relectura @0x{0:X8}" -f $addr) $equal "comparados $size bytes"
    Remove-Item $probe -Force
}

$failed = @($verifications | Where-Object Status -eq 'FAIL')
$overall = if ($failed.Count -eq 0) { 'COMPLETO Y VERIFICADO' } else { 'INCOMPLETO / CON FALLOS' }

# Reporte
$report = @(
    '# Reporte de respaldo de flash',
    '',
    "- Fecha: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')",
    "- Puerto: $Port",
    "- Chip: $Chip",
    "- Tamano esperado: $TotalSize bytes",
    "- Tamano real: $actual bytes",
    "- Bloques: $($chunkFiles.Count)/$count de 0x$($ChunkSize.ToString('X')) bytes",
    "- SHA-256: $hash",
    "- Resultado: **$overall**",
    '',
    '## Verificaciones',
    '',
    '| Verificacion | Estado | Detalle |',
    '|---|---|---|'
) + ($verifications | ForEach-Object { "| $($_.Check) | $($_.Status) | $($_.Detail) |" }) + @(
    '',
    '## Archivos',
    '',
    "- Respaldo: ``$outFull``",
    "- Manifiesto de bloques: ``$manifestPath``",
    "- Log: ``$logPath``",
    "- Bloques: ``$chunkDir``",
    '',
    '## Procedimiento',
    '',
    '1. Lectura de 64 KB por bloque con `esptool read-flash` (hasta 3 intentos).',
    '2. Verificacion de tamano de cada bloque.',
    '3. Concatenacion en orden por nombre/offset.',
    '4. SHA-256 del archivo final.',
    '5. Verificacion de cabecera ESP y tabla de particiones.',
    '6. Relectura de 3 bloques y comparacion byte a byte.',
    '',
    '> El respaldo solo se considera completo si todas las verificaciones dan PASS.'
)
$report | Out-File -FilePath $reportPath -Encoding utf8
$log | Out-File -FilePath $logPath -Encoding utf8

Log "Reporte: $reportPath"
Log "Resultado final: $overall"
if ($failed.Count -gt 0) { exit 1 }
exit 0
