@echo off
REM BeatBot - one-click build + installer (Windows)
REM NOTE: the installer needs installer\payload staged first; CI does this (see .github\workflows\windows.yml).
REM Needs: CMake, a C++ compiler (Visual Studio Build Tools), Inno Setup (optional, for the installer)
setlocal
cd /d "%~dp0\..\juce-plugin"

if not exist build cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
if errorlevel 1 (echo BUILD FAILED & pause & exit /b 1)

where iscc >nul 2>nul
if errorlevel 1 (
  echo Inno Setup not found - the plugin DLLs are built in juce-plugin\build\MixElDabbah_artefacts\Release
  pause & exit /b 0
)
iscc "%~dp0mixeldabbah_installer.iss"
echo Done. Installer is in the installer\Output folder.
pause
