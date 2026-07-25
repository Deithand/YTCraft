#define MyAppName "YTCraft"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Deithand"
#define MyAppExeName "YTCraft.exe"

[Setup]
AppId={{1C5867F0-7C57-4F32-B784-CECA6A77B7E8}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\YTCraft
DefaultGroupName=YTCraft
OutputDir=..\dist
OutputBaseFilename=YTCraft-{#MyAppVersion}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}

[Files]
Source: "..\dist\YTCraft\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\YTCraft"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\YTCraft"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch YTCraft"; Flags: nowait postinstall skipifsilent

