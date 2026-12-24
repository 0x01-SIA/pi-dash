[Setup]
AppId=lv.0x01.pimanager
AppName=Pi Manager
AppVersion=0.4.2
AppPublisher=0x01, SIA
DefaultDirName={localappdata}\Programs\Pi Manager
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=PiManager-0.4.2-x86_64-Setup
SetupIconFile=..\pi-manager.ico
UninstallDisplayIcon={app}\Pi Manager.exe
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\build\frozen\Pi Manager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Pi Manager"; Filename: "{app}\Pi Manager.exe"
