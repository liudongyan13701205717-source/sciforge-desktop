; SciForge 预配包 Windows 安装器（Inno Setup 6）
; 构建：ISCC.exe packaging\windows\sciforge-pack.iss
; 内容：python 运行时 + 科研核心 + 预配 + install.py（装到 LocalAppData，用户级，零 UAC）
; 装完自动跑 install.bat，把 MCP/Skill/插件/配置合入 %USERPROFILE%\.config\opencode

#define MyAppName "sciforge-pack"
#define MyAppVersion GetEnv("APP_VERSION")
#if MyAppVersion == ""
#define MyAppVersion "0.6.0"
#endif
#define MyAppPublisher "sciforge"
#define DistDir GetEnv("DIST_DIR")
#if DistDir == ""
#define DistDir "..\..\dist-native\sciforge-pack"
#endif

[Setup]
AppId={{7E5B2A10-93C4-4B8D-9A21-6C0F4D2E8B55}
AppName=SciForge 科研工作台
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\{#MyAppName}
DisableDirPage=no
DefaultGroupName=SciForge
UninstallDisplayIcon={app}\python\python.exe
OutputDir=..\..\dist-native\installer
OutputBaseFilename=sciforge-pack-setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加图标："

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\SciForge 科研工作台"; Filename: "{app}\install.bat"; Comment: "安装/修复 SciForge 预配"
Name: "{group}\SciForge 说明"; Filename: "{app}\README.txt"
Name: "{autodesktop}\SciForge 科研工作台"; Filename: "{app}\install.bat"; Tasks: desktopicon

[Run]
Filename: "{app}\install.bat"; Flags: runhidden waituntilterminated; StatusMsg: "正在写入 OpenCode 预配（科研核心/MCP/Skill/插件）…"
Filename: "{app}\README.txt"; Description: "查看说明"; Flags: postinstall skipifsilent shellexec

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
// 卸载时询问是否连用户数据一起清除（与旧版 sciforge.iss 行为一致）
const
  UDFlagKey = 'Software\sciforge-pack';
  UDFlagName = 'DeleteUserData';

function UserDataDir(): string;
begin
  Result := RemoveBackslashUnlessRoot(ExpandConstant('{%USERPROFILE}')) + '\.sciforge-desktop';
end;

function ConfigDir(): string;
begin
  Result := RemoveBackslashUnlessRoot(ExpandConstant('{%USERPROFILE}')) + '\.config\opencode';
end;

function InitializeUninstall(): Boolean;
var
  Choice: Integer;
  Flag: string;
  UD, CD: string;
begin
  Result := True;
  UD := UserDataDir();
  CD := ConfigDir();
  if UninstallSilent then
  begin
    if RegQueryStringValue(HKEY_CURRENT_USER, UDFlagKey, UDFlagName, Flag)
       and (Flag = '1') and DirExists(UD) then
      DelTree(UD, True, True, True);
    RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER, UDFlagKey);
    exit;
  end;
  Choice := MsgBox(
    '是否同时删除用户数据（科研核心缓存 / bing-search 源码）？' #13#10 +
    '选「是」将删除 ' + UD + #13#10 +
    '选「否」保留数据（重装后可继续使用）。' #13#10 #13#10 +
    '注意：OpenCode 配置（' + CD + '）里的会话与个人设置不会被删除；' +
    '仅 sci-forge 相关条目会被下次安装覆盖。',
    mbConfirmation, MB_YESNO);
  if Choice = IDYES then
  begin
    if DirExists(UD) then
      DelTree(UD, True, True, True);
    RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER, UDFlagKey);
  end;
end;
