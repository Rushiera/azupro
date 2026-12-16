@echo off
setlocal
copy /Y "D:\Mau\WorkSpace\azupro\raw\azupro\run\early_patch_appinit.dll" "C:\Windows\System32\early_patch_appinit.dll" >nul 2>&1
if errorlevel 1 (echo COPY_FAILED) else (echo COPY_OK)
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v AppInit_DLLs /t REG_SZ /d "early_patch_appinit.dll" /f >nul 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v LoadAppInit_DLLs /t REG_DWORD /d 1 /f >nul 2>&1
if errorlevel 1 (echo REG_FAILED) else (echo REG_OK)
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v AppInit_DLLs > "D:\Mau\WorkSpace\azupro\raw\azupro\run\appinit_state.txt" 2>&1
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows" /v LoadAppInit_DLLs >> "D:\Mau\WorkSpace\azupro\raw\azupro\run\appinit_state.txt" 2>&1
echo INSTALL_DONE > "D:\Mau\WorkSpace\azupro\raw\azupro\run\install_appinit.log"
endlocal
