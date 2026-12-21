[Setup]
AppName=Lyra
AppVersion=0.1.0-win
AppPublisher=stralergia
DefaultDirName={localappdata}\Programs\Lyra
DefaultGroupName=Lyra
OutputDir=dist\installer
OutputBaseFilename=Lyra-Setup
SetupIconFile=assets\lyra.ico
UninstallDisplayIcon={app}\Lyra.exe
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes

[Tasks]
Name: "desktopicon"; Description: "Masaustu kisayolu olustur"; GroupDescription: "Ek secenekler:"; Flags: unchecked

[Files]
Source: "dist\Lyra\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Lyra"; Filename: "{app}\Lyra.exe"; IconFilename: "{app}\Lyra.exe"
Name: "{autodesktop}\Lyra"; Filename: "{app}\Lyra.exe"; IconFilename: "{app}\Lyra.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Lyra.exe"; Description: "Lyra'yi baslat"; Flags: nowait postinstall skipifsilent
