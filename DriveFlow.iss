; Instalador do DriveFlow (Inno Setup 6), nas duas marcas. Instala só para o usuário atual, sem pedir administrador.
; Gere o programa antes (marca_ui.definir_marca <marca> e PyInstaller DriveFlow.spec, que gera dist\DriveFlow\) e rode, na raiz do repositório:
;   ISCC /DMyAppVersion=X.Y.Z /DMyAppMarca=nexotool DriveFlow.iss
; A marca Nexotool vai para o site (fluxo "Publicar no site Nexotool"); cada marca tem o próprio AppId,
; e a Nexotool instala em Programs\Nexotool,
; então as duas podem ficar instaladas no mesmo computador.
#ifndef MyAppVersion
  #error Informe a versão: /DMyAppVersion=X.Y.Z
#endif
#ifndef MyAppMarca
  #define MyAppMarca "nexotool"
#endif

#define MyAppName "DriveFlow"
#define MyAppExeName "DriveFlow.exe"
#if MyAppMarca == "datarestore"
  #define MyAppPublisher "Datarestore Recuperação de Dados"
  #define MyAppId "{{A1CF0696-3748-4075-993F-85460BAB3EC4}"
  #define MyAppDir "{localappdata}\Programs\" + MyAppName
#else
  #define MyAppPublisher "Nexotool"
  #define MyAppId "{{89B3B506-619F-4DF7-9CBF-4737E4B414DC}"
  #define MyAppDir "{localappdata}\Programs\Nexotool\" + MyAppName
#endif

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={#MyAppDir}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=dist\installer
OutputBaseFilename=DriveFlow-{#MyAppMarca}-Setup-{#MyAppVersion}
SetupIconFile=icones\{#MyAppMarca}.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
CloseApplicationsFilter={#MyAppExeName}
RestartApplications=no
SetupLogging=yes
VersionInfoVersion={#MyAppVersion}

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[Files]
Source: "dist\DriveFlow\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent
