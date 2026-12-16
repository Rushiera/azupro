@echo off
setlocal
reg delete "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options" /v DevOverrideEnable /f >nul 2>&1
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options" /v DevOverrideEnable > "D:\Mau\WorkSpace\azupro\raw\azupro\run\devoverride_after.txt" 2>&1
echo DEVOVERRIDE_CLEANED > "D:\Mau\WorkSpace\azupro\raw\azupro\run\cleanup_devoverride.log"
endlocal
