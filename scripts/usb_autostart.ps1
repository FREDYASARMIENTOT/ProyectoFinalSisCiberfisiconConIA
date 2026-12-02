<#
.SYNOPSIS
    Supervisor USB de la ESP32-CAM: arranca la webapp al conectar la placa.
    SDD-P5.3 - Fase B, C, D.

.DESCRIPTION
    Detecta el adaptador FTDI (VID 0403 / PID 6001) SIN abrir el puerto COM,
    arranca el servidor Python si no esta activo y abre el navegador por
    defecto UNA SOLA VEZ por evento de conexion.

    GARANTIAS DE SEGURIDAD (SDD-P5.3 seccion 3):
      - NO abre el puerto COM (solo enumera PnP).
      - NO envia comandos serie al firmware.
      - NO flashea ni escribe en Flash.
      - NO reinicia la placa.
      - NO activa GPIO4 / LED blanco.
      - NO inicializa la camara ni lanza inferencia.
      - NO mata procesos Python arbitrariamente.
      - NO cierra servidores ajenos al proyecto.

    IDENTIDAD DEL EVENTO:
      Se usa el InstanceId PnP como identidad, NO el numero COM (que puede
      cambiar de COM11 a COM12). El navegador se abre una vez por InstanceId
      presente; al desconectar y reconectar (mismo o distinto InstanceId) se
      vuelve a abrir, porque es una conexion nueva.

    Uso:
      .\scripts\usb_autostart.ps1                      # supervision continua
      .\scripts\usb_autostart.ps1 -Once                # una comprobacion
      .\scripts\usb_autostart.ps1 -Once -NoBrowser     # sin abrir navegador
      .\scripts\usb_autostart.ps1 -DurationSeconds 60  # ventana acotada
      .\scripts\usb_autostart.ps1 -SimularConectado    # para pruebas

.PARAMETER IntervalSeconds
    Intervalo de sondeo. Minimo 2 s (evita saturar). Por defecto 3 s.

.PARAMETER DebounceSeconds
    Espera de estabilizacion tras detectar el dispositivo: 2 a 5 s.
    Evita falsos positivos mientras Windows termina de enumerar.

.PARAMETER Once
    Una sola comprobacion y termina. Util para pruebas.

.PARAMETER DurationSeconds
    Si es > 0, termina tras ese tiempo.

.PARAMETER NoBrowser
    No abre el navegador (modo prueba / headless).

.PARAMETER SimularConectado
    Fuerza el estado "FTDI conectado" sin hardware. Para pruebas.
    Nunca declara HARDWARE_VERIFIED.

.PARAMETER HttpPort
    Puerto de la webapp. Por defecto 8000.

.PARAMETER LogPath
    Log JSONL. Por defecto evidence\usb\usb_autostart.jsonl.

.EXAMPLE
    .\scripts\usb_autostart.ps1 -Once
#>
[CmdletBinding()]
param(
    [int]$IntervalSeconds = 3,
    [int]$DebounceSeconds = 3,
    [switch]$Once,
    [int]$DurationSeconds = 0,
    [switch]$NoBrowser,
    [switch]$SimularConectado,
    [int]$HttpPort = 8000,
    [string]$LogPath = "evidence\usb\usb_autostart.jsonl",
    [string]$StateDir = "evidence\usb",
    [int]$ServerWaitSeconds = 30
)

$ErrorActionPreference = 'Continue'
$script:Root = Split-Path -Parent $PSScriptRoot
Set-Location $script:Root

# --- Identidad esperada del adaptador ------------------------------------
$FTDI_VID = '0403'
$FTDI_PID = '6001'
$APP_URL = "http://127.0.0.1:$HttpPort/"
$HEALTH_URL = "http://127.0.0.1:$HttpPort/api/status"

if ($IntervalSeconds -lt 2) { $IntervalSeconds = 2 }
if ($DebounceSeconds -lt 1) { $DebounceSeconds = 1 }
if ($DebounceSeconds -gt 5) { $DebounceSeconds = 5 }

# --- Rutas de estado ------------------------------------------------------
$logFull = Join-Path $script:Root $LogPath
$stateFull = Join-Path $script:Root $StateDir
$lockFile = Join-Path $stateFull "usb_autostart.lock"
$stateFile = Join-Path $stateFull "usb_autostart_state.json"
$deviceCfgFile = Join-Path $script:Root "config\usb_device.json"

