param([string]$Install = 'false')
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
New-Item evidence -ItemType Directory -Force | Out-Null
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole('Administrators')
$store = "$env:windir/System32/DriverStore/FileRepository"
$os = Get-CimInstance Win32_OperatingSystem
$guard = Get-CimInstance -Namespace root/Microsoft/Windows/DeviceGuard -ClassName Win32_DeviceGuard -ErrorAction SilentlyContinue
$baseline = @(Get-PnpDevice -PresentOnly)
$packages = @(Get-ChildItem $store -Directory -Filter 'usbip*')
@{
  commit=$env:GITHUB_SHA; image=$env:ImageVersion; os=$os.Caption; build=$os.BuildNumber
  arch=$env:PROCESSOR_ARCHITECTURE; admin=$admin; secureBoot=$(try { Confirm-SecureBootUEFI } catch { 'unknown' })
  securityServicesRunning=$guard.SecurityServicesRunning; usbipPackages=$packages.Count
  ports=@([IO.Ports.SerialPort]::GetPortNames()); devices=$baseline.Count
} | ConvertTo-Json | Tee-Object evidence/environment.json
$readonlyPush = $Install -eq 'false' -and $env:GITHUB_EVENT_NAME -eq 'push' -and $env:GITHUB_REF -eq 'refs/heads/test/a1-windows-driver'
$requested = $env:GITHUB_EVENT_NAME -eq 'push' -and $env:GITHUB_ACTOR -eq 'jaeckzeng' -and $env:GITHUB_WORKFLOW -eq 'Owner requested A1' -and $env:APPROVED_REVISION -eq (git rev-parse HEAD)
if (!$readonlyPush -and ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:GITHUB_REF -ne 'refs/heads/main' -or
    (!$requested -and $env:GITHUB_EVENT_NAME -ne 'workflow_dispatch') -or $env:GITHUB_REPOSITORY -ne 'jaeckzeng/Serial-MCP-Gateway')) { throw 'BLOCKED_ENV: hosted main dispatch required' }
if (!$admin -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or $packages.Count -or
    (Test-Path "$env:ProgramFiles/USBip") -or ($baseline | Where-Object FriendlyName -Match 'USBip') -or
    (Get-Service -Name 'usbip*' -ErrorAction SilentlyContinue)) { throw 'BLOCKED_ENV: incompatible or shared runner' }
if (!$readonlyPush) { ./scripts/build-probe.ps1 }
$tag = 'v.0.9.8.1'
$file = 'USBip-0.9.8.1-x64.exe'
$expected = '38cad6d4432b52d5bb9409d9ad03b72fdffc4ada4cd3a48fbeca1a2752a8518a'
$url = "https://github.com/vadimgrn/usbip-win2/releases/download/$tag/$file"
$release = Invoke-RestMethod "https://api.github.com/repos/vadimgrn/usbip-win2/releases/tags/$tag"
$asset = @($release.assets | Where-Object name -eq $file)
Write-Host "Release digest $($asset[0].digest)"
if ($asset.Count -ne 1 -or $asset[0].browser_download_url -ne $url -or $asset[0].digest -ne "sha256:$expected") { throw 'Missing or mismatched release digest' }
$exe = Join-Path $env:RUNNER_TEMP $file
Invoke-WebRequest $url -OutFile $exe
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash
$sig = Get-AuthenticodeSignature $exe
"$url $hash installer=$($sig.Status)" | Tee-Object evidence/source.txt
if ($hash -ne $expected -or $sig.Status -ne 'Valid') { throw 'Installer integrity failure' }
if ($Install -ne 'true') { 'Preflight only' | Set-Content evidence/preflight.txt; return }
$seeds = @(1..2 | ForEach-Object { [guid]::NewGuid().ToString('N').Substring(0,10).ToUpperInvariant() })
foreach ($seed in $seeds) {
  if (Get-PnpDevice | Where-Object InstanceId -Like "*SL$seed") { throw 'Serial collision' }
}
$seeds | Set-Content evidence/owned.txt
foreach ($round in 1,2) {
  $env:GITHUB_RUN_ID | Set-Content "$env:RUNNER_TEMP/gateway-install.marker"
  $p = Start-Process $exe -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /RESTARTEXITCODE=3010' -PassThru -Wait
  "install=$($p.ExitCode)" | Tee-Object "evidence/install-$round.txt"
  if ($p.ExitCode -eq 3010) { Write-Warning 'Restart pending. Only test a functioning live controller. No reboot certification.' }
  if ($p.ExitCode -notin 0,3010) { throw 'Installation failed' }
  foreach ($driver in 'usbip2_ude','usbip2_filter') {
    $dirs = @(Get-ChildItem $store -Directory -Filter "$driver.inf_*")
    if ($dirs.Count -ne 1) { throw "Driver store mismatch $driver" }
    foreach ($ext in 'inf','sys','cat') {
      $path = Join-Path $dirs[0].FullName "$driver.$ext"
      "$driver.$ext $((Get-FileHash $path).Hash)" | Add-Content "evidence/install-$round.txt"
      if ($ext -eq 'inf') { continue }
      $s = Get-AuthenticodeSignature $path
      "$($s.Status) $($s.SignerCertificate.Subject) $($s.SignerCertificate.Thumbprint)" | Add-Content "evidence/install-$round.txt"
      if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'CN=Microsoft Windows Hardware Compatibility Publisher,') { throw 'Driver trust failure' }
    }
  }
  Get-Content "evidence/install-$round.txt"
  $nodes = @(Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -like '*USBip*' -or $_.InstanceId -like 'ROOT\USBIP*' })
  $nodes | Select-Object Status,FriendlyName,Problem | Format-Table
  if (!$nodes.Count -or ($nodes | Where-Object Status -ne OK)) { throw 'BLOCKED_ENV: controller not ready' }
  & "$env:ProgramFiles/USBip/usbip.exe" port
  if ($LASTEXITCODE) { throw 'BLOCKED_ENV: VHCI unavailable' }
  if ($round -eq 1) {
    & ./upstream/target/debug/examples/gateway_probe.exe @seeds 2>&1 | Tee-Object evidence/probe.txt
    if ($LASTEXITCODE) { throw "Loopback failed $LASTEXITCODE" }
  }
  ./scripts/cleanup-driver.ps1
}
