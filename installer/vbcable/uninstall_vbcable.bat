@echo off
REM Usuwanie sterownika VB-Audio Virtual Cable przez pnputil
setlocal enabledelayedexpansion
for /f "tokens=2 delims=:" %%i in ('pnputil /enum-drivers ^| findstr /i "vbaudio_cable"') do (
    set "drv=%%i"
    set "drv=!drv: =!"
    pnputil /delete-driver !drv! /uninstall /force >nul 2>&1
)
net stop audiosrv >nul 2>&1
net start audiosrv >nul 2>&1
exit /b 0
