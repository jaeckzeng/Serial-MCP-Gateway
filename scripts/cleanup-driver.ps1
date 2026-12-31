$ErrorActionPreference = 'Stop'
$marker = "$env:RUNNER_TEMP/gateway-install.marker"
if (!(Test-Path $marker)) { return }
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or !$env:GITHUB_RUN_ID -or
    (Get-Content $marker -Raw).Trim() -ne $env:GITHUB_RUN_ID) { throw 'Unowned installation' }
Get-Content "$env:windir/inf/setupapi.dev.log" -Tail 12000 |
  Select-String -Pattern 'usbip2_(ude|filter)\.(sys|cat|inf)' -AllMatches |
  ForEach-Object { "$($_.LineNumber) $($_.Matches[0].Value)" } | Add-Content evidence/pnp.txt
if (Get-Process -Name gateway_probe,usbip,wusbip -ErrorAction SilentlyContinue) { throw 'Active driver client' }
$devices = @(Get-PnpDevice -PresentOnly)
foreach ($seed in Get-Content evidence/owned.txt) {
  if ($devices | Where-Object InstanceId -Like "*SL$seed") { throw 'Live test endpoint, discard VM' }
}
$cli = "$env:ProgramFiles/USBip/usbip.exe"
if (!(Test-Path $cli)) { throw 'Partial installation, discard VM' }
$ports = & $cli port 2>&1
if ($LASTEXITCODE -or ($ports -match '127\.0\.0\.1|usbip://|Port\s+\d+\s*:')) { throw 'Controller usage uncertain, discard VM' }
$uninstall = @(Get-ChildItem "$env:ProgramFiles/USBip" -Filter 'unins*.exe')
if ($uninstall.Count -ne 1) { throw 'No unique uninstaller' }
$p = Start-Process $uninstall[0].FullName -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru
"uninstall=$($p.ExitCode)" | Add-Content evidence/cleanup.txt
if ($p.ExitCode -or (Test-Path $cli) -or
    (Get-ChildItem "$env:windir/System32/DriverStore/FileRepository" -Directory -Filter 'usbip*') -or
    (Get-PnpDevice -PresentOnly | Where-Object FriendlyName -Match 'USBip')) { throw 'Incomplete cleanup' }
Remove-Item $marker
