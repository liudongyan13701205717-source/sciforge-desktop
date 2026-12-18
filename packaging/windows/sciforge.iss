; sciforge-desktop Windows 安装器（Inno Setup 6）
; 构建：ISCC.exe packaging\windows\sciforge.iss（先跑 scripts\build_pyinstaller.py）

#define MyAppName "sciforge-desktop"
#define MyAppVersion GetEnv("APP_VERSION")
#if MyAppVersion == ""
#define MyAppVersion "0.1.0"
#endif
#define MyAppPublisher "sciforge"
#define MyAppExeName "sciforge-desktop.exe"
#define DistDir GetEnv("DIST_DIR")
#if DistDir == ""
#define DistDir "..\..\dist\sciforge-desktop"
#endif

[Setup]
AppId={{8A7C6D51-9B4E-4F3A-8C2D-5E1A7B0F9C33}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=..\..\dist\installer
OutputBaseFilename={#MyAppName}-setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; PyInstaller onedir 全量（含 _internal）
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 只卸程序目录；~/.sciforge-desktop 用户数据不碰
Type: filesandordirs; Name: "{app}"
