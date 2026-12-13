# -*- coding: utf-8 -*-
"""k288_write_bat.py — 生成 azurpro 一键启动 bat（GBK + CRLF，cmd 才能正确解析）。

为什么单独一个脚本：`.bat` 必须是 GBK + CRLF，text-write 写 UTF-8/LF 会让 cmd 解析崩。
用法：py-run workspace:azupro/run/k288_write_bat.py
判据：stdout 打印 out / bytes / encoding + 七件路径存在性；双击后能起且进主界面。
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

OUT = r"D:\SteamLibrary\Game\YostarGames\azurpro-start.bat"
OUT_HOT = r"D:\SteamLibrary\Game\YostarGames\azurpro-hotlayer.bat"

HOT_BODY = r"""@echo off
setlocal EnableExtensions
title azupro 热层（水印隐藏 / 界面中文）
set "PY=D:\Mau\WorkSpace\tools\bench\python\python.exe"
set "RUNDIR=D:\Mau\WorkSpace\azupro\run"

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
set "LURU=D:\Mau\WorkSpace\azupro\raw\external\LurukaPS-src\LurukaPS-main"
set "RUNDIR=D:\Mau\WorkSpace\azupro\run"
set "GAMEDIR=D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
set "GEXE=D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP.exe"
set "VSTR=D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r"
set "ROCKETDIR=D:\SteamLibrary\Game\YostarGames\Rocket 管理器"
set "ROCKET=D:\SteamLibrary\Game\YostarGames\Rocket 管理器\Rocket.exe"

echo ==========================================
echo   azupro 启动链
echo   LurukaPS(TCP 32001) + UDP sink + 探针(8443)
echo   + 游戏 + 热层（水印隐藏 / 界面中文）
echo ==========================================
echo.

echo [1/8] 清理残留 python 轮询（i18n_hotkey / watch 等）...
taskkill /f /im python.exe >nul 2>&1
echo       完成（你自己其它的 python 程序也会被结束）
echo.

echo [2/8] 检查 32001/TCP 是否已被 LurukaPS 占用...
netstat -ano -p tcp | findstr ":32001" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo       已在监听，跳过启动
) else (
    echo       启动 LurukaPS...
    start "LurukaPS" /min /d "%LURU%" "%NODE%" "src\main.js"
)
echo.

echo [3/8] 启动 UDP 哑监听（32001/UDP，避免假的「网络异常」提示）...
start "udp_sink" /min "%PY%" "%RUNDIR%\udp_sink.py"
echo.

echo [4/8] 启动本地 HTTP 探针（8443：YSDK / patch / getcdn）...
start "probe_server" /min "%PY%" "%RUNDIR%\probe_server.py"
echo.

echo [5/8] 等待服务就绪（8 秒）...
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

echo [6/10] 独占打开探针（显示 BUSY 说明旧进程没退干净，起游戏会报 error code 32）...
"%PY%" "%RUNDIR%\vstr_lock_probe.py" "%VSTR%"
echo.

echo [7/10] 确保 3DMigoto 文件在位（缺失才补；d3dx.ini 已存在则不动，保护本地服改动）...
if not exist "%GAMEDIR%\d3d11.dll" copy /y "%ROCKETDIR%\backing\Config\AP\d3d11.dll" "%GAMEDIR%\d3d11.dll" >nul
if not exist "%GAMEDIR%\d3dx.ini" copy /y "%ROCKETDIR%\backing\Config\AP\d3dx.ini" "%GAMEDIR%\d3dx.ini" >nul
if not exist "%GAMEDIR%\APMI\main.ini" xcopy /y /i /e /q "%ROCKETDIR%\backing\Config\AP\APMI" "%GAMEDIR%\APMI\" >nul
if not exist "%GAMEDIR%\Rocket" copy /y "%ROCKETDIR%\backing\Config\AP\Rocket" "%GAMEDIR%\Rocket" >nul
if exist "%GAMEDIR%\d3d11.dll" (echo       d3d11.dll OK) else (echo       [警告] d3d11.dll 仍缺失)
echo.

echo [8/10] 启动游戏（工作目录必须是游戏根 + 带 launcher 启动参数，否则会提示「请使用启动器启动游戏」）...
start "" /d "%GAMEDIR%" "%GEXE%" -start=azurpromilia_launcher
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
    checks = [
        r"C:\Program Files\nodejs\node.exe",
        r"D:\Mau\WorkSpace\tools\bench\python\python.exe",
        r"D:\Mau\WorkSpace\azupro\raw\external\LurukaPS-src\LurukaPS-main\src\main.js",
        r"D:\Mau\WorkSpace\azupro\run\udp_sink.py",
        r"D:\Mau\WorkSpace\azupro\run\probe_server.py",
        r"D:\Mau\WorkSpace\azupro\run\live_up.py",
        r"D:\Mau\WorkSpace\azupro\run\k274_wm_guard.py",
        r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP.exe",
    ]
    for p in checks:
        print("  %s %s" % ("OK  " if os.path.exists(p) else "MISS", p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
