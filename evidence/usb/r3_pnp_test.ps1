# Test TEMPORAL: compila la clase R3 (PnP) tomada directamente del contenido
# actual de scripts/usb_autostart.ps1 y verifica que PnpDevices no se cuelga.
$ErrorActionPreference = 'Stop'
$f = 'D:\Proyectos\ProyectoFinalSisCiberfisiconConIA\scripts\usb_autostart.ps1'
$raw = Get-Content $f -Raw

# Extraer el bloque here-string '@ ... '@ que contiene la clase C# DshR3Primitives
$m = [regex]::Match($raw, "\$src = @'\r?\n(?<cs>.*?)\r?\n'@", [System.Text.RegularExpressions.RegexOptions]::Singleline)
if (-not $m.Success) { Write-Host 'NO_ENCONTRADO_BLOQUE_C#'; exit 3 }
$cs = $m.Groups['cs'].Value
if ($cs -notmatch 'class DshR3Primitives') { Write-Host 'BLOQUE_SIN_CLASE'; exit 3 }

# Verificar que el C# incluye PnpDevices y setupapi
if ($cs -notmatch 'PnpDevices' -or $cs -notmatch 'SetupDiGetClassDevs') { Write-Host 'FALTA_PNP_EN_C#'; exit 3 }

Add-Type -TypeDefinition $cs -ErrorAction Stop

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$tipo = [System.AppDomain]::CurrentDomain.GetAssemblies() | ForEach-Object { $_.GetType('DshR3Primitives') } | Where-Object { $_ } | Select-Object -First 1
if (-not $tipo) { Write-Host 'NO_TIPO'; exit 3 }
$metodo = $tipo.GetMethod('PnpDevices')
$res = $metodo.Invoke($null, @())
$sw.Stop()
if ($null -eq $res) { Write-Host "PnpDevices=null ms=$($sw.ElapsedMilliseconds)"; exit 4 }
$text = [string]$res
$lines = $text -split "`n" | Where-Object { $_ -and $_.Trim() }
"PnpDevices OK  filas=$($lines.Count)  ms=$($sw.ElapsedMilliseconds)"
# Mostrar filas FTDI (VID_0403) y filas con COMxx si existen
$filtro = $lines | Where-Object { $_ -match 'VID_0403|FTDIBUS|\(COM\d+\)' }
if ($filtro) { "--- filas FTDI/COM ($($filtro.Count)):"; $filtro | ForEach-Object { '   ' + $_ } }
else { '--- sin filas FTDI/COM en este equipo' }
# Sanidad: instancias con VID_0403, ojo no confundir con el PID var
$vid0403 = $lines | Where-Object { ($_ -split "`t")[0] -match 'VID_0403' }
"detectados VID_0403 (instancia): $($vid0403.Count)"
$ftdi = $lines | Where-Object { ($_ -split "`t")[0] -match 'FTDIBUS|VID_0403' }
if ($ftdi) { '--- filas FTDI (instancia) ---'; $ftdi | Select-Object -First 5 | ForEach-Object { '   ' + $_ } }
# Muestra 3 filas de ejemplo (instancia<TAB>name) para validar IDs reales
'--- ejemplo filas ---'
$lines | Where-Object { $_ -match "`t" } | Select-Object -First 3 | ForEach-Object { '   ' + $_ }
exit 0
