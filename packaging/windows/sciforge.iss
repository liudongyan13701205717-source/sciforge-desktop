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
DefaultDirName={localappdata}\{#MyAppName}
DisableDirPage=no
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=..\..\dist\installer
OutputBaseFilename={#MyAppName}-setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
; 用户级安装（T20-2 用户反馈：装卸全程零 UAC），目录默认 LocalAppData，可自定义
PrivilegesRequired=lowest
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
; 默认只卸程序目录；用户数据由下方卸载询问决定
Type: filesandordirs; Name: "{app}"

[Code]
// 卸载时询问是否连同用户数据（~/.sciforge-desktop）一起清除（T20-2）
const
  UDFlagKey = 'Software\sciforge-desktop';
  UDFlagName = 'DeleteUserData';

function UserDataDir(): string;
begin
  Result := RemoveBackslashUnlessRoot(ExpandConstant('{%USERPROFILE}')) + '\.sciforge-desktop';
end;

function InitializeUninstall(): Boolean;
var
  Choice: Integer;
  Flag: string;
  UD: string;
begin
  Log('InitializeUninstall entered, silent=' + IntToStr(Ord(UninstallSilent)));
  Result := True;
  UD := UserDataDir();
  if UninstallSilent then
  begin
    // 无人值守：按注册表既有标记执行（安装/升级脚本可预写）
    Log('SILENT flag=' + Flag + ' ud=' + UD + ' exists=' + IntToStr(Ord(DirExists(UD))));
    Log('SILENT query=' + IntToStr(Ord(RegQueryStringValue(HKEY_CURRENT_USER, UDFlagKey, UDFlagName, Flag))));
    if RegQueryStringValue(HKEY_CURRENT_USER, UDFlagKey, UDFlagName, Flag)
       and (Flag = '1') and DirExists(UD) then
    begin
      Log('SILENT: deleting user data ' + UD);
      DelTree(UD, True, True, True);
    end;
    RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER, UDFlagKey);
    exit;
  end;
  // 交互模式：询问（搬除程序前执行，数据此刻仍在）
  Choice := MsgBox(
    '是否同时删除用户数据（会话 / 课题 / 文献卡片 / 设置）？' #13#10 +
    '选「是」将删除 ' + UD + #13#10 +
    '选「否」保留数据（重装后可继续使用）。',
    mbConfirmation, MB_YESNO);
  if Choice = IDYES then
  begin
    if DirExists(UD) then
    begin
      Log('deleting user data ' + UD);
      DelTree(UD, True, True, True);
    end;
    RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER, UDFlagKey);
  end;
end;
