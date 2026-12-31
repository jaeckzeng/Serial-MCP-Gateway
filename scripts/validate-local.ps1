# Read-only Windows client checks. No driver install, no COM opens, no writes to hardware.
param(
    [ValidateSet('BeforeRestart','AfterRestart','Check')][string]$Phase='Check',
    [string]$OutputDir=(Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'SerialGatewayChecks')
)
$ErrorActionPreference='Stop'
$now=Get-Date
$os=Get-CimInstance Win32_OperatingSystem
$svc=Get-CimInstance Win32_Service -Filter "Name='SerialMCPGateway'"
$drivers=@(Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -like '*USBip*' })
$secure=try { Confirm-SecureBootUEFI } catch { 'unknown' }
$guard=Get-CimInstance -Namespace root/Microsoft/Windows/DeviceGuard -ClassName Win32_DeviceGuard -ErrorAction SilentlyContinue
$port=8765
$status=try {
    $r=[Net.HttpWebRequest]::Create("http://127.0.0.1:$port/mcp")
    $r.Proxy=$null
    $r.Timeout=3000
    $resp=$r.GetResponse()
    $code=[int]$resp.StatusCode
    $resp.Dispose()
    $code
} catch {
    if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 'unavailable' }
}
$report=[ordered]@{
    phase=$Phase
    time=$now.ToString('o')
    boot=$os.LastBootUpTime.ToString('o')
    os=$os.Caption
    build=$os.BuildNumber
    arch=$os.OSArchitecture
    secureBoot=$secure
    hvci=$(if ($null -eq $guard) { 'unknown' } else { $guard.SecurityServicesRunning -contains 2 })
    service=$svc.State
    serviceStart=$svc.StartMode
    controllerCount=$drivers.Count
    controllersHealthy=($drivers.Count -gt 0 -and !($drivers | Where-Object Status -ne OK))
    anonymousHttp=$status
    anonymousDenied=($status -eq 403)
    serialCount=@([IO.Ports.SerialPort]::GetPortNames()).Count
    restartObserved='NOT_RUN'
}
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
if ($Phase -eq 'AfterRestart') {
    $before=Join-Path $OutputDir 'BeforeRestart.json'
    if (Test-Path $before) {
        $previous=Get-Content $before -Raw | ConvertFrom-Json
        $report.restartObserved=([datetime]$previous.boot -lt $os.LastBootUpTime)
    }
}
$report | ConvertTo-Json | Tee-Object -FilePath (Join-Path $OutputDir "$Phase.json")
