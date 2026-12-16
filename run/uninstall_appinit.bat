@echo off
setlocal
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v AppInit_DLLs /t REG_SZ /d "" /f >nul 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v LoadAppInit_DLLs /t REG_DWORD /d 0 /f >nul 2>&1
del /f "C:\Windows\System32\early_patch_appinit.dll" >nul 2>&1
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v AppInit_DLLs > "D:\Mau\WorkSpace\azupro\raw\azupro\run\appinit_after.txt" 2>&1
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v LoadAppInit_DLLs >> "D:\Mau\WorkSpace\azupro\raw\azupro\run\appinit_after.txt" 2>&1
echo UNINSTALL_APPINIT_DONE > "D:\Mau\WorkSpace\azupro\raw\azupro\run\uninstall_appinit.log"
endlocal
