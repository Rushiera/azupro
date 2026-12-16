@echo off
setlocal
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options" /v DevOverrideEnable /t REG_DWORD /d 1 /f >nul 2>&1
if errorlevel 1 (echo REG_FAILED) else (echo REG_OK)
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options" /v DevOverrideEnable > "D:\Mau\WorkSpace\azupro\raw\azupro\run\devoverride_state.txt" 2>&1
echo INSTALL_DEVOVERRIDE_DONE > "D:\Mau\WorkSpace\azupro\raw\azupro\run\install_devoverride.log"
endlocal
