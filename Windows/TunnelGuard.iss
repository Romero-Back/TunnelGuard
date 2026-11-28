#define ReleaseVersion GetEnv("TUNNELGUARD_WINDOWS_VERSION")
#if ReleaseVersion == ""
  #undef ReleaseVersion
  #define ReleaseVersion "0.1.1"
#endif

[Setup]
AppId=app.tunnelguard.windows
AppName=TunnelGuard
AppVersion={#ReleaseVersion}
AppPublisher=TunnelGuard
DefaultDirName={autopf}\TunnelGuard
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.22000
OutputDir=..
OutputBaseFilename=TunnelGuard-Windows-x64-Setup
UninstallDisplayIcon={app}\TunnelGuard.exe
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\TunnelGuard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{commonprograms}\TunnelGuard"; Filename: "{app}\TunnelGuard.exe"; WorkingDir: "{app}"
