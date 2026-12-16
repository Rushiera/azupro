# -*- coding: utf-8 -*-
"""k288_write_bat.py — 生成 azurpro 一键启动 bat（GBK + CRLF，cmd 才能正确解析）+ inject_game.ps1。

为什么单独一个脚本：`.bat` 必须是 GBK + CRLF，text-write 写 UTF-8/LF 会让 cmd 解析崩。
为什么另有 ps1：bat [8/10] 的 Start-Process -ArgumentList 会把含空格路径按空格拆参数
（2026-12-15 实证：%DLLSRC% 的 "Rocket 管理器" 被拆成 "…\\Rocket" + "管理器\\…" ⇒ azur-inject 收到目录当 dll、静默失败）。
ps1 里自己给每个参数加引号。
用法：py-run workspace:azupro/raw/azupro/run/k288_write_bat.py
判据：stdout 打印 out / bytes / encoding + 七件路径存在性；双击后能起且进主界面。
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

OUT = r"D:\SteamLibrary\Game\YostarGames\azurpro-start.bat"
OUT_HOT = r"D:\SteamLibrary\Game\YostarGames\azurpro-hotlayer.bat"
OUT_PS1 = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\inject_game.ps1"

INJECT_PS1 = r"""# inject_game.ps1 — 由 k288_write_bat.py 生成（勿手改）。
# 为什么用它：Start-Process -ArgumentList 是空格拼接，含空格路径必须自己加双引号。
# 为什么不用 -Wait：Windows PowerShell 5.1 的 -Wait 等的是「进程树」，会把游戏一起等住。
# 判据：读 azur-inject 自己写的回执 last_inject.txt（OK| 即注入成功）。
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File inject_game.ps1 -Inj .. -Exe .. -Dll ..
param(
    [Parameter(Mandatory=$true)][string]$Inj,
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$Dll,
    [string]$GameArg = '-start=azurpromilia_launcher'
)
$q = [char]34
$argLine = $q + $Exe + $q + ' ' + $q + $Dll + $q + ' ' + $GameArg
$receipt = Join-Path (Split-Path -Parent $Inj) 'last_inject.txt'
if (Test-Path $receipt) { Remove-Item $receipt -Force }
try {
    Start-Process -FilePath $Inj -ArgumentList $argLine -Verb RunAs -ErrorAction Stop
} catch {
    Write-Output ("INJECT_START_FAILED|" + $_.Exception.Message)
    exit 1
}
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 500
    if (Test-Path $receipt) {
        $txt = Get-Content -Path $receipt -Raw
        if ($txt) {
            Write-Output ($txt.Trim())
            if ($txt -match 'OK\|') { exit 0 } else { exit 1 }
        }
    }
}
Write-Output "INJECT_NO_RECEIPT（UAC 被拒，或 azur-inject 没跑）"
exit 1
"""

HOT_BODY = r"""@echo off
setlocal EnableExtensions
title azupro 热层（水印隐藏 / 界面中文）
set "PY=D:\Mau\WorkSpace\tools\bench\python\python.exe"
set "RUNDIR=D:\Mau\WorkSpace\azupro\raw\azupro\run"

echo 应用热层：装主线程 tick -> 隐藏水印（全量）-> 热表翻译 -> 水印刷新守护
echo.
"%PY%" "%RUNDIR%\live_up.py"
"%PY%" "%RUNDIR%\k274_wm_guard.py"
echo.
echo 若上面出现 tick 未就位 / ready=0：说明游戏还没进主界面，进游戏后再双击一次。
echo.
pause
"""

BODY = r"""@echo off
setlocal EnableExtensions
title azupro 一键启动链
set "NODE=C:\Program Files\nodejs\node.exe"
set "PY=D:\Mau\WorkSpace\tools\bench\python\python.exe"
set "LURU=D:\Mau\WorkSpace\azupro"
set "LURUKAPS_GAME_PORT=32001"
set "LURUKAPS_TABLES=D:\Mau\WorkSpace\azupro\Tables\Tables"
rem K/R4-30（2026-12-17）三方对齐：/patch 回客户端当前值（app 1.0.0.16 + asset 3075915×5）。
rem 口径 = 认大更新（tables 变化）——tables 换大版本时人工改这两行；不自动读 tables 来回答。
set "LURUKAPS_VERSION=1.0.0.16"
set "LURUKAPS_CLIENT_HOT_REVISION=3075915.3075915.3075915.3075915.3075915"
set "RUNDIR=D:\Mau\WorkSpace\azupro\raw\azupro\run"
set "GAMEDIR=D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
set "GEXE=D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP.exe"
set "VSTR=D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r"
set "ROCKETDIR=D:\SteamLibrary\Game\YostarGames\Rocket 管理器"
set "ROCKET=D:\SteamLibrary\Game\YostarGames\Rocket 管理器\Rocket.exe"
set "INJ=D:\Mau\WorkSpace\azupro\raw\azupro\run\injector\azur-inject.exe"
set "DLLSRC=D:\SteamLibrary\Game\YostarGames\Rocket 管理器\backing\Config\AP\d3d11.dll"

