; BeatBot - ONE installer, Next-Next-Install. NOT compiled or run yet (no Inno Setup here).
; Installs the VST3 to the standard folder every DAW scans (C:\Program Files\Common Files\VST3)
; and a private Python + dependencies silently (no Python install step shown to the user).
; CI stages the payload in installer\payload\ before compiling (see .github\workflows\windows.yml).
[Setup]
AppName=BeatBot
AppVersion=0.1.0
AppPublisher=المهندس اسلام دباح
AppCopyright=تم تطوير من المهندس اسلام دباح - للتواصل 01091103633
VersionInfoDescription=مساعدك الشخصي في التوزيع والميكس والماستر
AppContact=01091103633
DefaultDirName={commonappdata}\BeatBot
DisableDirPage=yes
DisableProgramGroupPage=yes
CreateAppDir=yes
UsePreviousAppDir=no
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
OutputBaseFilename=BeatBot-Setup
Compression=lzma2/fast
SolidCompression=yes
DiskSpanning=no
WizardStyle=modern
UninstallDisplayName=BeatBot
SetupIconFile=..\assets\beatbot.ico
; wizard images must be BMP (an .ico here aborts setup at startup: "Bitmap image is not valid")
WizardImageFile=..\assets\wizard.bmp
WizardSmallImageFile=..\assets\wizard_small.bmp

[Messages]
BeveledLabel=تم تطوير من المهندس اسلام دباح - للتواصل 01091103633
WelcomeLabel2=مساعدك الشخصي في التوزيع والميكس والماستر%n%nسيتم تثبيت [name] على جهازك.

[Files]
; the plugin: standard VST3 folder, found automatically by FL Studio and any VST3 host after a plugin rescan
Source: "payload\vst3\BeatBot.vst3\*"; DestDir: "{commonpf64}\Common Files\VST3\BeatBot.vst3"; Flags: recursesubdirs createallsubdirs ignoreversion
; standalone desktop app (.exe)
Source: "payload\standalone\BeatBot.exe"; DestDir: "{commonpf64}\BeatBot"; Flags: ignoreversion
; private python (embeddable 3.10) + packages + our engine, installed silently
Source: "payload\python\*"; DestDir: "{commonappdata}\BeatBot\python"; Flags: recursesubdirs createallsubdirs ignoreversion

; Demucs weights bundled so first run needs no internet
Source: "payload\models\*"; DestDir: "{commonappdata}\BeatBot\models"; Flags: recursesubdirs createallsubdirs ignoreversion
; Microsoft VC++ runtime that torch and the plugin need, installed silently only if missing
Source: "payload\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall
Source: "payload\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{autodesktop}\BeatBot"; Filename: "{commonpf64}\BeatBot\BeatBot.exe"; IconFilename: "{commonpf64}\BeatBot\BeatBot.exe"
Name: "{autoprograms}\BeatBot"; Filename: "{commonpf64}\BeatBot\BeatBot.exe"; IconFilename: "{commonpf64}\BeatBot\BeatBot.exe"

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Installing web player runtime..."; Flags: waituntilterminated; Check: NeedsWebView2
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Installing runtime..."; Flags: waituntilterminated

; hide the internal folder (ProgramData is already hidden by Windows; this makes it explicit)
Filename: "{sys}\attrib.exe"; Parameters: "+h ""{commonappdata}\BeatBot"""; Flags: runhidden

[UninstallDelete]
Type: filesandordirs; Name: "{commonappdata}\BeatBot"
Type: filesandordirs; Name: "{commonpf64}\BeatBot"

[Messages]
FinishedLabel=BeatBot is installed. In your DAW, rescan plugins (FL Studio: Add > More plugins > Refresh), then add BeatBot like any effect on a track or the master.

[Code]
function NeedsWebView2: Boolean;
var v: String;
begin
  Result := not (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) and (v <> '') and (v <> '0.0.0.0'))
    and not (RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) and (v <> '') and (v <> '0.0.0.0'));
end;
