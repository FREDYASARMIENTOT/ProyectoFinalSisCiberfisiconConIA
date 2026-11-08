#Requires -Version 7.0
<#
.SYNOPSIS
    Respaldo seguro y verificable de la flash ESP32 (v2).

.DESCRIPTION
    Version corregida de backup_flash.ps1. NO reemplaza al original.

    Garantias:
      - No sobrescribe bloques existentes que ya pasaron la verificacion.
      - Verifica tamano y SHA-256 de cada bloque contra un manifiesto.
      - Detecta bloques faltantes, truncados o corruptos.
      - Reanuda desde el primer bloque faltante (-Resume).
      - Se detiene si el puerto desaparece y registra el incidente.
      - No ensambla el archivo final si falta un solo bloque.
      - Verifica tamano final exacto (4 194 304 por defecto) y SHA-256.
      - Modo -DryRun: valida sin abrir el puerto ni leer la placa.
      - Modo -SelfTest: prueba la logica con archivos ficticios en %TEMP%.

.PARAMETER Port
    Puerto serie. Obligatorio solo en modo real (sin -DryRun ni -SelfTest).

.PARAMETER Output
    Archivo final .bin.

.PARAMETER Manifest
    Manifiesto SHA-256 de bloques (formato: HASH  nombre.bin).

.PARAMETER Resume
    Reutiliza bloques ya verificados y lee solo los faltantes.

.PARAMETER DryRun
    Valida archivos/manifiesto y muestra el plan. No abre COM11 ni escribe en la placa.

.PARAMETER SelfTest
    Crea 64 bloques ficticios en una carpeta temporal y prueba la logica,
    incluyendo casos negativos. No usa COM11.

.PARAMETER DoubleRead
    Lee dos veces cada bloque nuevo y compara hashes (mas lento, mas seguro).

.PARAMETER ExpectedMac
    MAC esperada del ESP32. En modo real se comprueba con `esptool chip-id`.

.EXAMPLE
    .\scripts\backup_flash_safe_v2.ps1 -SelfTest
    .\scripts\backup_flash_safe_v2.ps1 -DryRun
    .\scripts\backup_flash_safe_v2.ps1 -Port COM11 -Resume -DoubleRead
#>
[CmdletBinding()]
param(
    [string]$Port,
    [string]$Output = 'evidence\environment\flash_backup\original_flash_2026-11-07.bin',
    [string]$Manifest = 'evidence\environment\flash_backup\partial_chunks_manifest_2026-11-07.sha256',
    [string]$Chip = 'esp32',
    [long]$TotalSize = 0x400000,
    [long]$ChunkSize = 0x10000,
    [switch]$Resume,
    [switch]$DryRun,
    [switch]$SelfTest,
    [switch]$DoubleRead,
    [string]$ExpectedMac = '20:50:0D:8D:0E:14',
    [int]$WaitPortSeconds = 15,
    [int]$PauseMs = 300,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$python = Join-Path $root '.venv\Scripts\python.exe'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
if ($TotalSize -ne 0x400000) { throw 'Este proyecto exige un tamano total de 4 MB (0x400000).' }
if ($ChunkSize -ne 0x10000) { throw 'Este proyecto exige bloques de 64 KB (0x10000).' }
$logDir = Join-Path $root 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$mode = if ($SelfTest) { 'selftest' } elseif ($DryRun) { 'dryrun' } else { 'real' }
$logPath = Join-Path $logDir ("backup_safe_v2_{0}_{1}.log" -f $mode, $stamp)
$log = [System.Collections.Generic.List[string]]::new()

function Write-Log {
    param([string]$Message, [string]$Level = 'INFO')
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format 'HH:mm:ss'), $Level, $Message
    $log.Add($line)
    Write-Host $line
}

function Get-ExpectedChunks {
    if ($ChunkSize -le 0 -or $TotalSize -le 0) { throw 'ChunkSize/TotalSize invalidos.' }
    if ($TotalSize % $ChunkSize -ne 0) { throw 'TotalSize no es multiplo de ChunkSize.' }
    $count = [int]($TotalSize / $ChunkSize)
    $items = for ($i = 0; $i -lt $count; $i++) {
        $addr = [int64]$i * $ChunkSize
        [pscustomobject]@{
            Index  = $i
            Offset = $addr
            Size   = [int64]$ChunkSize
            Name   = ('chunk_{0:D3}_{1:X8}.bin' -f $i, $addr)
        }
    }
    return @($items)
}

