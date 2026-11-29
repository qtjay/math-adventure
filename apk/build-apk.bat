@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================
echo  算术大冒险 - Android APK 一键构建
echo ==========================================
node scripts\build-apk.js %*
echo.
pause
