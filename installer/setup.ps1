param([ValidateSet('Install','Remove','Stop')][string]$Mode='Install')
$ErrorActionPreference='Stop'
# Launchers may pass PowerShell 7 module paths into Windows PowerShell.
$env:PSModulePath=Join-Path $PSHOME 'Modules'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Security/Microsoft.PowerShell.Security.psd1')
function Read-InstallerDigest([string]$file) {
    $stream=[IO.File]::OpenRead($file)
    $digest=[Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($digest.ComputeHash($stream)).Replace('-','') }
    finally { $stream.Dispose(); $digest.Dispose() }
}
$ProgressPreference='SilentlyContinue'
$name='SerialMCPGateway'
$root=Join-Path $env:ProgramData $name
$exe=Join-Path $PSScriptRoot 'GatewayService.exe'
$svc=Get-CimInstance Win32_Service -Filter "Name='$name'"
if ($svc -and $svc.PathName.Trim('"') -ne $exe) { throw 'Existing service has another executable' }
if ($svc) { Stop-Service $name -Force }
if ($Mode -eq 'Stop') { return }
if ($Mode -eq 'Remove') {
    if ($svc) { sc.exe delete $name; if ($LASTEXITCODE) {throw 'Service delete failed'} }
    return
}
$created=$false
try {
    if (!(Test-Path $root)) {
        New-Item -ItemType Directory $root | Out-Null
        $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        icacls $root /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "*${sid}:(OI)(CI)RX"
        if ($LASTEXITCODE) { throw 'Data ACL' }
        $sid | Set-Content "$root/owner.sid" -Encoding ascii
    } else {
        $item=Get-Item $root
        $acl=Get-Acl $root
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or !$acl.AreAccessRulesProtected -or
            !(Test-Path "$root/owner.sid") -or $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin 'S-1-5-18','S-1-5-32-544') { throw 'Untrusted data directory' }
    }
    $trusted=$true
    $store="$env:windir/System32/DriverStore/FileRepository"
    $existing=@(Get-ChildItem $store -Directory -Filter 'usbip*')
    if (!$existing.Count) {
        $pkg=Join-Path $root 'USBip-0.9.8.1-x64.exe'
        try {
            [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
            foreach ($attempt in 1..3) {
                try {
                    Invoke-WebRequest -UseBasicParsing 'https://github.com/vadimgrn/usbip-win2/releases/download/v.0.9.8.1/USBip-0.9.8.1-x64.exe' -OutFile $pkg -TimeoutSec 90
                    break
                } catch {
                    if ($attempt -eq 3) {throw}
                    Start-Sleep 2
                }
            }
            if ((Read-InstallerDigest $pkg) -ne '38cad6d4432b52d5bb9409d9ad03b72fdffc4ada4cd3a48fbeca1a2752a8518a' -or
                (Get-AuthenticodeSignature $pkg).Status -ne 'Valid') { throw 'Driver package integrity' }
            $p=Start-Process $pkg -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /RESTARTEXITCODE=3010' -Wait -PassThru
            if ($p.ExitCode -notin 0,3010) { throw "USBip installation failed $($p.ExitCode)" }
            if ($p.ExitCode -eq 3010) { '3010' | Set-Content "$root/restart.flag" }
        } finally { Remove-Item $pkg -Force -ErrorAction SilentlyContinue }
    }
    foreach ($id in 'usbip2_ude','usbip2_filter') {
        $dirs=@(Get-ChildItem $store -Directory -Filter "$id.inf_*")
        if ($dirs.Count -ne 1) { throw "Missing or ambiguous package $id" }
        foreach ($ext in 'cat','sys') {
            $sig=Get-AuthenticodeSignature (Join-Path $dirs[0].FullName "$id.$ext")
            if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'CN=Microsoft Windows Hardware Compatibility Publisher,') { throw 'Driver signature' }
        }
    }
    if (!$svc) {
        New-Service -Name $name -DisplayName 'Serial MCP Gateway' -BinaryPathName ('"'+$exe+'"') -StartupType Automatic
        $created=$true
    }
    sc.exe failure $name reset= 86400 actions= restart/5000/restart/15000/restart/30000
    if ($LASTEXITCODE) {throw 'Recovery configuration failed'}
    Start-Service $name
    $ready=$false
    foreach ($attempt in 1..12) {
        Start-Sleep 2
        if ((Test-Path "$root/access.json") -and (Test-Path "$root/config.json")) {
            $check=Start-Process "$PSScriptRoot/ui/GatewayUI.exe" -ArgumentList '--check' -Wait -PassThru
            if ($check.ExitCode -eq 0) { $ready=$true; break }
        }
    }
    if (!$ready) { throw 'IPC readiness failed' }
    if ((Get-Service $name).Status -ne 'Running') {throw 'Service startup failed'}
} catch {
    if ($trusted) {
        "$($_.Exception.Message) at line $($_.InvocationInfo.ScriptLineNumber)" | Set-Content "$root/setup-error.txt"
    }
    if ($created) {
        Stop-Service $name -ErrorAction SilentlyContinue
        sc.exe delete $name
    }
    throw
}
