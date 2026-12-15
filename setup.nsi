Target amd64-unicode

Name "VortexMedia"
Icon "${STAGE}/VortexMedia.ico"
UninstallIcon "${STAGE}/VortexMedia.ico"
OutFile "dist/VortexMedia-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\VortexMedia"
RequestExecutionLevel user
SetCompressor zlib
!include "x64.nsh"
!include /CHARSET=UTF8 "windows/associations.nsh"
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
  CreateShortcut "$SMPROGRAMS\VortexMedia.lnk" "$INSTDIR\VortexMedia.exe"
  CreateShortcut "$DESKTOP\VortexMedia.lnk" "$INSTDIR\VortexMedia.exe"
  !insertmacro RegisterPlayer
  WriteRegStr HKCU "${KEY}" "DisplayName" "VortexMedia"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\VortexMedia.ico"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
SectionEnd
Section "Uninstall"
  !insertmacro UnregisterPlayer
  Delete "$SMPROGRAMS\VortexMedia.lnk"
  Delete "$DESKTOP\VortexMedia.lnk"
  !include "build/uninstall.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${KEY}"
SectionEnd
