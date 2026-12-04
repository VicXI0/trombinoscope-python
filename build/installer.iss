; Installateur du trombinoscope (Inno Setup 6)
; Compiler avec : uv run build/build_installer.py
; (le script passe la version de pyproject.toml avec /DMyAppVersion=...)
; Les chemins relatifs sont relatifs au dossier de ce fichier (build\).

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#define MyAppName "Trombinoscope"
#define MyAppPublisher "TP3 Licence Informatique"
#define MyAppExeName "trombinoscope.exe"

[Setup]
; identifiant unique du logiciel : ne JAMAIS le changer d'une version à l'autre
; (sinon Windows croit que c'est un autre programme et on a deux installations)
AppId={{6F1D2B7A-3C84-4E59-A0B2-9D7E5C41F823}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}
; {autopf} = Program Files si admin, sinon %LOCALAPPDATA%\Programs
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; pas besoin d'être administrateur : installation pour l'utilisateur courant
; (l'utilisateur peut quand même choisir "pour tous les utilisateurs")
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
; le programme compilé par Nuitka est en 64 bits
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=trombinoscope_setup_{#MyAppVersion}
SetupIconFile=..\trombi_app\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
; case à cocher dans l'assistant (décochée par défaut)
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; tout le dossier produit par Nuitka (exe + DLL + Qt + assets)
Source: "..\dist\main.dist\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; raccourci dans le menu Démarrer
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autoprograms}\Désinstaller {#MyAppName}"; Filename: "{uninstallexe}"
; raccourci sur le bureau seulement si la case est cochée
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; case "Lancer Trombinoscope" à la fin de l'installation
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

; Pas de [UninstallDelete] pour Documents\trombi : les trombinoscopes appartiennent à
; l'utilisateur, on ne les supprime pas à la désinstallation (voir rapport Q9.4).