echo ==========================================
echo   azupro 启动链
echo   LurukaPS(TCP 32001) + UDP sink + 探针(8443)
echo   + 游戏 + 热层（水印隐藏 / 界面中文）
echo ==========================================
echo.

echo [1/10] 清理残留 python 轮询（i18n_hotkey / watch 等）...
taskkill /f /im python.exe >nul 2>&1
echo       完成（你自己其它的 python 程序也会被结束）
echo.

echo [2/10] 检查 32001/TCP 是否已被 LurukaPS 占用...
netstat -ano -p tcp | findstr ":32001" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo       已在监听，跳过启动
) else (
    echo       启动 LurukaPS...
    start "LurukaPS" /min /d "%LURU%" "%NODE%" "src\main.js"
)
echo.

echo [3/10] 启动 UDP 哑监听（32001/UDP，避免假的「网络异常」提示）...
start "udp_sink" /min "%PY%" "%RUNDIR%\udp_sink.py"
echo.

echo [4/10] 启动本地 HTTP 探针（8443：YSDK / patch / getcdn）...
start "probe_server" /min "%PY%" "%RUNDIR%\probe_server.py"
echo.

echo [5/10] 等待服务就绪（8 秒）...
timeout /t 8 /nobreak >nul
netstat -ano -p tcp | findstr ":32001" | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    echo       [警告] 32001 仍未监听，看日志：%LURU%\data\luru-start.log
) else (
    echo       32001 OK
)
netstat -ano -p tcp | findstr ":8443" | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    echo       [警告] 8443 未监听，看窗口 probe_server 或 run\probe_requests.jsonl
) else (
    echo       8443 OK
)
echo.

echo [5b/10] 检查两个常驻件（存档守护 azur_backup / 日志采集器 watch_mjlog）...
rem 2026-12-15 修：判「在不在」看进程，不看心跳/mtime——第 1 步刚把 python 全杀，心跳还新鲜会被误判活着
wmic process where "name='python.exe' and CommandLine like '%%azur_backup%%'" get ProcessId /value | findstr "ProcessId=" >nul
if errorlevel 1 (
    echo       存档守护不在：拉起看门狗（--supervise，子进程崩了会自动重拉）
    start "azur_backup" /min "%PY%" "%RUNDIR%\azur_backup.py" --supervise --period 180
) else (
    echo       存档守护 OK
)
wmic process where "name='python.exe' and CommandLine like '%%watch_mjlog%%'" get ProcessId /value | findstr "ProcessId=" >nul
if errorlevel 1 (
    echo       采集器不在：拉起 watch_mjlog
    start "watch_mjlog" /min "%PY%" "%RUNDIR%\watch_mjlog.py"
) else (
    echo       采集器 OK
)
echo.

echo [6/10] 独占打开探针（显示 BUSY 说明旧进程没退干净，起游戏会报 error code 32）...
"%PY%" "%RUNDIR%\vstr_lock_probe.py" "%VSTR%"
echo.

echo [7/10] 确保 3DMigoto 文件在位（缺失才补；d3dx.ini 已存在则不动，保护本地服改动）...
rem 游戏目录不放 d3d11.dll：改走第 8 步的内存注入（2026-12-14 主理人定：不落文件）
if not exist "%GAMEDIR%\d3dx.ini" copy /y "%ROCKETDIR%\backing\Config\AP\d3dx.ini" "%GAMEDIR%\d3dx.ini" >nul
if not exist "%GAMEDIR%\APMI\main.ini" xcopy /y /i /e /q "%ROCKETDIR%\backing\Config\AP\APMI" "%GAMEDIR%\APMI\" >nul
if not exist "%GAMEDIR%\Rocket" copy /y "%ROCKETDIR%\backing\Config\AP\Rocket" "%GAMEDIR%\Rocket" >nul
if exist "%DLLSRC%" (echo       注入源 OK: %DLLSRC%) else (echo       [警告] 注入源缺失: %DLLSRC%)
echo.

