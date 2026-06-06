@echo off
:: ─────────────────────────────────────────────────────────────────────────────
:: build_windows.bat  —  Full Windows build: venv → PyInstaller → NSIS installer
:: Run from anywhere; the script cd's to iam_pro\ automatically.
::
::   packaging\build_windows.bat
::
:: Output: dist\IAMPro-1.0.0-Windows-Setup.exe
:: Requires: Python 3.11+, NSIS 3.x on PATH (or in C:\Program Files\NSIS\)
:: ─────────────────────────────────────────────────────────────────────────────
setlocal enabledelayedexpansion

:: Always run from iam_pro\
cd /d "%~dp0\.."

echo ══════════════════════════════════════════════
echo   IT Access Manager Pro  —  Windows Build
echo ══════════════════════════════════════════════

:: ── 1. Virtual environment ────────────────────────────────────────────────
if not exist ".venv_build" (
    echo ^>^>^> Creating build venv ...
    python -m venv .venv_build
)
call .venv_build\Scripts\activate.bat

:: ── 2. Dependencies ───────────────────────────────────────────────────────
echo ^>^>^> Installing app dependencies ...
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo ^>^>^> Installing PyInstaller ...
pip install --quiet "pyinstaller>=6.0" "pyinstaller-hooks-contrib>=2024.0"

:: ── 3. Clean previous build ───────────────────────────────────────────────
echo ^>^>^> Cleaning previous build artefacts ...
if exist build   rmdir /s /q build
if exist dist    rmdir /s /q dist

:: ── 4. PyInstaller ────────────────────────────────────────────────────────
echo ^>^>^> Generating user guide PDF ...
python packaging\generate_guide.py

echo ^>^>^> Running PyInstaller ...
pyinstaller packaging\IAMPro.spec --clean --noconfirm
if errorlevel 1 (
    echo ERROR: PyInstaller failed.
    goto :error
)
echo ^>^>^> dist\IAMPro\ created successfully.

:: ── 5. NSIS installer ─────────────────────────────────────────────────────
echo ^>^>^> Running NSIS ...

:: Try common NSIS locations
set MAKENSIS=makensis
where makensis >nul 2>&1
if errorlevel 1 (
    if exist "C:\Program Files\NSIS\makensis.exe" (
        set MAKENSIS="C:\Program Files\NSIS\makensis.exe"
    ) else if exist "C:\Program Files (x86)\NSIS\makensis.exe" (
        set MAKENSIS="C:\Program Files (x86)\NSIS\makensis.exe"
    ) else (
        echo WARNING: makensis not found. Skipping installer step.
        echo          Install NSIS from https://nsis.sourceforge.io and re-run,
        echo          or run manually: makensis packaging\windows\installer.nsi
        goto :done
    )
)

%MAKENSIS% packaging\windows\installer.nsi
if errorlevel 1 (
    echo ERROR: NSIS failed.
    goto :error
)

:done
call .venv_build\Scripts\deactivate.bat
echo.
echo Done.
echo   Installer: dist\IAMPro-1.0.0-Windows-Setup.exe
exit /b 0

:error
call .venv_build\Scripts\deactivate.bat
exit /b 1
