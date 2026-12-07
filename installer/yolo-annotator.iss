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
Filename: "{app}\yolo-annotator.exe"; Description: "运行 {#AppName}"; Flags: nowait postinstall skipifsilent; Check: SelfCheckPassed
Filename: "{sys}\notepad.exe"; Parameters: """{app}\使用说明.md"""; Description: "查看使用说明"; Flags: nowait postinstall skipifsilent unchecked
; 自检没通过时给一个一键导出诊断的入口，让对方把 zip 发回来。
Filename: "{app}\yolo-annotator.exe"; Parameters: "--export-diagnostics ""{userdesktop}\yolo-annotator-诊断.zip"""; Description: "导出诊断信息（发给分发者）"; Flags: postinstall nowait skipifsilent; Check: SelfCheckFailed

[Code]
var
  SelfCheckOk: Boolean;

function SelfCheckPassed: Boolean;
begin
  Result := SelfCheckOk;
end;

function SelfCheckFailed: Boolean;
begin
  Result := not SelfCheckOk;
end;

function GetCustomSetupExitCode: Integer;
begin
  // 静默安装也把自检结果交给调用方：自检没通过就不是「装好了」。
  if SelfCheckOk then
    Result := 0
  else
    Result := 8;
end;

function ReadSelfCheckMessage: String;
var
  Lines: TStringList;
  Index: Integer;
  FileName: String;
begin
  Result := '';
  FileName := ExpandConstant('{localappdata}\yolo-annotator\selfcheck-result.txt');
  if not FileExists(FileName) then
    Exit;
  Lines := TStringList.Create;
  try
    Lines.LoadFromFile(FileName);
    for Index := 0 to Lines.Count - 1 do
      if Pos('message=', Lines[Index]) = 1 then
      begin
        Result := Trim(Copy(Lines[Index], Length('message=') + 1, 240));
        Break;
      end;
  finally
    Lines.Free;
  end;
end;

procedure RunSelfCheck;
var
  ResultCode: Integer;
  Parameters: String;
begin
  Parameters := '--self-check --self-check-model yolo11n.pt --self-check-timeout 180';
  SelfCheckOk :=
    Exec(
      ExpandConstant('{app}\yolo-annotator.exe'),
      Parameters,
      ExpandConstant('{app}'),
      SW_HIDE,
      ewWaitUntilTerminated,
      ResultCode
    ) and (ResultCode = 0);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := '正在检查运行环境（首次约 10–30 秒）…';
    RunSelfCheck;
  end;
end;

procedure InitializeWizard;
begin
  WizardForm.WelcomeLabel1.Caption := '欢迎安装 ' + ExpandConstant('{#AppName}');
  WizardForm.WelcomeLabel2.Caption :=
    '安装程序会把 ' + ExpandConstant('{#AppName}') + ' 装到你的电脑上。' + #13#10 +
    '本软件离线运行，不需要另装 Python；标注数据保存在你的图片文件夹里。';
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Message: String;
begin
  if CurPageID = wpFinished then
  begin
    if SelfCheckOk then
    begin
      // 完成页的「自检已通过」是装好的断言；绿色让业主一眼分得清成功与失败。
      WizardForm.FinishedLabel.Font.Color := clGreen;
      WizardForm.FinishedLabel.Caption :=
        '安装完成，运行环境自检已通过。卸载请在「设置 → 应用」里找到「' + ExpandConstant('{#AppName}') + '」。' + #13#10 +
        '卸载不会删除你的标注数据。';
    end
    else
    begin
      Message := ReadSelfCheckMessage;
      if Message = '' then
        Message := '运行环境自检没有通过，具体原因已写入日志。';
      // 标题与原因都要红：原因在 FinishedLabel，只染标题会让「红字写原因」落空。
      WizardForm.FinishedHeadingLabel.Caption := '安装完成，但运行环境自检没有通过';
      WizardForm.FinishedHeadingLabel.Font.Color := clRed;
      WizardForm.FinishedLabel.Font.Color := clRed;
      WizardForm.FinishedLabel.Caption :=
        '安装文件已写入，但运行环境自检没有通过：' + #13#10 + Message + #13#10#13#10 +
        '请勾选下面的「导出诊断信息」，把生成的 zip 发给分发者；也可以重新运行安装包修复。';
    end;
  end;
end;
