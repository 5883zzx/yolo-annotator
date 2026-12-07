; yolo-annotator installer (ticket #32, spec #28 §2)
; Compile with:
;   ISCC.exe /DAppVersion=1.1.0 /DStageDir=<absolute staging dir> /Obuild\installer-out installer\yolo-annotator.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#ifndef StageDir
  #define StageDir "..\build\installer-stage"
#endif

#define AppName "YOLO 批量预标注工具"
#define AppPublisher "5883zzx"
#define AppURL "https://github.com/5883zzx/yolo-annotator"

[Setup]
AppId={{7C4F1A20-9D6B-4E38-B5A1-2C8E0F7D6B93}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}

DefaultDirName={autopf}\yolo-annotator
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
UsePreviousAppDir=yes
UsePreviousTasks=yes

PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

ShowLanguageDialog=no
WizardStyle=modern
DisableWelcomePage=no

Compression=lzma2/max
SolidCompression=no

OutputDir=..\build\installer-out
OutputBaseFilename=yolo-annotator-{#AppVersion}-setup
SetupIconFile=..\app.ico
Uninstallable=yes
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\yolo-annotator.exe

VersionInfoVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} 安装程序
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}

; Read-only third-party notice page before the directory page.
; No LicenseFile: AGPL does not require clicking "accept" to install.
InfoBeforeFile={#StageDir}\licenses\THIRD-PARTY-NOTICES.txt

; Close an already running copy before overwriting; do not silently restart it.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Upgrade: remove the old PyInstaller runtime before laying down the new one.
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\yolo-annotator.exe"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\yolo-annotator.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\yolo-annotator.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\yolo-annotator.exe"; Description: "运行 {#AppName}"; Flags: nowait postinstall skipifsilent
Filename: "{sys}\notepad.exe"; Parameters: """{app}\使用说明.md"""; Description: "查看使用说明"; Flags: nowait postinstall skipifsilent unchecked

[Code]
procedure InitializeWizard;
begin
  WizardForm.WelcomeLabel1.Caption := '欢迎安装 ' + ExpandConstant('{#AppName}');
  WizardForm.WelcomeLabel2.Caption :=
    '安装程序会把 ' + ExpandConstant('{#AppName}') + ' 装到你的电脑上。' + #13#10 +
    '本软件离线运行，不需要另装 Python；标注数据保存在你的图片文件夹里。';
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
    WizardForm.FinishedLabel.Caption :=
      '安装完成。卸载请在「设置 → 应用」里找到「' + ExpandConstant('{#AppName}') + '」。' + #13#10 +
      '卸载不会删除你的标注数据。';
end;
