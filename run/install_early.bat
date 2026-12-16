@echo off
setlocal
copy /Y "D:\Mau\WorkSpace\azupro\raw\azupro\run\early_patch.dll" "C:\Windows\System32\early_patch.dll" >nul 2>&1
if errorlevel 1 (
  echo COPY_FAILED
) else (
  echo COPY_OK
)
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AzurPromiliaJP.exe" /v GlobalFlag /t REG_DWORD /d 256 /f >nul 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AzurPromiliaJP.exe" /v VerifierDlls /t REG_SZ /d "early_patch.dll" /f >nul 2>&1
if errorlevel 1 (
  echo REG_FAILED
) else (
  echo REG_OK
)
reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AzurPromiliaJP.exe" > "D:\Mau\WorkSpace\azupro\raw\azupro\run\ifeo_state.txt" 2>&1
echo INSTALL_DONE > "D:\Mau\WorkSpace\azupro\raw\azupro\run\install_early.log"
endlocal
