# Crea firmware/esp32cam_wifi/wifi_secrets.h con entrada oculta.
# La contraseña no se imprime ni se escribe en logs.
[CmdletBinding()]
param([string]$Ssid = "Sarmiroa")

$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root "firmware\esp32cam_wifi"
$target = Join-Path $dir "wifi_secrets.h"

Write-Host "SSID por defecto: $Ssid (2,4 GHz). Enter para aceptar."
$entered = Read-Host "SSID"
if ($entered.Trim()) { $Ssid = $entered.Trim() }

$secure = Read-Host "Contraseña Wi-Fi (no se muestra)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
if ([string]::IsNullOrEmpty($plain)) {
    throw "La contraseña no puede estar vacía."
}

function Esc([string]$s) {
    return $s.Replace('\', '\\').Replace('"', '\"')
}

New-Item -ItemType Directory -Force -Path $dir | Out-Null
$content = @"
#pragma once
// Archivo local, ignorado por Git. No compartir.
#define WIFI_SSID     "$(Esc $Ssid)"
#define WIFI_PASSWORD "$(Esc $plain)"
"@
Set-Content -Path $target -Value $content -Encoding utf8
$plain = $null

Write-Host "Creado: $target"
Write-Host "Verifica que Git lo ignore con: git check-ignore -v firmware/esp32cam_wifi/wifi_secrets.h"
