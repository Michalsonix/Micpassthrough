; Inno Setup script for Micpassthrough
; Wymaga Inno Setup 6+
;
; PRZYGOTOWANIE PRZED KOMPILACJĄ:
; 1. Pobierz VBCABLE_Driver_Pack*.zip z https://vb-audio.com/Cable/
; 2. Rozpakuj CAŁĄ zawartość do: installer\vbcable\
;    Musi tam być: VBCABLE_Setup_x64.exe
; 3. Skompiluj build.bat
; 4. Skompiluj ten .iss w Inno Setup

#define MyAppName "Micpassthrough"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Michalsonix"
#define MyAppURL "https://github.com/Michalsonix"
#define MyAppExeName "Micpassthrough.exe"

[Setup]
AppId={{B6F3F2A1-2D7E-4D9F-9E3B-MICPASSTHROUGH}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputBaseFilename=Micpassthrough_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "polish";  MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "german";  MessagesFile: "compiler:Languages\German.isl"
Name: "french";  MessagesFile: "compiler:Languages\French.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon";   Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "installvbcable"; Description: "Uruchom instalator VB-Audio Virtual Cable (wymagany do wirtualnego mikrofonu)"; GroupDescription: "Sterowniki:"

[Files]
Source: "..\dist\Micpassthrough.exe"; DestDir: "{app}"; Flags: ignoreversion
; Cały pakiet VB-Cable kopiowany do katalogu tymczasowego instalatora
Source: "vbcable\*"; DestDir: "{tmp}\vbcable"; Flags: deleteafterinstall recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Odinstaluj {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Po skopiowaniu plików: OTWIERAMY GUI instalatora VB-Cable
; Użytkownik klika "Install Driver". Instalator Micpassthrough czeka aż okno
; VB-Cable zostanie zamknięte, a potem leci dalej.
Filename: "{tmp}\vbcable\VBCABLE_Setup_x64.exe"; \
  StatusMsg: "Uruchamiam instalator VB-Audio Cable (kliknij 'Install Driver' i zatwierdź UAC)..."; \
  Flags: waituntilterminated; \
  Tasks: installvbcable

Filename: "{app}\{#MyAppExeName}"; Description: "Uruchom {#MyAppName}"; Flags: nowait postinstall skipifsilent
