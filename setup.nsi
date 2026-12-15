Target amd64-unicode

Name "VortexMedia"
Icon "${STAGE}/VortexMedia.ico"
UninstallIcon "${STAGE}/VortexMedia.ico"
OutFile "dist/VortexMedia-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\VortexMedia"
RequestExecutionLevel user
SetCompressor zlib
!include "x64.nsh"
!include "FileFunc.nsh"
!define SETTINGS "Software\VortexMedia\Player"
LoadLanguageFile "${NSISDIR}/Contrib/Language files/Russian.nlf"
LoadLanguageFile "${NSISDIR}/Contrib/Language files/English.nlf"
LoadLanguageFile "${NSISDIR}/Contrib/Language files/SimpChinese.nlf"

LangString Code ${LANG_RUSSIAN} "ru"
LangString Code ${LANG_ENGLISH} "en"
LangString Code ${LANG_SIMPCHINESE} "zh_CN"
LangString OpenVideo ${LANG_RUSSIAN} "Открыть в VortexMedia"
LangString OpenVideo ${LANG_ENGLISH} "Open with VortexMedia"
LangString OpenVideo ${LANG_SIMPCHINESE} "使用 VortexMedia 打开"
LangString VideoType ${LANG_RUSSIAN} "Видео VortexMedia"
LangString VideoType ${LANG_ENGLISH} "VortexMedia video"
LangString VideoType ${LANG_SIMPCHINESE} "VortexMedia 视频"
LangString Description ${LANG_RUSSIAN} "Проигрыватель локальных видеофайлов"
LangString Description ${LANG_ENGLISH} "Local video player"
LangString Description ${LANG_SIMPCHINESE} "本地视频播放器"

!macro SelectLanguage
  ${If} $0 == "zh_CN"
    StrCpy $LANGUAGE ${LANG_SIMPCHINESE}
  ${ElseIf} $0 == "en"
    StrCpy $LANGUAGE ${LANG_ENGLISH}
  ${ElseIf} $0 == "ru"
    StrCpy $LANGUAGE ${LANG_RUSSIAN}
  ${EndIf}
!macroend

!include /CHARSET=UTF8 "windows/associations.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\VortexMedia"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Function un.onInit
  ReadRegStr $0 HKCU "${SETTINGS}" "language"
  !insertmacro SelectLanguage
FunctionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "Windows x64 required." /SD IDOK
    Abort
  ${EndIf}
  ReadRegStr $0 HKCU "${SETTINGS}" "language"
  !insertmacro SelectLanguage
  ${If} ${Silent}
    ${GetParameters} $1
    ${GetOptions} $1 "/LANG=" $0
    !insertmacro SelectLanguage
  ${Else}
    LangDLL::LangDialog "VortexMedia" "Язык интерфейса / Interface language / 界面语言" A \
      "简体中文" "${LANG_SIMPCHINESE}" "English" "${LANG_ENGLISH}" "Русский" "${LANG_RUSSIAN}" ""
    Pop $LANGUAGE
    ${If} $LANGUAGE == "cancel"
      Abort
    ${EndIf}
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR"
  File /r "${STAGE}/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\VortexMedia.lnk" "$INSTDIR\VortexMedia.exe"
  CreateShortcut "$DESKTOP\VortexMedia.lnk" "$INSTDIR\VortexMedia.exe"
  WriteRegStr HKCU "${SETTINGS}" "language" "$(Code)"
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
