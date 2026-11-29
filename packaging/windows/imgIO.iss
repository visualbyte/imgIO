; imgIO installer for Windows: per-user, no administrator rights, unsigned.
;
;   ISCC.exe /DIMGIO_VERSION=0.1.0 /DIMGIO_ARCH=x64 packaging\windows\imgIO.iss
;
; Per-user is not a preference, it is what lets the updater in the PRD install
; a new version without an elevation prompt. The AppId below must never change:
; it is the identity Windows uses to replace an older install instead of
; stacking a second copy beside it.

#define MyAppName "imgIO"
#define MyAppPublisher "Vishal Gupta"
#define MyAppURL "https://github.com/visualbyte/imgIO"
#define MyAppExeName "imgIO.exe"

#ifndef IMGIO_VERSION
  #define IMGIO_VERSION "0.0.0-dev"
#endif
#ifndef IMGIO_ARCH
  #define IMGIO_ARCH "x64"
#endif

[Setup]
AppId={{A7F3C1E0-5B42-4D9A-8E67-2C9D4B1A6F83}
AppName={#MyAppName}
AppVersion={#IMGIO_VERSION}
AppVerName={#MyAppName} {#IMGIO_VERSION}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion={#IMGIO_VERSION}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} installer
DefaultDirName={localappdata}\Programs\imgIO
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=imgIO-{#IMGIO_VERSION}-windows-{#IMGIO_ARCH}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#IMGIO_VERSION}
CloseApplications=yes
SetupLogging=yes

#ifdef IMGIO_ARM64
ArchitecturesAllowed=arm64
ArchitecturesInstallIn64BitMode=arm64
#else
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourcePath}\..\..\dist\imgIO\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