function Read-ManifestMap {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return @{} }
    $map = @{}
    foreach ($line in Get-Content $Path) {
        if ($line -match '^([0-9A-Fa-f]{64})\s+(.+)$') {
            $map[$Matches[2].Trim()] = $Matches[1].ToUpper()
        }
    }
    return $map
}

function Write-ManifestMap {
    param([string]$Path, [hashtable]$Map, $Expected)
    $lines = foreach ($e in $Expected) {
        if ($Map.ContainsKey($e.Name)) { '{0}  {1}' -f $Map[$e.Name], $e.Name }
    }
    $tmp = "$Path.tmp"
    $lines | Set-Content -Path $tmp -Encoding ascii
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}

function Test-ChunkFile {
    param($Expected, [string]$ChunkDir, [hashtable]$ManifestMap)
    $path = Join-Path $ChunkDir $Expected.Name
    if (-not (Test-Path $path)) { return 'MISSING' }
    $len = (Get-Item $path).Length
    if ($len -ne $Expected.Size) { return 'BAD_SIZE' }
    if (-not $ManifestMap.ContainsKey($Expected.Name)) { return 'NO_HASH' }
    $hash = (Get-FileHash $path -Algorithm SHA256).Hash.ToUpper()
    if ($hash -ne $ManifestMap[$Expected.Name]) { return 'HASH_MISMATCH' }
    return 'OK'
}

function Get-Coverage {
    param($Expected, [string]$ChunkDir, [hashtable]$ManifestMap)
    $ok = 0; $missing = @(); $badSize = @(); $noHash = @(); $badHash = @()
    foreach ($e in $Expected) {
        switch (Test-ChunkFile -Expected $e -ChunkDir $ChunkDir -ManifestMap $ManifestMap) {
            'OK' { $ok++ }
            'MISSING' { $missing += $e.Index }
            'BAD_SIZE' { $badSize += $e.Index }
            'NO_HASH' { $noHash += $e.Index }
            'HASH_MISMATCH' { $badHash += $e.Index }
        }
    }
    [pscustomobject]@{
        Total = $Expected.Count
        OK = $ok
        Missing = @($missing)
        BadSize = @($badSize)
        NoHash = @($noHash)
        BadHash = @($badHash)
        Complete = ($ok -eq $Expected.Count)
    }
}

