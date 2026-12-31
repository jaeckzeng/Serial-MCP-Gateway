$ErrorActionPreference='Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:GITHUB_ACTOR -ne 'jaeckzeng' -or $env:GITHUB_REF -ne 'refs/heads/main') {throw 'Isolated owner run only'}
$dir="$env:ProgramFiles/SerialMCPGateway"
if ((Test-Path $dir) -or (Test-Path "$env:ProgramData/SerialMCPGateway") -or (Get-Service SerialMCPGateway -ErrorAction SilentlyContinue) -or (Get-ChildItem "$env:windir/System32/DriverStore/FileRepository" -Filter 'usbip*')) {throw 'Existing resources'}
$exe=(Resolve-Path 'out/SerialMCPGateway-0.2.0-x64.exe').Path
try {
    $p=Start-Process $exe -Wait -PassThru -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /RESTARTEXITCODE=3010 /LOG=setup-test.log'
    Write-Host "setup=$($p.ExitCode)"
    if (Test-Path "$env:ProgramData/SerialMCPGateway/setup-error.txt") { Get-Content "$env:ProgramData/SerialMCPGateway/setup-error.txt" }
    if ($p.ExitCode -notin 0,3010) {throw 'Install failed'}
    if (!(Test-Path "$env:ProgramData/SerialMCPGateway/access.json")) {
        Write-Host 'No keys after installation. Capturing installer diagnostics'
        Get-Service SerialMCPGateway -ErrorAction SilentlyContinue
        Get-ChildItem "$env:ProgramData/SerialMCPGateway" -ErrorAction SilentlyContinue | Select-Object Name
        & "$env:windir/System32/WindowsPowerShell/v1.0/powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "$dir/setup.ps1" Install
        throw 'Initial provisioning failed'
    }
    python -c "from gateway.control import request; assert request('status')['status']==[]"
    if ($LASTEXITCODE) {throw 'IPC failed'}
    $ui=Start-Process "$dir/ui/GatewayUI.exe" -PassThru
    Start-Sleep 6
    try {
        $ui.Refresh()
        if ($ui.HasExited -or $ui.MainWindowTitle -ne 'Serial MCP Gateway') {throw 'Dashboard startup failed'}
    } finally { if (!$ui.HasExited) { Stop-Process -Id $ui.Id } }
    if ((Get-Service SerialMCPGateway).Status -ne 'Running') {throw 'GUI terminated service'}
    python -m tests.virtual_windows "$dir/gateway_bridge.exe"
    if ($LASTEXITCODE) {throw 'Bridge test failed'}
    if (Test-Path 'upstream/target/debug/examples/synthetic.exe') {
        $test=Start-Process python -ArgumentList '-u -m tests.installed upstream/target/debug/examples/synthetic.exe' -NoNewWindow -PassThru
        if (!$test.WaitForExit(120000)) { taskkill.exe /T /F /PID $test.Id; throw 'Installed mapping timeout' }
        if ($test.ExitCode) {throw 'Installed mapping failure'}
    }
} finally {
    if (Test-Path setup-test.log) { Get-Content setup-test.log | Select-String 'Process exit code|Exception|Installation failed' }
    if (Test-Path "$dir/unins000.exe") {
        $un=Start-Process "$dir/unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru
        if ($un.ExitCode -or (Get-Service SerialMCPGateway -ErrorAction SilentlyContinue)) {throw 'Service removal failed'}
    }
    # Driver belongs only to this disposable run. Leave any busy controller alone.
    $driver="$env:ProgramFiles/USBip"
    if (Test-Path "$driver/usbip.exe") {
        $ports=& "$driver/usbip.exe" port
        if ($LASTEXITCODE -or ($ports -match 'usbip://|Port\s+\d+:')) {throw 'Controller busy'}
        $u=Start-Process "$driver/unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait -PassThru
        if ($u.ExitCode) {throw 'Driver cleanup failed'}
    }
}
