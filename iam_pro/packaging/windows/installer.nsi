; ─────────────────────────────────────────────────────────────────────────────
; IT Access Manager Pro  —  NSIS Installer Script
; Requires: NSIS 3.x  (https://nsis.sourceforge.io)
; Run AFTER PyInstaller has produced dist\IAMPro\
;     makensis packaging\windows\installer.nsi
; ─────────────────────────────────────────────────────────────────────────────

!define APP_NAME      "IT Access Manager Pro"
!define APP_EXE       "IAMPro.exe"
!define APP_VERSION   "1.0.0"
!define PUBLISHER     "IAM Pro"
!define INSTALL_KEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\IAMPro"
!define DIST_DIR      "..\..\dist\IAMPro"   ; relative to this .nsi file

; ── Installer metadata ────────────────────────────────────────────────────
Name            "${APP_NAME}"
OutFile         "..\..\dist\IAMPro-${APP_VERSION}-Windows-Setup.exe"
InstallDir      "$PROGRAMFILES64\${APP_NAME}"
InstallDirRegKey HKLM "${INSTALL_KEY}" "InstallLocation"
RequestExecutionLevel admin
SetCompressor   /SOLID lzma
Unicode         True

; ── Modern UI ─────────────────────────────────────────────────────────────
!include "MUI2.nsh"

!define MUI_ABORTWARNING
!define MUI_ICON       "..\icon.ico"          ; optional — remove line if no icon
!define MUI_UNICON     "..\icon.ico"          ; optional

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

; ── Install section ────────────────────────────────────────────────────────
Section "Install" SecMain

    SetOutPath "$INSTDIR"

    ; Copy all files from PyInstaller dist output
    File /r "${DIST_DIR}\*.*"

    ; User guide (already included in dist via PyInstaller datas,
    ; but also install a copy at the top level for easy access)
    File /oname=IAMPro_User_Guide.pdf "..\IAMPro_User_Guide.pdf"

    ; Start Menu shortcut
    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortcut  "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" \
                    "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}"
    CreateShortcut  "$SMPROGRAMS\${APP_NAME}\Uninstall.lnk" \
                    "$INSTDIR\Uninstall.exe"

    ; Desktop shortcut (optional — comment out to remove)
    CreateShortcut  "$DESKTOP\${APP_NAME}.lnk" \
                    "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}"

    ; Write uninstall registry entry
    WriteRegStr   HKLM "${INSTALL_KEY}" "DisplayName"      "${APP_NAME}"
    WriteRegStr   HKLM "${INSTALL_KEY}" "DisplayVersion"   "${APP_VERSION}"
    WriteRegStr   HKLM "${INSTALL_KEY}" "Publisher"        "${PUBLISHER}"
    WriteRegStr   HKLM "${INSTALL_KEY}" "InstallLocation"  "$INSTDIR"
    WriteRegStr   HKLM "${INSTALL_KEY}" "UninstallString"  "$INSTDIR\Uninstall.exe"
    WriteRegDWORD HKLM "${INSTALL_KEY}" "NoModify"         1
    WriteRegDWORD HKLM "${INSTALL_KEY}" "NoRepair"         1

    ; Estimate size for Add/Remove Programs
    ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
    IntFmt $0 "0x%08X" $0
    WriteRegDWORD HKLM "${INSTALL_KEY}" "EstimatedSize" "$0"

    WriteUninstaller "$INSTDIR\Uninstall.exe"

SectionEnd

; ── Uninstall section ──────────────────────────────────────────────────────
Section "Uninstall"

    ; Remove all installed files
    RMDir /r "$INSTDIR"

    ; Remove shortcuts
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\Uninstall.lnk"
    RMDir  "$SMPROGRAMS\${APP_NAME}"
    Delete "$DESKTOP\${APP_NAME}.lnk"

    ; Remove registry key
    DeleteRegKey HKLM "${INSTALL_KEY}"

SectionEnd