function Show-Coverage {
    param($Coverage)
    Write-Log ("Cobertura: {0}/{1} OK | faltantes={2} | tamano_malo={3} | sin_hash={4} | hash_malo={5}" -f `
        $Coverage.OK, $Coverage.Total, $Coverage.Missing.Count, $Coverage.BadSize.Count, $Coverage.NoHash.Count, $Coverage.BadHash.Count)
    if ($Coverage.Missing.Count -gt 0) {
        Write-Log ("Faltantes (indices): {0}" -f (($Coverage.Missing | Select-Object -First 20) -join ', '))
    }
    if ($Coverage.BadSize.Count -gt 0) { Write-Log ("Tamano incorrecto: {0}" -f ($Coverage.BadSize -join ', ')) 'WARN' }
    if ($Coverage.NoHash.Count -gt 0) { Write-Log ("Sin hash en manifiesto: {0}" -f ($Coverage.NoHash -join ', ')) 'WARN' }
    if ($Coverage.BadHash.Count -gt 0) { Write-Log ("Hash incorrecto: {0}" -f ($Coverage.BadHash -join ', ')) 'ERROR' }
}

function Test-PortPresent {
    param([string]$Name)
    $dev = Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match "\($Name\)" }
    return [bool]$dev
}

function Wait-Port {
    param([string]$Name, [int]$Seconds)
    if (Test-PortPresent $Name) { return $true }
    Write-Log "Puerto $Name ausente. Esperando hasta $Seconds s..." 'WARN'
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        if (Test-PortPresent $Name) { Write-Log "Puerto $Name disponible de nuevo."; return $true }
    }
    return $false
}

function Assert-Identity {
    param([string]$Name)
    $out = & $python -m esptool --chip $Chip --port $Name chip-id 2>&1
    if ($LASTEXITCODE -ne 0) { throw "No se pudo identificar el chip en $Name." }
    $text = ($out | Out-String)
    $m = [regex]::Match($text, 'MAC:\s*([0-9A-Fa-f:]{17})')
    if (-not $m.Success) { throw "No se pudo leer la MAC en la salida de esptool." }
    $mac = $m.Groups[1].Value.ToUpper()
    Write-Log "MAC detectada: $mac (esperada: $($ExpectedMac.ToUpper()))"
    if ($mac -ne $ExpectedMac.ToUpper()) { throw "MAC inesperada: $mac. Se aborta para no leer otro dispositivo." }
}

function Invoke-Assemble {
    param(
        $Expected, [string]$ChunkDir, [string]$OutputFile, [hashtable]$ManifestMap,
        [switch]$SkipMagic, [switch]$SkipSpotCheck
    )
    $coverage = Get-Coverage -Expected $Expected -ChunkDir $ChunkDir -ManifestMap $ManifestMap
    if (-not $coverage.Complete) {
        Show-Coverage $coverage
        throw "No se ensambla: faltan bloques o hay bloques invalidos."
    }
    if (Test-Path $OutputFile) {
        if (-not $Force) { throw "El archivo final ya existe: $OutputFile. Use -Force para conservar copia .bak." }
        $bak = "$OutputFile.bak_$stamp"
        Move-Item -LiteralPath $OutputFile -Destination $bak -Force
        Write-Log "Archivo final previo movido a: $bak" 'WARN'
    }
    $outDir = Split-Path $OutputFile -Parent
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    $fs = [System.IO.File]::Create($OutputFile)
    try {
        foreach ($e in $Expected) {
            $bytes = [System.IO.File]::ReadAllBytes((Join-Path $ChunkDir $e.Name))
            $fs.Write($bytes, 0, $bytes.Length)
        }
    }
    finally { $fs.Dispose() }

    $actual = (Get-Item $OutputFile).Length
    if ($actual -ne $TotalSize) { throw "Tamano final incorrecto: $actual (esperado $TotalSize)." }
    $hash = (Get-FileHash $OutputFile -Algorithm SHA256).Hash.ToUpper()
    Write-Log "Archivo final: $OutputFile ($actual bytes)"
    Write-Log "SHA-256 final: $hash"

    if (-not $SkipMagic) {
        $b = [System.IO.File]::ReadAllBytes($OutputFile)
        $magic = $b[0x1000]
        if ($magic -ne 0xE9) { throw ("Cabecera ESP invalida en 0x1000: 0x{0:X2}" -f $magic) }
        if ($b[0x8000] -ne 0xAA -or $b[0x8001] -ne 0x50) { throw 'Tabla de particiones invalida en 0x8000.' }
        Write-Log 'Cabecera ESP y tabla de particiones validas.'
    }

    if (-not $SkipSpotCheck) {
        $spots = @(0, 0x10000, 0x30000, 0x60000, ($TotalSize - $ChunkSize))
        $b = [System.IO.File]::ReadAllBytes($OutputFile)
        foreach ($addr in $spots) {
            $probe = Join-Path $ChunkDir ("verify_{0:X8}.bin" -f $addr)
            & $python -m esptool --chip $Chip --port $Port read-flash $addr $ChunkSize $probe 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path $probe)) { throw "Relectura fallida en 0x$($addr.ToString('X8'))." }
            $probeBytes = [System.IO.File]::ReadAllBytes($probe)
            $expectedBytes = [byte[]]::new([int]$ChunkSize)
            [System.Array]::Copy($b, [int]$addr, $expectedBytes, 0, [int]$ChunkSize)
            if (-not [System.Linq.Enumerable]::SequenceEqual([byte[]]$probeBytes, [byte[]]$expectedBytes)) {
                throw "Relectura distinta en 0x$($addr.ToString('X8'))."
            }
            Remove-Item -LiteralPath $probe -Force
            Write-Log ("Relectura OK en 0x{0:X8}" -f $addr)
        }
    }

    return [pscustomobject]@{ Path = $OutputFile; Bytes = $actual; SHA256 = $hash }
}

function Invoke-DryRun {
    $expected = Get-ExpectedChunks
    $chunkDir = Join-Path (Split-Path ([System.IO.Path]::GetFullPath((Join-Path $root $Output))) -Parent) ('_chunks_' + [System.IO.Path]::GetFileNameWithoutExtension($Output))
    $manifestFull = [System.IO.Path]::GetFullPath((Join-Path $root $Manifest))
    Write-Log "DryRun: chunkDir=$chunkDir"
    Write-Log "DryRun: manifest=$manifestFull"
    if (-not (Test-Path $manifestFull)) { Write-Log 'Manifiesto no encontrado; no se puede verificar ningun hash.' 'WARN' }
    $map = Read-ManifestMap $manifestFull
    $coverage = Get-Coverage -Expected $expected -ChunkDir $chunkDir -ManifestMap $map
    Show-Coverage $coverage
    if ($coverage.Complete) {
        Write-Log 'DryRun: LISTO para ensamblar (no se ensambla en DryRun).'
        return 0
    } else {
        Write-Log 'DryRun: NO LISTO; faltan bloques o hay invalidos. No se ensambla.' 'WARN'
        return 2
    }
}

function Invoke-SelfTest {
    $temp = Join-Path $env:TEMP ("backup_safe_selftest_" + [guid]::NewGuid().ToString('N').Substring(0,8))
    $chunks = Join-Path $temp 'chunks'
    $manifest = Join-Path $temp 'manifest.sha256'
    $output = Join-Path $temp 'full.bin'
    New-Item -ItemType Directory -Force -Path $chunks | Out-Null
    $expected = Get-ExpectedChunks
    $map = @{}
    foreach ($e in $expected) {
        $buf = [byte[]]::new($ChunkSize)
        [System.Array]::Fill($buf, [byte](($e.Index % 250) + 1))
        $header = [BitConverter]::GetBytes([int]$e.Index)
        [System.Array]::Copy($header, 0, $buf, 0, $header.Length)
        $path = Join-Path $chunks $e.Name
        [System.IO.File]::WriteAllBytes($path, $buf)
        $hash = (Get-FileHash $path -Algorithm SHA256).Hash.ToUpper()
        $map[$e.Name] = $hash
    }
    Write-ManifestMap -Path $manifest -Map $map -Expected $expected

    $results = [System.Collections.Generic.List[object]]::new()
    function Add-Test([string]$Name, [bool]$Ok, [string]$Detail) {
        $results.Add([pscustomobject]@{ Test = $Name; Status = $(if ($Ok) { 'PASS' } else { 'FAIL' }); Detail = $Detail })
        Write-Log ("SELFTEST {0}: {1} ({2})" -f $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Name, $Detail)
    }

    $cov = Get-Coverage -Expected $expected -ChunkDir $chunks -ManifestMap $map
    Add-Test 'Cobertura completa 64/64' ($cov.Complete -and $cov.OK -eq 64) "OK=$($cov.OK)/64"

    try {
        $r = Invoke-Assemble -Expected $expected -ChunkDir $chunks -OutputFile $output -ManifestMap $map -SkipMagic -SkipSpotCheck
        Add-Test 'Ensamblado 4 MB y SHA-256' ($r.Bytes -eq $TotalSize -and $r.SHA256.Length -eq 64) "bytes=$($r.Bytes)"
    }
    catch { Add-Test 'Ensamblado 4 MB y SHA-256' $false $_.Exception.Message }

    # Negativo 1: falta un bloque
    $missingFile = Join-Path $chunks $expected[20].Name
    $missingBackup = "$missingFile.keep"
    Move-Item $missingFile $missingBackup
    try {
        $cov = Get-Coverage -Expected $expected -ChunkDir $chunks -ManifestMap $map
        $threw = $false
        try { Invoke-Assemble -Expected $expected -ChunkDir $chunks -OutputFile (Join-Path $temp 'should_not_exist_1.bin') -ManifestMap $map -SkipMagic -SkipSpotCheck | Out-Null } catch { $threw = $true }
        Add-Test 'Rechaza bloque faltante' ((-not $cov.Complete) -and $threw) "faltantes=$($cov.Missing.Count)"
    }
    finally { Move-Item $missingBackup $missingFile }

    # Negativo 2: hash corrupto
    $badFile = Join-Path $chunks $expected[30].Name
    $bytes = [System.IO.File]::ReadAllBytes($badFile)
    $bytes[0] = [byte]($bytes[0] -bxor 0xFF)
    [System.IO.File]::WriteAllBytes($badFile, $bytes)
    try {
        $cov = Get-Coverage -Expected $expected -ChunkDir $chunks -ManifestMap $map
        $threw = $false
        try { Invoke-Assemble -Expected $expected -ChunkDir $chunks -OutputFile (Join-Path $temp 'should_not_exist_2.bin') -ManifestMap $map -SkipMagic -SkipSpotCheck | Out-Null } catch { $threw = $true }
        Add-Test 'Rechaza hash corrupto' (($cov.BadHash.Count -eq 1) -and $threw) "hash_malo=$($cov.BadHash.Count)"
    }
    finally {
        $bytes[0] = [byte]($bytes[0] -bxor 0xFF)
        [System.IO.File]::WriteAllBytes($badFile, $bytes)
    }

    # Negativo 3: tamano truncado
    $truncFile = Join-Path $chunks $expected[40].Name
    $orig = [System.IO.File]::ReadAllBytes($truncFile)
    [System.IO.File]::WriteAllBytes($truncFile, $orig[0..($orig.Length - 2)])
    try {
        $cov = Get-Coverage -Expected $expected -ChunkDir $chunks -ManifestMap $map
        $threw = $false
        try { Invoke-Assemble -Expected $expected -ChunkDir $chunks -OutputFile (Join-Path $temp 'should_not_exist_3.bin') -ManifestMap $map -SkipMagic -SkipSpotCheck | Out-Null } catch { $threw = $true }
        Add-Test 'Rechaza bloque truncado' (($cov.BadSize.Count -eq 1) -and $threw) "tamano_malo=$($cov.BadSize.Count)"
    }
    finally { [System.IO.File]::WriteAllBytes($truncFile, $orig) }

    # Negativo 4: sin hash en manifiesto
    $manifestTest = "$manifest.test"
    Get-Content $manifest | Where-Object { $_ -notmatch $expected[50].Name } | Set-Content $manifestTest -Encoding ascii
    try {
        $mapTest = Read-ManifestMap $manifestTest
        $cov = Get-Coverage -Expected $expected -ChunkDir $chunks -ManifestMap $mapTest
        $threw = $false
        try { Invoke-Assemble -Expected $expected -ChunkDir $chunks -OutputFile (Join-Path $temp 'should_not_exist_4.bin') -ManifestMap $mapTest -SkipMagic -SkipSpotCheck | Out-Null } catch { $threw = $true }
        Add-Test 'Rechaza bloque sin hash' (($cov.NoHash.Count -eq 1) -and $threw) "sin_hash=$($cov.NoHash.Count)"
    }
    finally { Remove-Item $manifestTest -Force -ErrorAction SilentlyContinue }

    # Negativo 5: no sobrescribe salida existente sin -Force
    $dummy = Join-Path $temp 'dummy.bin'
    'no borrar' | Set-Content $dummy
    $threw = $false
    try { Invoke-Assemble -Expected $expected -ChunkDir $chunks -OutputFile $dummy -ManifestMap $map -SkipMagic -SkipSpotCheck | Out-Null } catch { $threw = $true }
    Add-Test 'Protege archivo final existente' ($threw -and (Test-Path $dummy)) 'sin -Force no sobrescribe'

    $failed = @($results | Where-Object Status -eq 'FAIL')
    Write-Log "SelfTest: $($results.Count - $failed.Count)/$($results.Count) PASS"
    Write-Log "SelfTest temp: $temp"
    if ($failed.Count -gt 0) { return 1 }
    return 0
}

function Invoke-RealBackup {
    if (-not $Port) { throw 'Modo real requiere -Port. Use -DryRun o -SelfTest para auditar sin hardware.' }
    if (-not (Test-Path $python)) { throw "No existe el interprete del venv: $python" }
    $expected = Get-ExpectedChunks
    $outputFull = [System.IO.Path]::GetFullPath((Join-Path $root $Output))
    $chunkDir = Join-Path (Split-Path $outputFull -Parent) ('_chunks_' + [System.IO.Path]::GetFileNameWithoutExtension($Output))
    $manifestFull = [System.IO.Path]::GetFullPath((Join-Path $root $Manifest))
    New-Item -ItemType Directory -Force -Path $chunkDir | Out-Null

    $map = Read-ManifestMap $manifestFull
    $existing = @($expected | Where-Object { Test-Path (Join-Path $chunkDir $_.Name) })
    if ($existing.Count -gt 0 -and -not $Resume) {
        throw "Hay $($existing.Count) bloques existentes. Use -Resume para no sobrescribirlos."
    }
    if ($existing.Count -gt 0 -and $map.Count -eq 0) {
        throw 'Hay bloques existentes pero no hay manifiesto. No se reutilizan bloques sin hash.'
    }

    Assert-Identity -Name $Port
    foreach ($e in $expected) {
        $status = Test-ChunkFile -Expected $e -ChunkDir $chunkDir -ManifestMap $map
        if ($status -eq 'OK') {
            Write-Log ("Bloque {0}/64 @0x{1:X8} ya verificado; se omite." -f ($e.Index + 1), $e.Offset)
            continue
        }
        if ($status -in @('BAD_SIZE', 'HASH_MISMATCH', 'NO_HASH')) {
            throw "Bloque $($e.Name) invalido ($status). No se sobrescribe; revise manualmente."
        }
        if (-not (Wait-Port -Name $Port -Seconds $WaitPortSeconds)) {
            throw "Puerto $Port no presente. Se detiene y se conservan los bloques."
        }
        $file = Join-Path $chunkDir $e.Name
        $ok = $false
        for ($attempt = 1; $attempt -le 3 -and -not $ok; $attempt++) {
            Write-Log ("Leyendo bloque {0}/64 @0x{1:X8} intento {2}" -f ($e.Index + 1), $e.Offset, $attempt)
            & $python -m esptool --chip $Chip --port $Port read-flash $e.Offset $e.Size $file 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0 -and (Test-Path $file) -and (Get-Item $file).Length -eq $e.Size) {
                $ok = $true
            } else {
                Write-Log "  fallo de lectura (exit=$LASTEXITCODE)" 'WARN'
                Start-Sleep -Seconds 3
            }
        }
        if (-not $ok) { throw "No se pudo leer $($e.Name). Se detiene; los bloques previos se conservan." }

        $hash1 = (Get-FileHash $file -Algorithm SHA256).Hash.ToUpper()
        if ($DoubleRead) {
            $double = "$file.double"
            & $python -m esptool --chip $Chip --port $Port read-flash $e.Offset $e.Size $double 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path $double)) { throw "Doble lectura fallida en $($e.Name)." }
            $hash2 = (Get-FileHash $double -Algorithm SHA256).Hash.ToUpper()
            Remove-Item -LiteralPath $double -Force
            if ($hash1 -ne $hash2) { throw "Doble lectura distinta en $($e.Name). Se detiene." }
            Write-Log "  doble lectura coincide."
        }
        $map[$e.Name] = $hash1
        Write-ManifestMap -Path $manifestFull -Map $map -Expected $expected
        if ($PauseMs -gt 0) { Start-Sleep -Milliseconds $PauseMs }
    }

    $coverage = Get-Coverage -Expected $expected -ChunkDir $chunkDir -ManifestMap $map
    Show-Coverage $coverage
    if (-not $coverage.Complete) { throw 'Cobertura incompleta. No se ensambla.' }
    $r = Invoke-Assemble -Expected $expected -ChunkDir $chunkDir -OutputFile $outputFull -ManifestMap $map
    Write-Log "RESULTADO: COMPLETO Y VERIFICADO ($($r.Bytes) bytes, SHA-256 $($r.SHA256))"
    return 0
}

try {
    Write-Log "backup_flash_safe_v2 | modo=$mode | root=$root"
    if ($SelfTest) {
        $code = Invoke-SelfTest
        $log | Out-File -FilePath $logPath -Encoding utf8
        exit $code
    }
    if ($DryRun) {
        $code = Invoke-DryRun
        $log | Out-File -FilePath $logPath -Encoding utf8
        exit $code
    }
    $code = Invoke-RealBackup
    $log | Out-File -FilePath $logPath -Encoding utf8
    exit $code
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)" 'ERROR'
    $log | Out-File -FilePath $logPath -Encoding utf8
    exit 1
}
