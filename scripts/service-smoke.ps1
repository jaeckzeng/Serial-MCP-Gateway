$ErrorActionPreference='Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Disposable runners only' }
$dir="$env:ProgramData/SerialMCPGateway"
if ((Test-Path $dir) -or (Get-Service SerialMCPGateway -ErrorAction SilentlyContinue)) { throw 'Not empty' }
New-Item -ItemType Directory $dir | Out-Null
try {
  icacls $dir /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F'
  if ($LASTEXITCODE) { throw 'ACL' }
  [Security.Principal.WindowsIdentity]::GetCurrent().User.Value | Set-Content "$dir/owner.sid" -Encoding ascii
  $exe=(Resolve-Path dist/GatewayService/GatewayService.exe).Path
  New-Service SerialMCPGateway -BinaryPathName ('"'+$exe+'"') -StartupType Manual
  Start-Service SerialMCPGateway
  foreach ($round in 1,2) {
    Start-Sleep 5
    python -c "from gateway.control import request; print(request('status')); print(request('devices').keys())"
    if ($LASTEXITCODE) { throw 'IPC failed' }
    $code = curl.exe -s -o NUL -w '%{http_code}' http://127.0.0.1:8765/mcp
    if ($code -ne '403') { throw "Unexpected unauthenticated result $code" }
    if ($round -eq 1) { Restart-Service SerialMCPGateway }
  }
} catch {
  Get-WinEvent -LogName Application -MaxEvents 30 | Where-Object ProviderName -Match 'Python|Application Error' | Format-List Message
  throw
} finally {
  Stop-Service SerialMCPGateway -ErrorAction SilentlyContinue
  sc.exe delete SerialMCPGateway
  Remove-Item -Recurse -Force $dir
}
