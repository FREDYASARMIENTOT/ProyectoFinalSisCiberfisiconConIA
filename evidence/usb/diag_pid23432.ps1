# Diagnostico Fase B - Identidad del PID 23432 (sin WMI, sin detener nada)
# Reutiliza el lector PEB probado (mismo codigo que r3_verify.ps1).
$ErrorActionPreference = 'Continue'
$target = 23432

$src = @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class DiagPeb2 {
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
}
'@
try { Add-Type -TypeDefinition $src -ErrorAction Stop; $compiled=$true } catch { $compiled=$false; "COMPILE FAIL: $($_.Exception.Message)" }
if (-not $compiled) { exit 1 }

$T = $null
foreach ($a in [System.AppDomain]::CurrentDomain.GetAssemblies()) { $t=$a.GetType('DiagPeb2'); if($t){$T=$t;break} }
function Inv([string]$m, [object[]]$a = @()) { return $T.GetMethod($m).Invoke($null, $a) }

Write-Host "=== PID $target : identidad ==="
$alive = $false
try { $alive = [bool](Inv -m 'Alive' -a @([int]$target)) } catch { }
if (-not $alive) {
    Write-Host "  VIVO        : NO (Alive=false)"
} else {
    Write-Host "  VIVO        : SI (Alive=true)"
}
$p = $null
try { $p = Get-Process -Id $target -ErrorAction Stop } catch { }
if ($p) {
    Write-Host "  Name        : $($p.ProcessName)"
    Write-Host "  StartTime   : $($p.StartTime.ToString('yyyy-MM-dd HH:mm:ss'))"
    Write-Host "  Handlest    : $($p.HandleCount)"
    Write-Host "  CPU         : $([math]::Round($p.CPU,2)) s"
}
$cmd = $null
try { $cmd = [string](Inv -m 'CmdLine' -a @([int]$target)) } catch { }
Write-Host "  CmdLine     : $cmd"
if ($cmd) {
    if ($cmd -match 'usb_autostart' ) { Write-Host "  [SUPERVISOR ?] menciona usb_autostart" }
    if ($cmd -match 'test_usb_autostart') { Write-Host "  [NOTA] es el harness de PRUEBAS, no el supervisor" }
    if ($cmd -match 'install_usb|uninstall_usb') { Write-Host "  [NOTA] instalador/desinstalador" }
    if ($cmd -match 'diag_pid|r3_verify') { Write-Host "  [NOTA] es parte de un diagnostico/scaffold" }
}

Write-Host ""
Write-Host "=== Correlacion puerto 8000 ==="
$owner = 0
try { $owner = [int](Inv -m 'PortOwner' -a @([int]8000)) } catch { }
Write-Host "  PortOwner(8000) = $owner"
if ($owner -gt 0) {
    $ocmd = $null
    try { $ocmd = [string](Inv -m 'CmdLine' -a @([int]$owner)) } catch { }
    $oalive = $false
    try { $oalive = [bool](Inv -m 'Alive' -a @([int]$owner)) } catch { }
    Write-Host "    owner alive   = $oalive"
    Write-Host "    owner cmdline = $ocmd"
}
Write-Host ""
exit 0