tasklist /fi "imagename eq AzurPromiliaJP.exe" | findstr /i "AzurPromiliaJP.exe" >nul
if not errorlevel 1 (
    echo       [提示] 游戏已在运行：内存注入只能在启动瞬间做，请先退出游戏再运行本 bat
    echo       按任意键继续（会跳过注入，只补热层）...
    pause >nul
) else (
echo [8/10] 启动游戏并内存注入 3DMigoto（不往游戏目录落 DLL；会弹一次 UAC，请点是）...
rem 2026-12-15 修：改用 inject_game.ps1——Start-Process -ArgumentList 是空格拼接，含空格路径
rem （%DLLSRC% 的 "Rocket 管理器"）会被拆成两个参数，azur-inject 收到目录当 dll、静默失败
powershell -NoProfile -ExecutionPolicy Bypass -File "%RUNDIR%\inject_game.ps1" -Inj "%INJ%" -Exe "%GEXE%" -Dll "%DLLSRC%"
if errorlevel 1 (
    echo       [警告] 注入器启动失败（UAC 被拒 / azur-inject 报错）—— 看 %RUNDIR%\injector\last_inject.txt
)
timeout /t 15 /nobreak >nul
tasklist /fi "imagename eq AzurPromiliaJP.exe" | findstr /i "AzurPromiliaJP.exe" >nul
if errorlevel 1 (
    echo       [警告] 游戏没起来：UAC 被拒、或注入失败 —— 可改用 Rocket 里点 START
) else (
    echo       游戏已在运行（内存注入完成）
    if exist "%RUNDIR%\injector\last_inject.txt" type "%RUNDIR%\injector\last_inject.txt"
)
)
echo.

echo [9/10] 等 6 秒后拉起 Rocket 管理器（先有游戏进程它才能「链接」上；已在跑则跳过）...
timeout /t 6 /nobreak >nul
tasklist /fi "imagename eq Rocket.exe" | findstr /i "Rocket.exe" >nul
if not errorlevel 1 (
    echo       已在运行，跳过
) else (
    echo       启动 Rocket...
    start "Rocket" /d "%ROCKETDIR%" "%ROCKET%"
)
echo.

echo [10/10] 等 35 秒后应用热层：隐藏水印 + 界面中文...
timeout /t 35 /nobreak >nul
"%PY%" "%RUNDIR%\live_up.py"
"%PY%" "%RUNDIR%\k274_wm_guard.py"
echo.
echo 完成。
echo   - 若第 10 步报 tick 未就位：等游戏进主界面后，再双击本 bat 同目录的 azurpro-hotlayer.bat
echo   - 若弹「网络异常」：等 5 秒，KCP 超时后自动走 TCP
echo   - 服务端存档：%LURU%\data\azur.sqlite
echo.
pause
"""


def main():
    data = BODY.replace("\n", "\r\n").encode("gbk")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(data)
    print("out=%s bytes=%d encoding=gbk crlf=1" % (OUT, len(data)))
    hot = HOT_BODY.replace("\n", "\r\n").encode("gbk")
    hot_path = OUT_HOT
    with open(hot_path, "wb") as f:
        f.write(hot)
    print("out=%s bytes=%d encoding=gbk crlf=1" % (hot_path, len(hot)))
    ps1 = INJECT_PS1.replace("\n", "\r\n").encode("utf-8-sig")
    with open(OUT_PS1, "wb") as f:
        f.write(ps1)
    print("out=%s bytes=%d encoding=utf-8-sig crlf=1" % (OUT_PS1, len(ps1)))
    checks = [
        r"C:\Program Files\nodejs\node.exe",
        r"D:\Mau\WorkSpace\tools\bench\python\python.exe",
        r"D:\Mau\WorkSpace\azupro\src\main.js",
        r"D:\Mau\WorkSpace\azupro\raw\azupro\run\udp_sink.py",
        r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_server.py",
        r"D:\Mau\WorkSpace\azupro\raw\azupro\run\live_up.py",
        r"D:\Mau\WorkSpace\azupro\raw\azupro\run\injector\azur-inject.exe",
        r"D:\Mau\WorkSpace\azupro\raw\azupro\run\k274_wm_guard.py",
        r"D:\Mau\WorkSpace\azupro\raw\azupro\run\inject_game.ps1",
        r"D:\SteamLibrary\Game\YostarGames\Rocket 管理器\backing\Config\AP\d3d11.dll",
        r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP.exe",
    ]
    for p in checks:
        print("  %s %s" % ("OK  " if os.path.exists(p) else "MISS", p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
