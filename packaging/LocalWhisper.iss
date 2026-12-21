[Setup]
AppId=LocalWhisperDesktop
AppName=LocalWhisper
AppVersion=4.0.0
AppPublisher=LocalWhisper
DefaultDirName={localappdata}\Programs\LocalWhisper
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=LocalWhisper.ico
UninstallDisplayIcon={app}\LocalWhisper.exe
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=no
OutputDir=..\dist
OutputBaseFilename=LocalWhisper-4.0.0-Windows-x64
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: desktop; Description: "Create a desktop shortcut"
Name: startup; Description: "Start LocalWhisper when I sign in"; Flags: unchecked

[Files]
Source: "..\dist\LocalWhisper\*"; DestDir: "{app}"; Excludes: "\_internal\models\*"; Flags: ignoreversion recursesubdirs
Source: "..\dist\LocalWhisper\_internal\models\*"; DestDir: "{app}\_internal\models"; Flags: ignoreversion recursesubdirs nocompression

[Icons]
Name: "{userprograms}\LocalWhisper"; Filename: "{app}\LocalWhisper.exe"
Name: "{userdesktop}\LocalWhisper"; Filename: "{app}\LocalWhisper.exe"; Tasks: desktop
Name: "{userstartup}\LocalWhisper"; Filename: "{app}\LocalWhisper.exe"; Tasks: startup

[Run]
Filename: "{app}\LocalWhisper.exe"; Description: "Open LocalWhisper"; Flags: nowait postinstall skipifsilent
