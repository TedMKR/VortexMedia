Target amd64-unicode

Name "VortexMedia"
OutFile "dist/VortexMedia-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\VortexMedia"
RequestExecutionLevel user
SetCompressor zlib
!include "x64.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\VortexMedia"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "Windows x64 required." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR"
  File /r "${STAGE}/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\VortexMedia.lnk" "$INSTDIR\pythonw.exe" '"$INSTDIR\player.py"' "$INSTDIR\VortexMedia.ico"
  CreateShortcut "$DESKTOP\VortexMedia.lnk" "$INSTDIR\pythonw.exe" '"$INSTDIR\player.py"' "$INSTDIR\VortexMedia.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "VortexMedia"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\VortexMedia.ico"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "0.1.3"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
SectionEnd
Section "Uninstall"
  Delete "$SMPROGRAMS\VortexMedia.lnk"
  Delete "$DESKTOP\VortexMedia.lnk"
  !include "build/uninstall.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${KEY}"
SectionEnd
