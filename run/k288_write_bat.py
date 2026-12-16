# -*- coding: utf-8 -*-
"""k288_write_bat.py — 生成 azurpro 一键启动 bat（GBK + CRLF，cmd 才能正确解析）+ inject_game.ps1。

为什么单独一个：`.bat` 必须是 GBK + CRLF，text-write 写 UTF-8/LF 会让 cmd 解析崩。
为什么另有 ps1：bat [8/10] 的 Start-Process -ArgumentList 会把含空格路径按空格拆参数
（2026-12-15 实证：%DLLSRC% 的 "Rocket 管理器" 被拆成 "…\\Rocket" + "管理器\\…" ⇒ azur-inject 收到目录当 dll、静默失败）。
ps1 里自己给每个参数加引号。
用法：py-run workspace:azupro/raw/azupro/run/k288_write_bat.py
判据：stdout 打印 out / bytes / encoding + 七件路径存在性；双击后能起且进主界面。

2026-12-17：模板改为 K.render_start_bat / render_hotlayer_bat（与 k343 azupro-setup 同一份模板，
老位置 D:\\SteamLibrary\\Game\\YostarGames\\azurpro-start.bat 保留为兼容入口）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import k343_azupro_setup as K  # noqa: E402

OUT = r"D:\SteamLibrary\Game\YostarGames\azurpro-start.bat"
OUT_HOT = r"D:\SteamLibrary\Game\YostarGames\azurpro-hotlayer.bat"
OUT_PS1 = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\inject_game.ps1"
LEGACY_TABLES = r"D:\Mau\WorkSpace\azupro\Tables\Tables"
LEGACY_GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"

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


def main():
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    start_text = K.render_start_bat(LEGACY_TABLES, LEGACY_GAME, True)
    n = K.write_bat(OUT, start_text)
    print("out=%s bytes=%d encoding=gbk crlf=1" % (OUT, n))

    hot_text = K.render_hotlayer_bat()
    nh = K.write_bat(OUT_HOT, hot_text)
    print("out=%s bytes=%d encoding=gbk crlf=1" % (OUT_HOT, nh))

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
