@echo off
setlocal
reg delete "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AzurPromiliaJP.exe" /f >nul 2>&1
del /f "C:\Windows\System32\early_patch.dll" >nul 2>&1
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AzurPromiliaJP.exe" > "D:\Mau\WorkSpace\azupro\raw\azupro\run\ifeo_after_delete.txt" 2>&1
echo UNINSTALL_DONE > "D:\Mau\WorkSpace\azupro\raw\azupro\run\uninstall_early.log"
endlocal
