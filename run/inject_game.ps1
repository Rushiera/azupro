# inject_game.ps1 — 由 k288_write_bat.py 生成（勿手改）。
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