foreach ($d in @((Split-Path -Parent $logFull), $stateFull)) {
    if ($d -and -not (Test-Path $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
}

# --- Primitivas nativas NO bloqueantes (R3) --------------------------------
# Sustituyen a las consultas CIM/WMI que pueden colgar el supervisor
# (Get-NetTCPConnection, Get-CimInstance Win32_Process, etc.) mediante
# P/Invoke puro sobre iphlpapi.dll / ntdll.dll / kernel32.dll.
#   PortOwner  -> PID que escucha en un puerto TCP.
#   CmdLine    -> linea de comando de un PID (sin WMI).
#   Alive      -> comprueba si un PID esta vivo (sin Get-Process).
# Son seguras y no abren un puerto COM ni consultan PnP.
$script:R3TypeName = 'DshR3Primitives'
$script:R3Type = $null

function Initialize-R3Primitives {
    if ($script:R3Type) { return }
    $src = @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class DshR3Primitives {
  [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint a,bool inh,int pid);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
  public static bool Alive(int pid){ IntPtr h=OpenProcess(0x1000,false,pid); if(h==IntPtr.Zero) return false; CloseHandle(h); return true; }
  [StructLayout(LayoutKind.Sequential)] struct ROW { public uint state; public uint localAddr; public uint localPort; public uint remoteAddr; public uint remotePort; public int owningPid; }
  [DllImport("iphlpapi.dll", SetLastError=true)] static extern uint GetExtendedTcpTable(IntPtr p, ref int pdwSize, bool bOrder, int ulAf, int TableClass, int reserved);
  public static int PortOwner(int port){
    int size=0; GetExtendedTcpTable(IntPtr.Zero, ref size, false, 2, 5, 0);
    if(size<=0) return 0;
    IntPtr buf=Marshal.AllocHGlobal(size);
    try {
      if(GetExtendedTcpTable(buf, ref size, false, 2, 5, 0)!=0) return 0;
      int n=Marshal.ReadInt32(buf); int stride=Marshal.SizeOf(typeof(ROW)); IntPtr cur=IntPtr.Add(buf,4);
      for(int i=0;i<n;i++){ var r=(ROW)Marshal.PtrToStructure(cur, typeof(ROW)); uint lp=r.localPort; int p=(int)(((lp>>8)&0xFF)|((lp&0xFF)<<8)); if(p==port && r.state==2) return r.owningPid; cur=IntPtr.Add(cur,stride); }
      return 0;
    } finally { Marshal.FreeHGlobal(buf); }
  }
  [DllImport("ntdll.dll")] static extern int NtQueryInformationProcess(IntPtr h,int cls,byte[] i,int len,out int r);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool ReadProcessMemory(IntPtr h,IntPtr a,byte[] b,uint s,out int r);
  public static string CmdLine(int pid){
    IntPtr h=OpenProcess(0x0410,false,pid); if(h==IntPtr.Zero) return null;
    try{
      byte[] pbi=new byte[48]; int rl;
      if(NtQueryInformationProcess(h,0,pbi,pbi.Length,out rl)!=0) return null;
      long peb = BitConverter.ToInt64(pbi,0x08); if(peb==0) return null;
      int rd; byte[] pebBuf=new byte[0x40];
      if(!ReadProcessMemory(h,new IntPtr(peb),pebBuf,(uint)pebBuf.Length,out rd)) return null;
      long pp=BitConverter.ToInt64(pebBuf,0x20); if(pp==0) return null;
      byte[] par=new byte[0x80];
      if(!ReadProcessMemory(h,new IntPtr(pp),par,(uint)par.Length,out rd)) return null;
      int len = par[0x70] | (par[0x71]<<8); long buf=BitConverter.ToInt64(par,0x78);
      if(len<=0||len>32768||buf==0) return null;
      byte[] txt=new byte[len];
      if(!ReadProcessMemory(h,new IntPtr(buf),txt,(uint)len,out rd)) return null;
      return Encoding.Unicode.GetString(txt);
    } finally { CloseHandle(h); }
  }
  // ---- PnP presente sin WMI/CIM (no cuelga) -------------------------------
  // Sustituye Get-CimInstance Win32_PnPEntity, que en algunos entornos se
  // cuelga de forma indefinida. Usa setupapi (SetupDiGetClassDevs/DIGCF_PRESENT)
  // para la maquinaria que YA usa el hardware FTDI y enumera cada nodo
  // leyendo su InstanceId (SetupDiGetDeviceInstanceIdW) y su nombre descriptivo.
  // Devuelve una sola cadena: filas "InstanceId<TAB>Name" separadas por \n.
  [DllImport("setupapi.dll", CharSet=CharSet.Auto, SetLastError=true)] static extern IntPtr SetupDiGetClassDevs(IntPtr ClassGuid, IntPtr Enumerator, IntPtr hwndParent, uint Flags);
  [DllImport("setupapi.dll", SetLastError=true)] static extern bool SetupDiEnumDeviceInfo(IntPtr DeviceInfoSet, uint MemberIndex, ref SP_DEVINFO_DATA DeviceInfoData);
  [DllImport("setupapi.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern bool SetupDiGetDeviceInstanceId(IntPtr DeviceInfoSet, ref SP_DEVINFO_DATA DeviceInfoData, StringBuilder DeviceInstanceId, uint DeviceInstanceIdChars, out uint RequiredChars);
  [DllImport("setupapi.dll", SetLastError=true)] static extern bool SetupDiGetDeviceRegistryProperty(IntPtr DeviceInfoSet, ref SP_DEVINFO_DATA DeviceInfoData, uint Property, out uint PropertyRegDataType, byte[] PropertyBuffer, uint PropertyBufferSize, out uint RequiredSize);
  [DllImport("setupapi.dll")] static extern bool SetupDiDestroyDeviceInfoList(IntPtr DeviceInfoSet);
  [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Auto)] struct SP_DEVINFO_DATA { public uint cbSize; public Guid ClassGuid; public uint DevInst; public IntPtr Reserved; }
  static string GetInstanceId(IntPtr set, ref SP_DEVINFO_DATA d){
    // Retorna el InstanceId (DeviceID): p. ej. "USB\VID_0403&PID_6001\A5069RR4".
    uint cap = 512;
    while (cap <= 8192) {
      var sb = new StringBuilder((int)cap);
      uint needChars = 0;
      if (SetupDiGetDeviceInstanceId(set, ref d, sb, cap, out needChars)) return sb.ToString();
      int e = Marshal.GetLastWin32Error();
      if (e != 122) return ""; // 122=ERROR_INSUFFICIENT_BUFFER => crecer
      cap *= 2;
    }
    return "";
  }
  // SPDRP_DEVICEDESC=0x00000000, SPDRP_FRIENDLYNAME=0x0000000C
  static string RegPropText(IntPtr set, ref SP_DEVINFO_DATA d, uint prop){
    uint rt=0, need=0;
    if(!SetupDiGetDeviceRegistryProperty(set, ref d, prop, out rt, null, 0, out need)){
      int e=Marshal.GetLastWin32Error();
      if(e!=122 || need<=0 || need>65536) return ""; // 122=ERROR_INSUFFICIENT_BUFFER
    }
    byte[] buf=new byte[need];
    if(!SetupDiGetDeviceRegistryProperty(set, ref d, prop, out rt, buf, need, out need)) return "";
    // El nombre puede venir en UTF-16LE (REG_SZ) con ceros intercalados o ASCII.
    // Extraemos el contenido ASCII imprimible (suficiente para '(COMxx)' / VID_PID).
    var sb=new StringBuilder();
    foreach(byte b in buf){ if(b>=0x20 && b<0x7F) sb.Append((char)b); }
    return sb.ToString();
  }
  public static string PnpDevices(){
    IntPtr set = SetupDiGetClassDevs(IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, 0x00000002|0x00000004); // DIGCF_PRESENT|DIGCF_ALLCLASSES
    if(set==IntPtr.Zero || set==(IntPtr)(-1)) return null; // invalido / no disponible
    var sb=new StringBuilder();
    try {
      SP_DEVINFO_DATA d; d=new SP_DEVINFO_DATA(); d.cbSize=(uint)Marshal.SizeOf(typeof(SP_DEVINFO_DATA));
      for(uint i=0; SetupDiEnumDeviceInfo(set, i, ref d); i++){
        string inst=GetInstanceId(set, ref d);
        string name=RegPropText(set, ref d, 0x0C); if(name.Length==0) name=RegPropText(set, ref d, 0x00000000);
        string row=(inst.Length==0) ? name : inst+"\t"+name;
        sb.AppendLine(row);
      }
      return sb.ToString();
    } finally { SetupDiDestroyDeviceInfoList(set); }
  }
}
'@
    Add-Type -TypeDefinition $src -ErrorAction SilentlyContinue
    # Resuelve el tipo en tiempo de ejecucion (no puede usarse un literal [DshR3Primitives]
    # en el parselo del script, porque Add-Type ocurre al ejecutar).
    $asm = [System.AppDomain]::CurrentDomain.GetAssemblies()
    foreach ($a in $asm) {
        $t = $a.GetType('DshR3Primitives')
        if ($t) { $script:R3Type = $t; break }
    }
    if (-not $script:R3Type) {
        Write-Warning "R3: no se pudo compilar la primitiva nativa; se usara la via CIM conservadora."
    }
}

# Invoca un metodo estatico de la primitiva nativa por reflexion (no bloqueante).
function Invoke-R3Static {
    param([string]$Method, [object[]]$Argumentos = @())
    if (-not $script:R3Type) { Initialize-R3Primitives }
    if (-not $script:R3Type) { return $null }
    try {
        $mi = $script:R3Type.GetMethod($Method)
        if (-not $mi) { return $null }
        return $mi.Invoke($null, $Argumentos)
    } catch { return $null }
}

# Envoltorio: PID que escucha un puerto TCP (no bloqueante; devuelve 0 si nadie).
function Get-PuertoOcupadoPid {
    param([int]$Port)
    $v = Invoke-R3Static -Method 'PortOwner' -Argumentos @([int]$Port)
    if ($null -eq $v) { return 0 }
    return [int]$v
}

# Envoltorio: linea de comando de un PID (no bloqueante; vacia si no se puede).
function Get-ProcesoCmdLine {
    # Nota: el parametro se llama $ProcesoId (NO $Pid): $Pid colisiona con la
    # variable automatica de solo lectura $PID de PowerShell y el enlace del
    # parametro falla con "Cannot overwrite variable Pid ..." silenciosamente.
    param([int]$ProcesoId)
    $v = Invoke-R3Static -Method 'CmdLine' -Argumentos @([int]$ProcesoId)
    if ($null -eq $v) { return '' }
    return [string]$v
}

# Envoltorio: comprueba si un PID vive (no bloqueante).
function Test-PidVivo {
    # $ProcesoId (NO $Pid): ver nota en Get-ProcesoCmdLine.
    param([int]$ProcesoId)
    if ($ProcesoId -le 0) { return $false }
    if ($script:R3Type) {
        try { if ([bool](Invoke-R3Static -Method 'Alive' -Argumentos @([int]$ProcesoId))) { return $true } } catch { }
    }
    # Respaldo conservador: Get-Process (no WMI, acotado a un PID).
    try { return [bool](Get-Process -Id $ProcesoId -ErrorAction Stop) } catch { return $false }
}
# Envoltorio PnP presente SIN WMI/CIM (no se cuelga a diferencia de
# Get-CimInstance Win32_PnPEntity). Devuelve objetos con .DeviceID y .Name,
# o una lista vacia si setupapi no esta disponible / no hay fallback.
function Get-PnpDevicesNoCim {
    $rows = Invoke-R3Static -Method 'PnpDevices' -Argumentos @()
    $out = @()
    if ($null -eq $rows) { return $out }
    $text = [string]$rows
    foreach ($line in ($text -split "`n")) {
        $line = $line.TrimEnd("`r")
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        $parts = $line -split "`t", 2
        $id = $parts[0].Trim()
        $name = if ($parts.Count -gt 1) { $parts[1].Trim() } else { '' }
        $out += [pscustomobject]@{ DeviceID = $id; Name = $name }
    }
    return $out
}
# /Fin primitivas R3

# =========================================================================
#  Utilidades
# =========================================================================
function Write-Event {
    param(
        [string]$Kind,
        [string]$Detail,
        [string]$Origin = 'SOFTWARE_ONLY',
        [string]$InstanceId = '',
        [string]$Com = ''
    )
    $row = [ordered]@{
        ts          = (Get-Date).ToString('o')
        kind        = $Kind
        detail      = $Detail
        origin      = $Origin
        instance_id = $InstanceId
        com         = $Com
        server      = $script:ServerAlive
        browser     = $script:BrowserOpened
    }
    try {
        ($row | ConvertTo-Json -Compress) | Add-Content -Path $logFull -Encoding UTF8
    } catch { }
}

function Get-FtdiDevices {
    <#
      Enumera SOLO por PnP. Nunca abre el puerto.
      Devuelve objetos con InstanceId, Com, Vid, Pid.
    #>
    $out = @()
    if ($SimularConectado) {
        $out += [pscustomobject]@{
            InstanceId   = 'SIMULADO\VID_0403+PID_6001+SIM0001\0000'
            Com          = 'COM_SIM'
            Description  = 'Simulado (prueba)'
            Vid          = $FTDI_VID
            Pid          = $FTDI_PID
            Status       = 'OK'
            EsSimulado   = $true
        }
        return $out
    }
    # R3: setupapi (no bloqueante) en vez de Get-CimInstance Win32_PnPEntity.
    $devs = Get-PnpDevicesNoCim
    foreach ($d in $devs) {
        $id = [string]$d.DeviceID
        if ($id -notmatch 'VID_0403') { continue }
        if ($id -notmatch 'PID_6001') { continue }
        # El COM solo aparece en el nodo "USB Serial Port (COMxx)".
        $com = ''
        $m = [regex]::Match([string]$d.Name, '\((COM\d+)\)')
        if ($m.Success) { $com = $m.Groups[1].Value }
        $out += [pscustomobject]@{
            InstanceId  = $id
            Com         = $com
            Description = [string]$d.Name
            Vid         = $FTDI_VID
            Pid         = $FTDI_PID
            Status      = 'OK'
            EsSimulado  = $false
        }
    }
    return $out
}

function Get-DispositivoValidado {
    <#
      Configuracion persistente del dispositivo validado.
      Si existe, solo ese InstanceId se considera la placa legitima.
    #>
    if (Test-Path $deviceCfgFile) {
        try {
            $j = Get-Content $deviceCfgFile -Raw -ErrorAction Stop | ConvertFrom-Json
            if ($j.instance_id) { return [string]$j.instance_id }
        } catch { }
    }
    return ''
}

function Get-ComDelPuerto {
    <#
      El COM NO esta en el nodo "USB Serial Converter", sino en OTRO nodo PnP
      llamado "USB Serial Port (COMxx)" cuyo DeviceID contiene el mismo
      numero de serie.

      Ejemplo real de este equipo:
        converter: USB\VID_0403&PID_6001\A5069RR4
        port     : FTDIBUS\VID_0403+PID_6001+A5069RR4A\0000   -> COM11

      Bug corregido 2026-11-14: el regex del serial exigia un separador '+'
      o '&' justo antes de la barra, pero en el InstanceId del converter el
      serial va directamente tras '\\'. El COM nunca se encontraba.
    #>
    param([string]$InstanceId)
    if ($SimularConectado) { return 'COM_SIM' }
    if (-not $InstanceId) { return '' }
    $serial = ''
    # '[+&]?' opcional: cubre USB\VID_0403&PID_6001\<serial> y variantes.
    $m = [regex]::Match($InstanceId, 'PID_6001[+&]?\\([^\\]+)$')
    if ($m.Success) { $serial = $m.Groups[1].Value.Trim() }
    try {
        # R3: setupapi (no bloqueante) en vez de Get-CimInstance Win32_PnPEntity.
        $devs = @(Get-PnpDevicesNoCim | Where-Object { $_.Name -match '\(COM\d+\)' })
        if ($serial) {
            foreach ($d in $devs) {
                if ([string]$d.DeviceID -like "*$serial*") {
                    $mc = [regex]::Match([string]$d.Name, '\((COM\d+)\)')
                    if ($mc.Success) { return $mc.Groups[1].Value }
                }
            }
        }
        # Fallback: primer puerto serie sobre VID 0403 / PID 6001 enumerado.
        foreach ($d in $devs) {
            $id = [string]$d.DeviceID
            if ($id -match 'VID_0403' -and $id -match 'PID_6001') {
                $mc = [regex]::Match([string]$d.Name, '\((COM\d+)\)')
                if ($mc.Success) { return $mc.Groups[1].Value }
            }
        }
    } catch { }
    return ''
}

function Test-WebApp {
    <# HTTP 200 real en /api/status. No basta con que el puerto abra.
       REFRESCA $script:ServerAlive con el resultado REAL de esta sonda:
       evita el campo 'server' desfasado (R1) al escribir eventos. #>
    $ok = $false
    try {
        $r = Invoke-WebRequest -Uri $HEALTH_URL -TimeoutSec 6 -UseBasicParsing -ErrorAction Stop
        $ok = ($r.StatusCode -eq 200)
    } catch {
        $ok = $false
    }
    $script:ServerAlive = $ok
    return $ok
}

function Get-PortOwner {
    <# PID que ESCUCHA en el puerto. No se mata: solo se identifica.
       V3 (R3): P/Invoke puro, sin Get-NetTCPConnection ni CIM, para no colgar. #>
    param([int]$Port = 8000)
    Initialize-R3Primitives
    $owner = Get-PuertoOcupadoPid -Port $Port
    if (-not $owner) { return $null }
    try {
        $p = [System.Diagnostics.Process]::GetProcessById($owner)
        if ($p) {
            return [pscustomobject]@{
                Pid  = $p.Id
                Name = $p.ProcessName
                Path = $p.Path
            }
        }
    } catch { }
    return [pscustomobject]@{ Pid = $owner; Name = ''; Path = '' }
}

function Test-ProcesoEsDelProyecto {
    <# Comprueba que el proceso pertenece a ESTE proyecto.
       V3 (R3): usa la linea de comando leida sin WMI (P/Invoke PEB). La linea
       del servidor contiene la ruta del proyecto (p. ej. servir.py / src.web.app),
       lo que identifica de forma fiable al proceso aunque su .Path sea el python
       base del venv (wrapper). No lee WMI ni puede colgarse. #>
    param($Proc)
    if (-not $Proc) { return $false }
    $pidToCheck = $null
    if ($Proc -is [pscustomobject]) { $pidToCheck = [int]$Proc.Pid }
    elseif ($Proc -is [int])       { $pidToCheck = [int]$Proc }
    elseif (-not [string]::IsNullOrEmpty($Proc.Pid)) { $pidToCheck = [int]$Proc.Pid }
    if (-not $pidToCheck -or $pidToCheck -le 0) { return $false }

    # 1) discrimina por linea de comando (contiene la raiz del proyecto).
    $cmd = Get-ProcesoCmdLine -ProcesoId $pidToCheck
    if ($cmd) {
        return ([string]$cmd).ToLower().Contains(([string]$script:Root).ToLower())
    }

    # 2) respaldo: ruta del ejecutable bajo la raiz / .venv del proyecto.
    try {
        $p = [System.Diagnostics.Process]::GetProcessById($pidToCheck)
        if ($p -and $p.Path) {
            $pathL = ([string]$p.Path).ToLower()
            $rootL = ([string]$script:Root).ToLower()
            if ($pathL.StartsWith($rootL) -or $pathL.Contains('\.venv\')) { return $true }
        }
    } catch { }
    return $false
}

function Get-InstanciaUnica {
    <#
      Lock por archivo con PID + token de propietario (owner). Evita dos
      supervisores simultaneos y, sobre todo, que un supervisor se "robe" el
      lock a si mismo o que una instancia borre el lock de otra.

      V4 (reparacion Fase B):
        - Cada instancia genera un GUID unico (owner). Solo quien escribio el
          lock como owner puede eliminarlo (Remove-InstanciaUnica).
        - Vigencia del lock sin WMI: lee el PID del archivo, verifica que siga
          VIVO (P/Invoke `Alive` + respaldo Get-Process) y que el campo
          `script` corresponda a usb_autostart.
        - Si el lock es viejo (dueño muerto) se toma. Si el dueño NO está en
          el IF de rechazo, se sobrescribe con un owner NUEVO.
        - Nunca se devuelve "ocupado" contra un lock del que se es dueño.
      Nota: se conserva el campo `script` como refuerzo, pero la decision de
      `Remove` ya NO depende de una cadenita fragil: depende del owner GUID.
    #>
    $script:InstanciaId = [guid]::NewGuid().ToString()
    $script:SoyDuenoLock = $false
    if (Test-Path $lockFile) {
        try {
            $raw = Get-Content $lockFile -Raw -ErrorAction Stop
            $j = $raw | ConvertFrom-Json
            $pidViejo = [int]$j.pid
            $ownerViejo = [string]$j.owner
            if ($pidViejo -gt 0) {
                # Si este lock ya es nuestro (owner == InstanciaId), no hay
                # conflicto: seguimos siendo dueños. Evita auto-robo.
                if ($ownerViejo -eq $script:InstanciaId) {
                    # rareza: no deberia ocurrir antes de escribir; se escribe abajo
                    $script:SoyDuenoLock = $true
                } else {
                    $vivo = Test-PidVivo -ProcesoId $pidViejo
                    if ($vivo) {
                        $scriptCampo = [string]$j.script
                        if ($scriptCampo -like '*usb_autostart*') {
                            return $false   # ya hay un supervisor vivo con este script
                        }
                    }
                }
            }
        } catch { }
    }
    try {
        ([ordered]@{
            pid        = $PID
            started_at = (Get-Date).ToString('o')
            owner      = $script:InstanciaId          # token unico de la instancia
            script     = $PSCommandPath
        } | ConvertTo-Json -Compress) | Set-Content -Path $lockFile -Encoding UTF8
        $script:SoyDuenoLock = $true
    } catch { }
    return $true
}

function Remove-InstanciaUnica {
    <#
      Elimina el lock SOLO si esta instancia es su dueño (owner GUID y PID).
      Asi, la salida de una instancia NUNCA borra el lock de otra que siga
      corriendo.
    #>
    if (-not $script:SoyDuenoLock) { return }
    try {
        if (Test-Path $lockFile) {
            $j = Get-Content $lockFile -Raw | ConvertFrom-Json
            if ([string]$j.owner -eq $script:InstanciaId -and [int]$j.pid -eq $PID) {
                Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
            }
        }
    } catch { }
}

function Update-HeartbeatInstanciaUnica {
    <#
      Refresca el lock como prueba de vida del bucle. Se llama en cada
      iteracion; solo escribe cuando han pasado 60 s desde el ultimo heartbeat
      (evita I/O innecesario). Un lock con `heartbeat` reciente = bucle VIVO.
      En IDLE (sin FTDI) el supervisor no emite eventos, pero SÍ mantiene el
      heartbeat, lo que permite distinguir "activo en IDLE" de "proceso
      residual" en un diagnostico.
    #>
    if (-not $script:SoyDuenoLock) { return }
    try {
        if (($script:UltimoHeartbeat -eq $null) -or
            ((Get-Date) - $script:UltimoHeartbeat).TotalSeconds -ge 60) {
            $script:UltimoHeartbeat = Get-Date
            ([ordered]@{
                pid        = $PID
                started_at = (Get-Date).ToString('o')
                owner      = $script:InstanciaId
                script     = $PSCommandPath
                heartbeat  = (Get-Date).ToString('o')
            } | ConvertTo-Json -Compress) | Set-Content -Path $lockFile -Encoding UTF8
        }
    } catch { }
}

function Get-Estado {
    if (Test-Path $stateFile) {
        try {
            return (Get-Content $stateFile -Raw -ErrorAction Stop | ConvertFrom-Json)
        } catch { }
    }
    return ([pscustomobject]@{ browser_instance = ''; last_seen = '' })
}

function Set-Estado {
    param($Estado)
    try {
        ($Estado | ConvertTo-Json -Compress) | Set-Content -Path $stateFile -Encoding UTF8
    } catch { }
}

function Start-WebApp {
    <#
      Arranca el servidor con el LANZADOR OFICIAL del proyecto (servir.py),
      que ya comprueba dependencias, reutiliza un servidor sano y espera
      /api/status. No se inventa otro mecanismo.
    #>
    param([string]$Com)
    $py = Join-Path $script:Root '.venv\Scripts\python.exe'
    if (-not (Test-Path $py)) {
        Write-Host "  ERROR: falta .venv\Scripts\python.exe" -ForegroundColor Red
        return $null
    }
    $argv = @(
        'scripts\servir.py',
        '--http-port', "$HttpPort"
    )
    if ($Com -and $Com -match '^COM\d+$') {
        $argv += @('--port', $Com)
    }
    Write-Host "  lanzando servir.py ($($argv -join ' '))" -ForegroundColor Cyan
    try {
        $p = Start-Process -FilePath $py -ArgumentList $argv `
             -WorkingDirectory $script:Root -WindowStyle Hidden -PassThru
        return $p
    } catch {
        Write-Host "  ERROR al lanzar servir.py: $_" -ForegroundColor Red
        return $null
    }
}

function Wait-WebApp {
    <# Espera HTTP 200 hasta ServerWaitSeconds. #>
    param([int]$Acotado = 0)
    $limite = if ($Acotado -gt 0) { $Acotado } else { $ServerWaitSeconds }
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt $limite) {
        if (Test-WebApp) { return $true }
        Start-Sleep -Milliseconds 900
    }
    return $false
}

function Open-AppBrowser {
    param([string]$InstanceId)
    if ($NoBrowser) { return $false }
    try {
        Start-Process $APP_URL | Out-Null
        return $true
    } catch {
        Write-Host "  no se pudo abrir el navegador: $_" -ForegroundColor Yellow
        return $false
    }
}

# =========================================================================
#  Arranque
# =========================================================================
if (-not (Get-InstanciaUnica)) {
    Write-Host "Ya hay un supervisor usb_autostart activo. Se sale." -ForegroundColor Yellow
    exit 3
}

$script:ServerAlive = $false
$script:BrowserOpened = $false
$script:LastInstance = ''
$script:LastCom = ''
$script:PrevPresent = $false
$script:BrowserFor = ''      # InstanceId para el que ya se abrio el navegador
$script:UltimoHeartbeat = $null   # prueba de vida del bucle (Fase B repair)

Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ' SUPERVISOR USB — autostart de la webapp (SDD-P5.3)' -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host "  VID/PID        : $FTDI_VID/$FTDI_PID"
Write-Host "  intervalo      : ${IntervalSeconds}s   debounce: ${DebounceSeconds}s"
Write-Host "  URL            : $APP_URL"
Write-Host "  abrir navegador: $(-not $NoBrowser)"
Write-Host '  (NO abre el puerto COM, NO envia comandos, NO flashea)'
if ($SimularConectado) {
    Write-Host '  MODO PRUEBA: dispositivo SIMULADO — NO ES HARDWARE REAL' -ForegroundColor Yellow
}
Write-Host ''

$validado = Get-DispositivoValidado
if ($validado) {
    Write-Host "  dispositivo validado: $validado" -ForegroundColor DarkGray
    Write-Host ''
}

$inicio = Get-Date
$iter = 0
$exitCode = 0

try {
    while ($true) {
        $iter++

        # Prueba de vida: refresca el lock cada 60 s para demostrar que el
        # bucle sigue activo, incluso en IDLE (sin FTDI). No toca COM ni GPIO.
        Update-HeartbeatInstanciaUnica

        # --- 1. Deteccion (sin abrir COM) ---
        $devs = Get-FtdiDevices
        $presente = ($devs.Count -gt 0)
        $inst = ''
        $com = ''
        if ($presente) {
            $d = $devs[0]
            $inst = $d.InstanceId
            $com = $d.Com
            if (-not $com) { $com = Get-ComDelPuerto -InstanceId $inst }
            $script:LastInstance = $inst
            $script:LastCom = $com
        }

        # Restriccion: si hay dispositivo validado, exigir que coincida
        if ($presente -and $validado -and $inst -ne $validado) {
            $presente = $false
            $inst = ''
            if ($iter -eq 1) {
                Write-Host "  ignorado: el FTDI presente no es el dispositivo validado" -ForegroundColor DarkYellow
            }
        }

        $script:ServerAlive = Test-WebApp

        # --- 2. Transicion de conexion (con debounce) ---
        if ($presente -and -not $script:PrevPresent) {
            # Espera de estabilizacion: Windows puede enumerar en dos pasos
            Start-Sleep -Seconds $DebounceSeconds
            $devs2 = Get-FtdiDevices
            if ($devs2.Count -eq 0) {
                Write-Host "  debounce: el dispositivo desaparecio; se ignora el evento" -ForegroundColor DarkGray
                $presente = $false
                $inst = ''
            } else {
                $inst = $devs2[0].InstanceId
                $com = $devs2[0].Com
                if (-not $com) { $com = Get-ComDelPuerto -InstanceId $inst }
                $script:BrowserFor = ''
                $origen = if ($SimularConectado) { 'SIMULATED' } else { 'HARDWARE_VERIFIED' }
                Write-Host ''
                Write-Host "  [CONECTADO] FTDI detectado" -ForegroundColor Green
                Write-Host "              instancia: $inst" -ForegroundColor DarkGray
                Write-Host "              COM      : $(if ($com) { $com } else { 'no expuesto aun' })" -ForegroundColor DarkGray
                Write-Event -Kind 'ftdi_conectado' `
                    -Detail "FTDI detectado: $(if ($com) { $com } else { 'sin COM' })" `
                    -Origin $origen -InstanceId $inst -Com $com

                # --- 3. Servidor: reutilizar o arrancar ---
                if (Test-WebApp) {
                    $script:ServerAlive = $true
                    Write-Host "  servidor ya ACTIVO: se reutiliza (no se duplica)" -ForegroundColor DarkGray
                    Write-Event -Kind 'servidor_reutilizado' -Detail 'ya respondia HTTP 200' `
                        -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                } else {
                    # R2: verificacion progresiva antes de decidir lanzar. El primer
                    # 'false' puede ser un servidor del proyecto todavia arrancando;
                    # re-sondear con esperas cortas evita lanzar un duplicado (carrera
                    # entre la comprobacion y el arranque).
                    $servidorVivo = $false
                    foreach ($paso in 1..3) {
                        Start-Sleep -Milliseconds 600
                        if (Test-WebApp) { $servidorVivo = $true; break }
                    }

                    if ($servidorVivo) {
                        $script:ServerAlive = $true
                        Write-Host "  servidor reaparecio ACTIVO tras la espera: se reutiliza" -ForegroundColor DarkGray
                        Write-Event -Kind 'servidor_reutilizado' -Detail 'respondio tras la re-sonda' `
                            -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                    }
                    else {
                        # Nadie responde tras la re-sonda. Identificar al dueno del puerto.
                        $owner = Get-PortOwner -Port $HttpPort
                        if ($owner) {
                            if (Test-ProcesoEsDelProyecto -Proc $owner) {
                                # Es nuestro proceso, solo aun no responde HTTP 200: SIGUE activo,
                                # no se lanza un segundo servidor (R2: una sola instancia valida).
                                Write-Host "  puerto $HttpPort del proyecto (PID $($owner.Pid)) aun sin responder; SIGUE activo, no se duplica" -ForegroundColor Yellow
                                Write-Event -Kind 'servidor_reutilizado' -Detail "PID $($owner.Pid) del proyecto sin HTTP 200; SIGUE activo, sin duplicar" `
                                    -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                            } else {
                                Write-Host "  CONFLICTO: el puerto $HttpPort lo ocupa '$($owner.Name)' (PID $($owner.Pid))" -ForegroundColor Red
                                Write-Host "            NO es de este proyecto. No se mata. Autostart detenido." -ForegroundColor Red
                                Write-Event -Kind 'conflicto_puerto' `
                                    -Detail "PID $($owner.Pid) $($owner.Name) no pertenece al proyecto" `
                                    -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                                $exitCode = 4
                                break
                            }
                        }
                        else {
                            # Nadie escucha en el puerto: arrancar.
                            Write-Host "  arrancando el servidor Python..." -ForegroundColor Cyan
                            $proc = Start-WebApp -Com $com
                            if ($proc) {
                                Write-Event -Kind 'servidor_arrancado' -Detail "PID $($proc.Id)" `
                                    -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                                if (Wait-WebApp) {
                                    $script:ServerAlive = $true
                                    Write-Host "  servidor LISTO -> $APP_URL" -ForegroundColor Green
                                    Write-Event -Kind 'servidor_listo' -Detail 'HTTP 200 en /api/status' `
                                        -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                                } else {
                                    Write-Host "  AVISO: no respondio /api/status en ${ServerWaitSeconds}s" -ForegroundColor Yellow
                                    Write-Event -Kind 'servidor_sin_respuesta' -Detail "sin HTTP 200 en ${ServerWaitSeconds}s" `
                                        -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                                }
                            } else {
                                Write-Host "  ERROR: no se pudo lanzar el servidor" -ForegroundColor Red
                                Write-Event -Kind 'servidor_error' -Detail 'no se pudo lanzar' `
                                    -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                            }
                        }
                    }
                }

                # --- 4. Navegador: una sola vez por conexion ---
                if (Test-WebApp) {
                    $script:ServerAlive = $true
                    $estado = Get-Estado
                    if ($estado.browser_instance -ne $inst) {
                        if (Open-AppBrowser -InstanceId $inst) {
                            $script:BrowserOpened = $true
                            Write-Host "  navegador abierto (una vez para esta conexion)" -ForegroundColor Green
                            Write-Event -Kind 'navegador_abierto' -Detail $APP_URL `
                                -Origin 'SOFTWARE_ONLY' -InstanceId $inst -Com $com
                        }
                        Set-Estado ([pscustomobject]@{
                            browser_instance = $inst
                            last_seen        = (Get-Date).ToString('o')
                        })
                    } else {
                        Write-Host "  navegador ya abierto para esta conexion (no se duplica)" -ForegroundColor DarkGray
                    }
                } else {
                    Write-Host "  navegador NO abierto: el servidor no responde HTTP 200" -ForegroundColor Yellow
                }
                Write-Host ''
            }
        }
        elseif (-not $presente -and $script:PrevPresent) {
            Write-Host ''
            Write-Host "  [DESCONECTADO] FTDI retirado" -ForegroundColor Yellow
            Write-Host "                 el servidor Python SIGUE activo (no se cierra)" -ForegroundColor DarkGray
            Write-Host "                 cámara: NO CONFIRMADA · LED: NO CONFIRMADO" -ForegroundColor DarkGray
            Write-Event -Kind 'ftdi_desconectado' `
                -Detail 'dispositivo retirado; servidor se mantiene' `
                -Origin 'SOFTWARE_ONLY' -InstanceId $script:LastInstance -Com $script:LastCom
            # Al desconectar se olvida el navegador: la proxima conexion reabre.
            Set-Estado ([pscustomobject]@{
                browser_instance = ''
                last_seen        = (Get-Date).ToString('o')
            })
            $script:BrowserFor = ''
            Write-Host ''
        }

        $script:PrevPresent = $presente

        # --- 5. Condiciones de salida ---
        if ($Once) { break }
        if ($DurationSeconds -gt 0 -and ((Get-Date) - $inicio).TotalSeconds -ge $DurationSeconds) {
            Write-Host "  tiempo cumplido (${DurationSeconds}s); terminando" -ForegroundColor Cyan
            break
        }
        Start-Sleep -Seconds $IntervalSeconds
    }
}
finally {
    Remove-InstanciaUnica
}

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host " iteraciones : $iter"
Write-Host " FTDI        : $(if ($script:LastInstance) { 'detectado' } else { 'no detectado' })"
if ($script:LastCom) { Write-Host " COM         : $($script:LastCom)" }
Write-Host " servidor    : $(if (Test-WebApp) { 'ACTIVO (HTTP 200)' } else { 'no responde' })"
Write-Host " log         : $LogPath"
Write-Host '==============================================================' -ForegroundColor Cyan

exit $exitCode