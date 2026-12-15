; Per-user Explorer integration. Windows owns UserChoice and default handlers.
!include "build/video_types.nsh"
!define CLASSES "Software\Classes"
!define PROGRAM "${CLASSES}\Applications\VortexMedia.exe"
!define PROGID "VortexMedia.Video"
!define TYPE "${CLASSES}\${PROGID}"
!define CAPABILITIES "Software\VortexMedia\Capabilities"
!define REGISTERED "Software\RegisteredApplications"
!define OPEN_CMD '"$INSTDIR\VortexMedia.exe" "%1"'

!macro RegisterVideo ext
  WriteRegStr HKCU "${PROGRAM}\SupportedTypes" "${ext}" ""
  WriteRegStr HKCU "${CAPABILITIES}\FileAssociations" "${ext}" "${PROGID}"
  WriteRegStr HKCU "${CLASSES}\${ext}\OpenWithProgids" "${PROGID}" ""
  !define VERB "${CLASSES}\SystemFileAssociations\${ext}\shell\VortexMedia"
  WriteRegStr HKCU "${VERB}" "MUIVerb" "Открыть в VortexMedia"
  WriteRegStr HKCU "${VERB}" "Icon" "$INSTDIR\VortexMedia.exe,0"
  WriteRegStr HKCU "${VERB}" "MultiSelectModel" "Single"
  WriteRegStr HKCU "${VERB}\command" "" '${OPEN_CMD}'
  !undef VERB
!macroend

!macro UnregisterVideo ext
  DeleteRegValue HKCU "${CLASSES}\${ext}\OpenWithProgids" "${PROGID}"
  DeleteRegKey /ifempty HKCU "${CLASSES}\${ext}\OpenWithProgids"
  DeleteRegKey /ifempty HKCU "${CLASSES}\${ext}"
  DeleteRegKey HKCU "${CLASSES}\SystemFileAssociations\${ext}\shell\VortexMedia"
  DeleteRegKey /ifempty HKCU "${CLASSES}\SystemFileAssociations\${ext}\shell"
  DeleteRegKey /ifempty HKCU "${CLASSES}\SystemFileAssociations\${ext}"
!macroend

!macro RegisterPlayer
  WriteRegStr HKCU "${PROGRAM}" "FriendlyAppName" "VortexMedia"
  WriteRegStr HKCU "${PROGRAM}\DefaultIcon" "" "$INSTDIR\VortexMedia.exe,0"
  WriteRegStr HKCU "${PROGRAM}\shell\open\command" "" '${OPEN_CMD}'

  WriteRegStr HKCU "${TYPE}" "" "Видео VortexMedia"
  WriteRegStr HKCU "${TYPE}\DefaultIcon" "" "$INSTDIR\VortexVideo.ico,0"
  WriteRegStr HKCU "${TYPE}\shell\open\command" "" '${OPEN_CMD}'
  WriteRegStr HKCU "${TYPE}\Application" "ApplicationName" "VortexMedia"
  WriteRegStr HKCU "${TYPE}\Application" "ApplicationIcon" "$INSTDIR\VortexMedia.exe,0"

  WriteRegStr HKCU "${CAPABILITIES}" "ApplicationName" "VortexMedia"
  WriteRegStr HKCU "${CAPABILITIES}" "ApplicationDescription" "Проигрыватель локальных видеофайлов"
  WriteRegStr HKCU "${CAPABILITIES}" "ApplicationIcon" "$INSTDIR\VortexMedia.exe,0"
  !insertmacro VideoTypes RegisterVideo
  WriteRegStr HKCU "${REGISTERED}" "VortexMedia" "${CAPABILITIES}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
!macroend

!macro UnregisterPlayer
  DeleteRegValue HKCU "${REGISTERED}" "VortexMedia"
  !insertmacro VideoTypes UnregisterVideo
  DeleteRegKey HKCU "${CAPABILITIES}"
  DeleteRegKey /ifempty HKCU "Software\VortexMedia"
  DeleteRegKey HKCU "${PROGRAM}"
  DeleteRegKey HKCU "${TYPE}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
!macroend
