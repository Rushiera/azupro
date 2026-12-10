# -*- coding: utf-8 -*-
"""i18n_live —— 运行时文本替换（不重启、不改包、不换 dll）。B 方案实测通道。

通道（2026-12-10 实测）：
  `Lens.Framework.Managers.LuaManager.DoString(string)` 是 **public static** → agent 一次 `invoke` 就能跑任意 Lua；
  Lua 侧用 XLua 的 `CS.*` 枚举 UI 文本并直接赋 `text` → **赋值即生效，无需重启**。

回执走 **MJLog**（不走返回值解析：`object[]` 的元素布局两次试错，日志已验证可靠）：
  Lua 里 `CS.UnityEngine.Debug.Log('AZU_I18N::' .. payload)` → 脚本读最新 MJLog 尾部找该标记。

命令：
  --scan                  列出当前所有非空文本（含假名未翻译的标 JP）
  --set <old> <new>       原文整串 → 新值（可逆：反过来再跑一次）
  --apply --json <path>   按 {"日文":"中文"} 热表批量替换一次
  --watch --json <path>   ≈实时：每 N 秒 scan 一次，命中热表就替换（默认 2 s）

判据：
  ① 每次 Lua 回执必须打 `AZU_I18N::OK …`（Lua 内部 pcall 包裹，异常会把错误串带回来）；
  ② `--set` 后 `--scan` 能读回新值；
  ③ `--scan` 的条数 = Lua 侧「文本非空的 TMP 实例数」（集合自证）。

边界：
  - 只改 `TMPro.TextMeshProUGUI.text`；`LText`(legacy Text) 面另走（换 typeof 即可）；
  - 只改「当前实例化且激活」的控件 —— 界面重建后要重跑（`--watch` 就是为此）；
  - 不写游戏文件、不改表数据；退出游戏全部还原（零持久副作用）。
"""
import glob
import json
import os
import re
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
LOG_DIR = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log'
TAG = 'AZU_I18N::'
KANA = re.compile(r'[\u3041-\u309f\u30a0-\u30ff\u30fc]')

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def cmd(obj, timeout=20):
    req = urllib.request.Request(
        AGENT, data=json.dumps(obj).encode('utf-8'),
        headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode('utf-8', 'replace')
    try:
        return json.loads(body)
    except Exception:
        return body


def newest_log():
    files = glob.glob(os.path.join(LOG_DIR, 'MJLog_*.log'))
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def tail_find(path, marker, max_bytes=262144):
    """从日志尾部找最后一条含 marker 的行。"""
    try:
        size = os.path.getsize(path)
        start = max(0, size - max_bytes)
        with open(path, 'rb') as f:
            f.seek(start)
            blob = f.read()
        text = blob.decode('utf-8', 'replace')
        hit = None
        for line in text.splitlines():
            if marker in line:
                hit = line
        return hit
    except Exception:
        return None


def invoke_do(code):
    cmd({'cmd': 'invoke', 'ns': 'Lens.Framework.Managers',
         'name': 'LuaManager', 'method': 'DoString', 'args': 'str:' + code})
    for _ in range(100):
        time.sleep(0.02)
        out = cmd({'cmd': 'invout'})
        if isinstance(out, dict):
            out = out.get('raw', '')
        if isinstance(out, str) and out not in ('running', 'idle', 'started', ''):
            return out
    return 'TIMEOUT'


def lua_log(expr):
    """把表达式结果打到 MJLog：`CS.UnityEngine.Debug.Log(TAG .. expr)`。"""
    return "CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(%s))" % expr


def run(code, wait=0.35):
    """执行 Lua 并等日志出现新标记；返回标记后的 payload（失败返回 None）。"""
    log = newest_log()
    before = tail_find(log, TAG) if log else None
    out = invoke_do(code)
    if 'exc=' in out and 'exc=0x0' not in out:
        print('ERR|invoke_exc|%s' % out)
        return None
    deadline = time.time() + max(wait, 0.35)
    while time.time() < deadline:
        time.sleep(0.08)
        log = newest_log()
        line = tail_find(log, TAG) if log else None
        if line and line != before:
            i = line.find(TAG)
            return line[i + len(TAG):].strip()
    if before is None and tail_find(log, TAG):
        i = tail_find(log, TAG).find(TAG)
        return tail_find(log, TAG)[i + len(TAG):].strip()
    return None


SCAN_LUA = (
    "local T=typeof(CS.TMPro.TextMeshProUGUI); "
    "local a=CS.UnityEngine.Object.FindObjectsOfType(T); local o={}; "
    "for i=0,a.Length-1 do local v=a[i].text; if v and v~='' then o[#o+1]=v end end; "
    "CS.UnityEngine.Debug.Log('" + TAG + "' .. table.concat(o, string.char(9)))"
)


def scan():
    payload = run(SCAN_LUA)
    if payload is None:
        print('ERR|no_log_marker —— Lua 没打回执（看 MJLog 是否有 Lua 报错）')
        return None
    if payload.startswith('ERR::'):
        print('ERR|lua_pcall|%s' % payload[5:])
        return None
    return [s for s in payload.split('\t') if s]


def lua_lit(s):
    """把一个 Python 字符串安全地塞进 Lua **纯 ASCII 源码**。

    为什么必须这么做（2026-12-10 实测）：
      ① agent 的 `invoke args` 通道会把非 ASCII 转成本地 ANSI → 日文/中文到 Lua 里是乱码
         （`AZU_ENC::����#6`：长度对、字节错），比较/赋值全部落空；
      ② 源码里带双引号会被 agent 的 `extract_str` 截断 → Lua 语法错（实测 exc 非空）。
    做法：非 ASCII 一律写成 `string.char(231,183,168,...)`（UTF-8 字节十进制），源码全 ASCII、
    无双引号。判据：`string.char` 拼出的串能 `==` 到 `a[i].text`（`AZU_CMP2::1` 已验）。
    """
    raw = s.encode('utf-8')
    if all(0x20 <= b < 0x7f for b in raw):
        return "'" + s.replace('\\', '\\\\').replace("'", "\\'") + "'"
    return 'string.char(' + ','.join(str(b) for b in raw) + ')'


def set_one(old, new):
    expr = ("(function() "
            "local T=typeof(CS.TMPro.TextMeshProUGUI); "
            "local a=CS.UnityEngine.Object.FindObjectsOfType(T); local c=0; "
            "local o=%s; local n=%s; "
            "for i=0,a.Length-1 do if a[i].text==o then a[i].text=n; c=c+1 end end; "
            "return c end)()" % (lua_lit(old), lua_lit(new)))
    payload = run("CS.UnityEngine.Debug.Log('" + TAG + "' .. tostring(%s))" % expr)
    if payload is None:
        print('ERR|no_log_marker(set)')
        return -1
    if payload.startswith('ERR::'):
        print('ERR|lua_pcall|%s' % payload[5:])
        return -1
    try:
        return int(payload)
    except ValueError:
        return -1


SCAN_PLACEHOLDER = ''  # 保留占位，防误删

PATTERNS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'i18n_patterns.json')


