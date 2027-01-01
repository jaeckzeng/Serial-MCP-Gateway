[Setup]
AppId=SerialMCPGateway
AppName=Serial MCP Gateway
AppVersion=0.2.0
DefaultDirName={autopf}\SerialMCPGateway
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\out
OutputBaseFilename=SerialMCPGateway-0.2.0-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes

[Files]
Source: "..\dist\GatewayService\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\dist\GatewayUI\*"; DestDir: "{app}\ui"; Flags: recursesubdirs ignoreversion
Source: "setup.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\upstream\LICENSE"; DestDir: "{app}"; DestName: "SerialLoom-LICENSE.txt"
Source: "..\docs\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"
[Icons]
Name: "{autoprograms}\Serial MCP Gateway Demo"; Filename: "{app}\ui\GatewayUI.exe"; Parameters: "--demo"
Name: "{autoprograms}\Serial MCP Gateway"; Filename: "{app}\ui\GatewayUI.exe"
[Run]
Filename: "{app}\ui\GatewayUI.exe"; Description: "Open Serial MCP Gateway"; Flags: postinstall nowait skipifsilent runasoriginaluser; Check: ServiceReady
[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File ""{app}\setup.ps1"" Remove"; Flags: runhidden waituntilterminated; RunOnceId: "ServiceRemoval"

[Code]
var InstallFailed: Boolean;

function GetCustomSetupExitCode(): Integer;
begin
  Result := 0;
  if InstallFailed then Result := 42;
end;

function ServiceReady(): Boolean;
begin
  Result := not InstallFailed;
end;

function Manage(Mode: String): Boolean;
var Code: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "' + ExpandConstant('{app}\setup.ps1') + '" ' + Mode,
    '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\setup.ps1')) then
    if not Manage('Stop') then Result := 'Could not stop the existing service.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    InstallFailed := not Manage('Install');
    if InstallFailed then
      SuppressibleMsgBox('Installation incomplete. See the Windows event log and ProgramData\SerialMCPGateway\setup-error.txt. Run setup again to repair.', mbError, MB_OK, IDOK);
  end;
end;

function NeedRestart(): Boolean;
begin
  Result := FileExists(ExpandConstant('{commonappdata}\SerialMCPGateway\restart.flag'));
  if Result then DeleteFile(ExpandConstant('{commonappdata}\SerialMCPGateway\restart.flag'));
end;
