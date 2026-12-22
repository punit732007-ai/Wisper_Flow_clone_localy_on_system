; LocalWhisper's NSIS installer hooks (bundle.windows.nsis.installerHooks in tauri.conf.json).

; Uninstalling removes the Start with Windows entry, so Windows isn't left trying to start a missing
; exe. The user's choice (HKCU\Software\LocalWhisper, StartWithWindows) stays: the installer's "uninstall
; before installing" upgrade runs this too, and the new version restores the entry at its first
; start only if the user had it on. An update ($UpdateMode 1) keeps the entry as it is.
!macro NSIS_HOOK_POSTUNINSTALL
  ${If} $UpdateMode <> 1
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "LocalWhisper"
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run" "LocalWhisper"
  ${EndIf}
  ; "Delete app data" (never during an update): LocalWhisper's own files in %LOCALAPPDATA%\LocalWhisper, named
  ; one by one because that folder may also be the install folder: the history database, saved
  ; audio, the downloaded models and installers. Then the folder itself, only if nothing is left.
  ${If} $DeleteAppDataCheckboxState = 1
  ${AndIf} $UpdateMode <> 1
    Delete "$LOCALAPPDATA\LocalWhisper\localwhisper.db"
    Delete "$LOCALAPPDATA\LocalWhisper\localwhisper.db-wal"
    Delete "$LOCALAPPDATA\LocalWhisper\localwhisper.db-shm"
    RMDir /r "$LOCALAPPDATA\LocalWhisper\audio"
    RMDir /r "$LOCALAPPDATA\LocalWhisper\models"
    RMDir /r "$LOCALAPPDATA\LocalWhisper\updates"
    RMDir "$LOCALAPPDATA\LocalWhisper"
  ${EndIf}
!macroend

; An in-app update starts this installer and then LocalWhisper quits, after stopping the cleanup model's
; server (up to 30 s). An update runs passive, with no page to wait on, so wait here (up to 40 s)
; until LocalWhisper and the server have let go of their files. Otherwise the installer would kill LocalWhisper
; mid-shutdown and could find llama-server.exe still locked. An exe that is running can't be opened
; for writing; FileOpen "a" leaves the file as it is.
!macro LOCALWHISPER_WAIT_FOR_FILE path
  ${If} ${FileExists} "${path}"
    StrCpy $R1 0
    ${Do}
      ClearErrors
      FileOpen $R0 "${path}" a
      ${IfNot} ${Errors}
        FileClose $R0
        ${Break}
      ${EndIf}
      ${If} $R1 >= 160
        ${Break}
      ${EndIf}
      Sleep 250
      IntOp $R1 $R1 + 1
    ${Loop}
  ${EndIf}
!macroend

!macro NSIS_HOOK_PREINSTALL
  ${If} $UpdateMode = 1
    !insertmacro LOCALWHISPER_WAIT_FOR_FILE "$INSTDIR\${MAINBINARYNAME}.exe"
    !insertmacro LOCALWHISPER_WAIT_FOR_FILE "$INSTDIR\llama\llama-server.exe"
  ${EndIf}
!macroend
