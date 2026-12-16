# -*- coding: utf-8 -*-
"""k343_azupro_setup.py — azupro-setup.bat 的执行体：三问校验 → 部署 → 生成启动 bat。

为什么单独一个：setup 的三问留在 bat（cmd 的 set /p，天然交互），而「路径校验 + 部署 agent +
生成两份 GBK/CRLF 的 bat」放这里——bat 里 echo 拼 140 行模板会被 `| > & ( )` 与编码拖垮。

用法：
  py-run workspace:azupro/raw/azupro/run/k343_azupro_setup.py --emit-setup-bat
      写 <主仓根>\\azupro-setup.bat（GBK + CRLF）
  py-run workspace:azupro/raw/azupro/run/k343_azupro_setup.py --tables <路径> --game <目录> --rocket 0|1 [--no-deploy]
      校验 → 部署 known_good agent → 写 <主仓根>\\azupro-start.bat + azurpro-hotlayer.bat

判据（全满足才 SETUP_OK，退出码 0）：
  ① Tables 解析出内层 Tables（有 *.json；上级有 tables_index.json）
  ② 游戏目录有 AzurPromiliaJP.exe
  ③ game\\dwmapi.dll 的 SHA256 == known_good.json 的 sha256（不同则调 deploy_agent.py --game 部署）
  ④ rocket=1：Rocket 目录有 Rocket.exe + backing\\Config\\AP\\d3d11.dll；3DMigoto 文件补进游戏目录
  ⑤ 两份 bat 落盘（GBK + CRLF）
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time

if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
    try:
        # 被 py-run 捕时走 utf-8；被 cmd 控制台直接继承时保持控制台写（PEP 528，不乱码）
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.dirname(HERE)                        # raw/azupro（Rushiera/azupro）
MAIN = os.path.dirname(os.path.dirname(RAW))       # 主仓根（workspace:azupro）

NODE_CANDIDATES = [r"C:\Program Files\nodejs\node.exe"]
PY_DEFAULT = r"D:\Mau\WorkSpace\tools\bench\python\python.exe"

KNOWN_GOOD = os.path.join(HERE, "known_good.json")
DEPLOY = os.path.join(HERE, "deploy_agent.py")

VSTR_REL = os.path.join("AzurPromiliaJP_Data", "StreamingAssets", ".res",
                        "raw_base_package", "sgxxa7se87k97fk2wumbma.r")
ROCKET_DIR_NAME = "Rocket 管理器"
ROCKET_AP_REL = os.path.join("backing", "Config", "AP")

SETUP_BAT_NAME = "azupro-setup.bat"
START_BAT_NAME = "azupro-start.bat"
HOT_BAT_NAME = "azurpro-hotlayer.bat"
STATE_NAME = "azupro-setup.json"

# ---------------------------------------------------------------- 模板（GBK + CRLF）

SETUP_BAT = r'''@echo off
chcp 936 >nul
setlocal EnableExtensions
title azupro setup

rem azupro-setup.bat — 由 k343_azupro_setup.py --emit-setup-bat 生成（勿手改）。
rem 三问（Tables / 游戏安装目录 / Rocket 支持）→ 校验 + 部署 → 生成 azupro-start.bat + azurpro-hotlayer.bat → 启动。

set "HERE=%~dp0"
set "PY=@PY@"
if not exist "%PY%" set "PY=python"
set "SETUP=%HERE%raw\azupro\run\k343_azupro_setup.py"
if not exist "%SETUP%" (
    echo [错误] 找不到 %SETUP%
    echo        请把 azupro-setup.bat 放在 azupro 仓库根目录后重试。
    pause
    exit /b 1
)

echo ==========================================
echo   azupro setup
echo ==========================================
echo.

:ask_tables
set "TABLES="
set /p "TABLES=[1/3] Tables 位置（例 D:\...\Tables，也接受 ...\Tables\Tables）: "
if not defined TABLES (
    echo        不能为空 —— 请重新输入 Tables 位置。
    goto ask_tables
)
set "TABLES=%TABLES:"=%"
if not defined TABLES goto ask_tables
if not exist "%TABLES%" (
    echo        路径不存在：%TABLES%
    goto ask_tables
)
echo.

:ask_game
set "GAME="
set /p "GAME=[2/3] 游戏安装目录（含 AzurPromiliaJP.exe，例 D:\...\AZUPRO_JP）: "
if not defined GAME (
    echo        不能为空 —— 请重新输入游戏安装目录。
    goto ask_game
)
set "GAME=%GAME:"=%"
if not defined GAME goto ask_game
if not exist "%GAME%\AzurPromiliaJP.exe" (
    echo        该目录下没有 AzurPromiliaJP.exe：%GAME%
    goto ask_game
)
echo.

set "ROCKET="
set /p "ROCKET=[3/3] 默认接入 Rocket 支持？输入 y 同意，其它键或直接回车 = 不同意: "
set "ROCKET_FLAG=0"
if /i "%ROCKET%"=="y" set "ROCKET_FLAG=1"
echo.

"%PY%" "%SETUP%" --tables "%TABLES%" --game "%GAME%" --rocket %ROCKET_FLAG%
if errorlevel 1 (
    echo.
    echo [错误] setup 失败 —— 看上面的输出。修正后重跑本 bat。
    pause
    exit /b 1
)

echo.
if /i "%~1"=="--no-start" (
    echo 部署完成（--no-start：不启动）。
    pause
    exit /b 0
)
echo 部署完成，启动 azupro-start.bat ...
echo.
start "" "%HERE%azupro-start.bat"
echo 启动窗口已打开。本窗口可关闭。
pause
exit /b 0
'''

START_HEAD = r'''@echo off
setlocal EnableExtensions
title azupro 一键启动链
set "NODE=@NODE@"
set "PY=@PY@"
set "LURU=@LURU@"
set "LURUKAPS_GAME_PORT=32001"
set "LURUKAPS_TABLES=@TABLES@"
rem K/R4-30（2026-12-17）三方对齐：/patch 回客户端当前值（app 1.0.0.16 + asset 3075915×5）。
rem 口径 = 认大更新（tables 变化）——tables 换大版本时人工改这两行；不自动读 tables 来回答。
set "LURUKAPS_VERSION=1.0.0.16"
set "LURUKAPS_CLIENT_HOT_REVISION=3075915.3075915.3075915.3075915.3075915"
set "RUNDIR=@RUNDIR@"
set "GAMEDIR=@GAMEDIR@"
set "GEXE=@GEXE@"
set "VSTR=@VSTR@"
'''

ROCKET_EXTRA = r'''set "ROCKETDIR=@ROCKETDIR@"
set "ROCKET=@ROCKET@"
set "INJ=@INJ@"
set "DLLSRC=@DLLSRC@"
'''

START_COMMON_A = r'''
echo ==========================================
echo   azupro 启动链
echo   LurukaPS(TCP 32001) + UDP sink + 探针(8443)
echo   + 游戏 + 热层（水印隐藏 / 界面中文）
echo ==========================================
echo.

echo [1/@N@] 清理残留 python 轮询（i18n_hotkey / watch 等）...
taskkill /f /im python.exe >nul 2>&1
echo       完成（你自己其它的 python 程序也会被结束）
echo.

echo [2/@N@] 检查 32001/TCP 是否已被 LurukaPS 占用...
netstat -ano -p tcp | findstr ":32001" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo       已在监听，跳过启动
) else (
    echo       启动 LurukaPS...
    start "LurukaPS" /min /d "%LURU%" "%NODE%" "src\main.js"
)
echo.

echo [3/@N@] 启动 UDP 哑监听（32001/UDP，避免假的「网络异常」提示）...
start "udp_sink" /min "%PY%" "%RUNDIR%\udp_sink.py"
echo.

echo [4/@N@] 启动本地 HTTP 探针（8443：YSDK / patch / getcdn）...
start "probe_server" /min "%PY%" "%RUNDIR%\probe_server.py"
echo.

echo [5/@N@] 等待服务就绪（8 秒）...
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

echo [5b/@N@] 检查两个常驻件（存档守护 azur_backup / 日志采集器 watch_mjlog）...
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
    start "watch_mjlog" /min "%PY%" "%RUNDIR%\watch_mjlog.py" --dir "%GAMEDIR%\PersistentDataPath\Log"
) else (
    echo       采集器 OK
)
echo.

echo [6/@N@] 独占打开探针（显示 BUSY 说明旧进程没退干净，起游戏会报 error code 32）...
"%PY%" "%RUNDIR%\..\tools\vstr_lock_probe.py" "%VSTR%"
echo.
'''

START_ROCKET_TAIL = r'''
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
'''

START_PLAIN_TAIL = r'''
echo [7/8] 启动游戏（未接 Rocket：不注入 3DMigoto，直接起 exe）...
tasklist /fi "imagename eq AzurPromiliaJP.exe" | findstr /i "AzurPromiliaJP.exe" >nul
if not errorlevel 1 (
    echo       [提示] 游戏已在运行：请先退出游戏再运行本 bat
    echo       按任意键继续（会跳过启动，只补热层）...
    pause >nul
) else (
    echo       启动游戏...
    start "" /d "%GAMEDIR%" "%GEXE%" -start=azurpromilia_launcher
    timeout /t 15 /nobreak >nul
    tasklist /fi "imagename eq AzurPromiliaJP.exe" | findstr /i "AzurPromiliaJP.exe" >nul
    if errorlevel 1 (
        echo       [警告] 游戏没起来：看游戏目录 MJLog
    ) else (
        echo       游戏已在运行
    )
)
echo.

echo [8/8] 等 35 秒后应用热层：隐藏水印 + 界面中文...
timeout /t 35 /nobreak >nul
"%PY%" "%RUNDIR%\live_up.py"
"%PY%" "%RUNDIR%\k274_wm_guard.py"
echo.
echo 完成。
echo   - 若最后一步报 tick 未就位：等游戏进主界面后，再双击本 bat 同目录的 azurpro-hotlayer.bat
echo   - 若弹「网络异常」：等 5 秒，KCP 超时后自动走 TCP
echo   - 服务端存档：%LURU%\data\azur.sqlite
echo.
pause
'''

HOT_BODY = r'''@echo off
setlocal EnableExtensions
title azupro 热层（水印隐藏 / 界面中文）
set "PY=@PY@"
set "RUNDIR=@RUNDIR@"

echo 应用热层：装主线程 tick -> 隐藏水印（全量）-> 热表翻译 -> 水印刷新守护
echo.
"%PY%" "%RUNDIR%\live_up.py"
"%PY%" "%RUNDIR%\k274_wm_guard.py"
echo.
echo 若上面出现 tick 未就位 / ready=0：说明游戏还没进主界面，进游戏后再双击一次。
echo.
pause
'''


# ---------------------------------------------------------------- 工具函数

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def find_node():
    for c in NODE_CANDIDATES + [shutil.which("node") or ""]:
        if c and os.path.exists(c):
            return c
    return None


def find_python():
    if os.path.exists(PY_DEFAULT):
        return PY_DEFAULT
    return sys.executable


def norm(p):
    p = (p or "").strip().strip('"').strip("'")
    return os.path.abspath(p) if p else ""


def resolve_tables(p):
    """接受 export 根（含 tables_index.json + Tables/）或内层 Tables/。返回 (export, inner) 或 (None, err)。"""
    p = norm(p)
    if not p or not os.path.isdir(p):
        return None, "NOT_FOUND|%s" % p
    if os.path.isdir(os.path.join(p, "Tables")) and os.path.exists(os.path.join(p, "tables_index.json")):
        return (p, os.path.join(p, "Tables")), None
    parent = os.path.dirname(p)
    if os.path.basename(p) == "Tables" and os.path.exists(os.path.join(parent, "tables_index.json")):
        return (parent, p), None
    if os.path.isdir(os.path.join(p, "Tables")):
        # 有 Tables 子目录但没 tables_index.json —— 指向了内层？看内层有没有 json
        inner = os.path.join(p, "Tables")
        try:
            if any(n.endswith(".json") for n in os.listdir(inner)[:50]):
                return (p, inner), None
        except OSError:
            pass
    return None, "NOT_TABLES|%s" % p


def resolve_game(p):
    p = norm(p)
    if not p or not os.path.isdir(p):
        return None, "NOT_FOUND|%s" % p
    exe = os.path.join(p, "AzurPromiliaJP.exe")
    if not os.path.exists(exe):
        return None, "NO_EXE|%s" % exe
    return p, None


def find_rocket_dir(game):
    parent = os.path.dirname(game)
    cand = os.path.join(parent, ROCKET_DIR_NAME)
    if os.path.isdir(cand):
        return cand
    try:
        for n in os.listdir(parent):
            q = os.path.join(parent, n)
            if os.path.isdir(q) and "rocket" in n.lower():
                return q
    except OSError:
        pass
    return None


# ---------------------------------------------------------------- bat 渲染

def _fill(text, mapping):
    for k, v in mapping.items():
        text = text.replace("@" + k + "@", v)
    return text


def render_start_bat(tables_inner, game, rocket, node=None, py=None, rundir=None, luru=None):
    """渲染 azupro-start.bat 文本（LF；落盘时换 CRLF + GBK）。"""
    node = node or find_node() or NODE_CANDIDATES[0]
    py = py or find_python()
    rundir = rundir or HERE
    luru = luru or MAIN
    gexe = os.path.join(game, "AzurPromiliaJP.exe")
    vstr = os.path.join(game, VSTR_REL)
    m = {
        "NODE": node, "PY": py, "LURU": luru, "TABLES": tables_inner,
        "RUNDIR": rundir, "GAMEDIR": game, "GEXE": gexe, "VSTR": vstr,
    }
    n = "10" if rocket else "8"
    body = START_HEAD
    if rocket:
        rocketdir = find_rocket_dir(game) or os.path.join(os.path.dirname(game), ROCKET_DIR_NAME)
        body += ROCKET_EXTRA
        m.update({
            "ROCKETDIR": rocketdir,
            "ROCKET": os.path.join(rocketdir, "Rocket.exe"),
            "INJ": os.path.join(rundir, "injector", "azur-inject.exe"),
            "DLLSRC": os.path.join(rocketdir, ROCKET_AP_REL, "d3d11.dll"),
        })
    body += START_COMMON_A.replace("@N@", n)
    body += START_ROCKET_TAIL if rocket else START_PLAIN_TAIL
    return _fill(body, m)


def render_hotlayer_bat(py=None, rundir=None):
    return _fill(HOT_BODY, {"PY": py or find_python(), "RUNDIR": rundir or HERE})


def write_bat(path, text):
    data = text.replace("\n", "\r\n").encode("gbk")
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


# ---------------------------------------------------------------- 部署

def deploy_agent(game):
    """按 known_good.json 部署 game\\dwmapi.dll。返回 (状态串, ok)。"""
    try:
        with open(KNOWN_GOOD, encoding="utf-8") as f:
            kg = json.load(f)
    except Exception as exc:  # noqa: BLE001
        return "ERR|KNOWN_GOOD_UNREADABLE|%s" % exc, False
    pointer = kg.get("pointer", "")
    want = str(kg.get("sha256", "")).upper()
    src = os.path.join(RAW, pointer.replace("/", os.sep))
    if not os.path.exists(src):
        return "ERR|KNOWN_GOOD_SRC_MISSING|%s" % src, False
    dst = os.path.join(game, "dwmapi.dll")
    cur = sha256_file(dst) if os.path.exists(dst) else ""
    if cur == want:
        return "already|%s" % cur[:16], True
    base = os.path.basename(pointer)
    ver = base[len("dwmapi_mods_"):] if base.startswith("dwmapi_mods_") else base
    if ver.endswith(".dll"):
        ver = ver[:-4]
    r = subprocess.run([sys.executable, DEPLOY, "--ver", ver, "--game", game],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    if out:
        print(out)
    if r.returncode != 0:
        return "ERR|DEPLOY_FAILED|rc=%d" % r.returncode, False
    after = sha256_file(dst) if os.path.exists(dst) else ""
    if after != want:
        return "ERR|DEPLOY_SHA_MISMATCH|%s!=%s" % (after[:16], want[:16]), False
    return "deployed|%s" % after[:16], True


def ensure_rocket_files(game, rocketdir):
    """3DMigoto 文件补进游戏目录（缺失才拷）。返回拷贝清单。"""
    ap = os.path.join(rocketdir, ROCKET_AP_REL)
    copied = []
    pairs_file = [
        (os.path.join(ap, "d3dx.ini"), os.path.join(game, "d3dx.ini")),
        (os.path.join(ap, "Rocket"), os.path.join(game, "Rocket")),
    ]
    for src, dst in pairs_file:
        if os.path.exists(src) and not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
            copied.append(os.path.basename(dst))
    src_apmi = os.path.join(ap, "APMI")
    dst_apmi = os.path.join(game, "APMI")
    if os.path.isdir(src_apmi) and not os.path.exists(os.path.join(dst_apmi, "main.ini")):
        shutil.copytree(src_apmi, dst_apmi, dirs_exist_ok=True)
        copied.append("APMI")
    return copied


# ---------------------------------------------------------------- 主流程

def parse_args(argv):
    opt = {"emit": False, "tables": None, "game": None, "rocket": None, "no_deploy": False}
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--emit-setup-bat":
            opt["emit"] = True
            i += 1
        elif a == "--no-deploy":
            opt["no_deploy"] = True
            i += 1
        elif a in ("--tables", "--game", "--rocket") and i + 1 < len(argv):
            opt[a[2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    return opt


def emit_setup_bat():
    path = os.path.join(MAIN, SETUP_BAT_NAME)
    data = SETUP_BAT.replace("@PY@", find_python()).replace("\n", "\r\n").encode("gbk")
    with open(path, "wb") as f:
        f.write(data)
    print("EMIT|%s|%d B|gbk crlf" % (path, len(data)))
    return 0


def main(argv):
    opt = parse_args(argv)
    if opt["emit"]:
        return emit_setup_bat()

    if not opt["tables"] or not opt["game"] or opt["rocket"] in (None, ""):
        print("ERR|USAGE|--tables <Tables路径> --game <游戏目录> --rocket 0|1")
        return 2

    # 1) Tables
    res, err = resolve_tables(opt["tables"])
    if err:
        print("ERR|TABLES|%s" % err)
        return 2
    export_root, tables_inner = res
    try:
        n_json = sum(1 for n in os.listdir(tables_inner) if n.endswith(".json"))
    except OSError:
        n_json = 0
    if n_json < 1:
        print("ERR|TABLES_EMPTY|%s" % tables_inner)
        return 2
    print("TABLES|export=%s|inner=%s|json=%d" % (export_root, tables_inner, n_json))

    # 2) game
    game, err = resolve_game(opt["game"])
    if err:
        print("ERR|GAME|%s" % err)
        return 2
    vstr = os.path.join(game, VSTR_REL)
    if not os.path.exists(vstr):
        print("WARN|VSTR_MISSING|%s" % vstr)
    print("GAME|dir=%s|exe=ok|vstr=%s" % (game, "ok" if os.path.exists(vstr) else "missing"))

    # 3) rocket
    rocket = str(opt["rocket"]).strip() in ("1", "true", "True", "y", "Y")
    rocketdir = None
    if rocket:
        rocketdir = find_rocket_dir(game)
        if not rocketdir:
            print("ERR|ROCKET_DIR_MISSING|%s" % os.path.join(os.path.dirname(game), ROCKET_DIR_NAME))
            return 3
        need = [os.path.join(rocketdir, "Rocket.exe"),
                os.path.join(rocketdir, ROCKET_AP_REL, "d3d11.dll"),
                os.path.join(rocketdir, ROCKET_AP_REL, "d3dx.ini")]
        miss = [p for p in need if not os.path.exists(p)]
        if miss:
            print("ERR|ROCKET_FILES_MISSING|%s" % ";".join(miss))
            return 3
        print("ROCKET|on|dir=%s" % rocketdir)
    else:
        print("ROCKET|off")

    # 4) 环境检查
    node = find_node()
    if not node:
        print("ERR|NODE_NOT_FOUND|C:\\Program Files\\nodejs\\node.exe")
        return 4
    if not os.path.exists(os.path.join(MAIN, "src", "main.js")):
        print("ERR|MAIN_REPO_MISSING|%s" % os.path.join(MAIN, "src", "main.js"))
        return 4
    if not os.path.isdir(os.path.join(MAIN, "node_modules")):
        print("WARN|NODE_MODULES_MISSING|先在 %s 跑 npm ci" % MAIN)
    for f in ("udp_sink.py", "probe_server.py", "live_up.py", "k274_wm_guard.py",
              "watch_mjlog.py", "azur_backup.py", "inject_game.ps1", "deploy_agent.py"):
        if not os.path.exists(os.path.join(HERE, f)):
            print("ERR|RUN_FILE_MISSING|%s" % os.path.join(HERE, f))
            return 4
    if not os.path.exists(os.path.join(HERE, "injector", "azur-inject.exe")):
        print("WARN|INJECTOR_MISSING|%s" % os.path.join(HERE, "injector", "azur-inject.exe"))

    # 5) 部署 agent
    agent_state = "skipped"
    if opt["no_deploy"]:
        print("AGENT|no-deploy")
    else:
        agent_state, ok = deploy_agent(game)
        print("AGENT|%s" % agent_state)
        if not ok:
            return 5

    # 6) rocket 文件补进游戏目录
    if rocket and rocketdir:
        copied = ensure_rocket_files(game, rocketdir)
        print("ROCKET_FILES|copied=%s" % (",".join(copied) if copied else "none"))

    # 7) 生成两份 bat + 状态文件
    py = find_python()
    start_text = render_start_bat(tables_inner, game, rocket, node=node, py=py)
    start_path = os.path.join(MAIN, START_BAT_NAME)
    n1 = write_bat(start_path, start_text)
    hot_text = render_hotlayer_bat(py=py)
    hot_path = os.path.join(MAIN, HOT_BAT_NAME)
    n2 = write_bat(hot_path, hot_text)
    state = {
        "tables": export_root, "tablesInner": tables_inner, "game": game,
        "rocket": bool(rocket), "agent": agent_state,
        "start": start_path, "hot": hot_path,
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    state_path = os.path.join(MAIN, STATE_NAME)
    with io.open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    print("BAT|%s|%d B|%s" % (start_path, n1, "rocket=1" if rocket else "rocket=0"))
    print("BAT|%s|%d B" % (hot_path, n2))
    print("STATE|%s" % state_path)

    print("SETUP_OK|tables=%s|game=%s|rocket=%d|agent=%s|start=%s|hot=%s"
          % (tables_inner, game, 1 if rocket else 0, agent_state, start_path, hot_path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