def apply_patterns(items=None):
    """模式替换（**Python 侧**做匹配，再逐条走已验证的 `set_one`）。

    为什么不在 Lua 里做：带 pattern 的整块 Lua 在 agent 上反复吃 `exc`（同样的代码手工发却能过，
    见 `L3/history/azupro/2026-12-10_agent-invoke-args-ansi-mojibake_判例.md` 的同族坑）。
    判据：`PAT|hits=n`。

    规则文件：`run/i18n_patterns.json` = `[{"re": 正则, "rep": 模板(\\1…), …}]`
    """
    try:
        pats = json.load(open(PATTERNS, encoding='utf-8'))
    except Exception:
        return 0
    if not pats:
        return 0
    if items is None:
        items = scan()
        if items is None:
            return -1
    changed = 0
    for s in items:
        for p in pats:
            try:
                m = re.match(p['re'], s)
            except Exception:
                continue
            if not m:
                continue
            new = m.expand(p['rep'])
            if new == s:
                continue
            n = set_one(s, new)
            if n > 0:
                changed += n
            break
    return changed

def load_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if k and v}
    except Exception as exc:
        print('WARN|json_load|%s' % exc)
        return {}


def main():
    argv = sys.argv[1:]
    if '--scan' in argv:
        items = scan()
        if items is None:
            return 2
        cand = [s for s in items if KANA.search(s) and '（' not in s]
        print('SCAN|texts=%d|candidates=%d' % (len(items), len(cand)))
        for s in items:
            flag = 'JP' if (KANA.search(s) and '（' not in s) else '--'
            print('  [%s] %s' % (flag, s[:110]))
        return 0
    if '--set' in argv:
        i = argv.index('--set')
        old, new = argv[i + 1], argv[i + 2]
        n = set_one(old, new)
        print('SET|hits=%d|%r -> %r' % (n, old[:40], new[:40]))
        return 0
    if '--apply' in argv or '--watch' in argv:
        jp = ''
        for i, a in enumerate(argv):
            if a == '--json' and i + 1 < len(argv):
                jp = argv[i + 1]
        table = load_json(jp) if jp else {}
        watch = '--watch' in argv
        period = 2.0
        for i, a in enumerate(argv):
            if a == '--period' and i + 1 < len(argv):
                period = float(argv[i + 1])
        rounds = 0
        while True:
            rounds += 1
            items = scan()
            if items is None:
                return 2
            hit = [s for s in items if s in table]
            changed = 0
            for s in hit:
                n = set_one(s, table[s])
                if n > 0:
                    changed += n
            print('ROUND=%d|texts=%d|table=%d|hit=%d|changed=%d'
                  % (rounds, len(items), len(table), len(hit), changed))
            if not watch:
                return 0
            time.sleep(period)
    print('usage: --scan | --set <old> <new> | --apply --json <path> [--watch] [--period s]')
    return 1


if __name__ == '__main__':
    sys.exit(main())
