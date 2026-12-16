# -*- coding: utf-8 -*-
"""Rocket 管理器控制面（azupro 侧）——访问 + 控制 Rocket，不依赖人手点。

背景（2026-12-14 取证）：Rocket.exe = 原生 x64 + Dear ImGui 自绘 UI（窗口类 `ImGui Platform`，
无 UIA 控件树、无子控件），公告页是 WebView2（`Chrome_WidgetWin_1`）。所以访问面只有三条：
  ① 窗口矩形 + 截图（PrintWindow / 屏幕抓取）
  ② PostMessage 鼠标键盘（ImGui 走 WndProc，投递即入队，不需要前台）
  ③ 文件面（`backing\\Mods\\AP\\` 与 `backing\\config.ini`）—— 最稳的一层

用法（脚本在可写受控根内，py-run 执行）：
  status                窗口/进程/几何/前台
  shot <out.png>        截窗口（默认 PrintWindow，--front 才置前抓屏）
  click <x> <y> [n]     客户区坐标左键点击（默认 1 次）
  key <vk> [n]          PostMessage 按键（vk 十进制，如 0x0D=13 回车）
  mods                  列 Mods\\AP 下 mod（角色/目录/启用态/key 名）
  mod <on|off> <子串>   启停（3DMigoto 约定：目录前缀 DISABLED_）

判据：status 回 hwnd 且 shot 出的图能看到界面；click 后界面状态变化（下一张图对比）。

🔴 列名纪律（2026-12-14）：`local_keys=` 与 `ini_consts=` **都是磁盘上的静态值**
（`local_keys` ← `.Rocket_ModConfig.json` 的 keyNames；`ini_consts` ← `mod.ini` 的
`[Constants] global $x = 0`）。它们**不是** 3DMigoto 报回的运行时状态——
判「loader 有没有登记切换键 / mod 有没有渲染命中」只能看 Rocket 的 UI 状态行
（`shot` + 转录）或游戏内目视，不要再用这两列下结论（判例：上一轮据此误判 `verified`）。
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

ROCKET_ROOT = r"D:\SteamLibrary\Game\YostarGames\Rocket 管理器"
MODS_AP = ROCKET_ROOT + r"\backing\Mods\AP"
DISABLED = "DISABLED_"

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def find_window():
    """Rocket 主窗口：类名含 ImGui（标题会变：Rocket 管理器 / RocketStartupAnimation / 2921_启动）。"""
    cands = []

    def cb(h, l):
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, cls, 256)
        if "ImGui" not in cls.value:
            return True
        n = user32.GetWindowTextLengthW(h)
        buf = ctypes.create_unicode_buffer(n + 2)
        user32.GetWindowTextW(h, buf, n + 1)
        cands.append((h, buf.value, cls.value))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    if not cands:
        return (None, None, None)
    cands.sort(key=lambda c: (("Animation" in c[1]), not user32.IsWindowVisible(c[0])))
    return cands[0]


def win_rect(h):
    r = wt.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def client_size(h):
    r = wt.RECT()
    user32.GetClientRect(h, ctypes.byref(r))
    return r.right - r.left, r.bottom - r.top


def pid_of(h):
    p = wt.DWORD(0)
    user32.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def fg_title():
    h = user32.GetForegroundWindow()
    n = user32.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(n + 2)
    user32.GetWindowTextW(h, buf, n + 1)
    return "%x:%r" % (h, buf.value)


def cmd_status():
    h, title, cls = find_window()
    if not h:
        print("STATUS|Rocket window not found")
        return 1
    x, y, w, hh = win_rect(h)
    cw, ch = client_size(h)
    print("STATUS|hwnd=%s pid=%s class=%r title=%r" % (hex(h), pid_of(h), cls, title))
    print("  window=(%d,%d %dx%d) client=%dx%d visible=%s iconic=%s"
          % (x, y, w, hh, cw, ch, user32.IsWindowVisible(h), user32.IsIconic(h)))
    print("  foreground=%s" % fg_title())
    return 0


def cmd_shot(out, front=False):
    h, title, _cls = find_window()
    if not h:
        print("SHOT|window not found")
        return 1
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)          # SW_RESTORE
    if front:
        user32.SetForegroundWindow(h)
    w, hh = client_size(h)
    from PIL import Image

    hwndDC = user32.GetWindowDC(h)
    mfcDC = gdi32.CreateCompatibleDC(hwndDC)
    bmp = gdi32.CreateCompatibleBitmap(hwndDC, w, hh)
    gdi32.SelectObject(mfcDC, bmp)
    ok = user32.PrintWindow(h, mfcDC, 2)  # PW_RENDERFULLCONTENT
    bi = struct.pack("<IiiHHIIiiII", 40, w, -hh, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * hh * 4)
    lines = gdi32.GetDIBits(mfcDC, bmp, 0, hh, buf, bi, 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mfcDC)
    user32.ReleaseDC(h, hwndDC)
    img = Image.frombuffer("RGB", (w, hh), buf.raw, "raw", "BGRX", 0, 1)
    if not front:
        pass
    img.save(out)
    nz = sum(1 for p in img.resize((max(1, w // 8), max(1, hh // 8))).getdata() if p != (0, 0, 0))
    print("SHOT|%s %dx%d printwindow_ok=%s dib_lines=%s nonblack_cells=%d front=%s"
          % (out, w, hh, ok, lines, nz, front))
    return 0 if nz else 2


def post_mouse(h, msg, x, y):
    lp = (y << 16) | (x & 0xFFFF)
    user32.PostMessageW(h, msg, 0, lp)


def cmd_click(x, y, n=1, delay_ms=120):
    h, _t, _c = find_window()
    if not h:
        print("CLICK|window not found")
        return 1
    w, hh = client_size(h)
    if not (0 <= x < w and 0 <= y < hh):
        print("CLICK|out of client rect (%dx%d)" % (w, hh))
        return 2
    WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
    for i in range(n):
        post_mouse(h, WM_MOUSEMOVE, x, y)
        user32.PostMessageW(h, WM_LBUTTONDOWN, 1, (y << 16) | (x & 0xFFFF))
        user32.PostMessageW(h, WM_LBUTTONUP, 0, (y << 16) | (x & 0xFFFF))
        if i + 1 < n:
            ctypes.windll.kernel32.Sleep(delay_ms)
    print("CLICK|hwnd=%s (%d,%d) x%d" % (hex(h), x, y, n))
    return 0


def cmd_key(vk, n=1):
    h, _t, _c = find_window()
    if not h:
        print("KEY|window not found")
        return 1
    for i in range(n):
        user32.PostMessageW(h, 0x0100, vk, 0x00000001)   # WM_KEYDOWN
        user32.PostMessageW(h, 0x0101, vk, 0xC0000001)   # WM_KEYUP
        if i + 1 < n:
            ctypes.windll.kernel32.Sleep(120)
    print("KEY|hwnd=%s vk=0x%02X x%d" % (hex(h), vk, n))
    return 0


def cmd_mods():
    import json
    import os
    if not os.path.isdir(MODS_AP):
        print("MODS|not found: %s" % MODS_AP)
        return 1
    total = 0
    for role in sorted(os.listdir(MODS_AP)):
        rp = os.path.join(MODS_AP, role)
        if not os.path.isdir(rp):
            continue
        for name in sorted(os.listdir(rp)):
            mp = os.path.join(rp, name)
            if not os.path.isdir(mp):
                continue
            on = not name.startswith(DISABLED)
            cfg = os.path.join(mp, ".Rocket_ModConfig.json")
            keys = ""
            if os.path.isfile(cfg):
                try:
                    d = json.load(open(cfg, encoding="utf-8-sig"))
                    keys = ",".join(sorted(set(d.get("keyNames", {}).values())))
                except Exception as ex:
                    keys = "cfg_err:%s" % ex
            ini = []
            for root, _dirs, files in os.walk(mp):
                for f in files:
                    if f.lower().endswith(".ini"):
                        ini.append(os.path.relpath(os.path.join(root, f), mp))
            print("MOD|%s|%s|%s|local_keys=%s|ini=%s"
                  % ("ON " if on else "OFF", role, name, keys, ";".join(ini[:6])))
            total += 1
    print("MODS|total=%d root=%s" % (total, MODS_AP))
    return 0


def cmd_mod(flag, needle):
    import os
    hits = []
    for role in sorted(os.listdir(MODS_AP)):
        rp = os.path.join(MODS_AP, role)
        if not os.path.isdir(rp):
            continue
        for name in os.listdir(rp):
            mp = os.path.join(rp, name)
            if not os.path.isdir(mp):
                continue
            base = name[len(DISABLED):] if name.startswith(DISABLED) else name
            if needle.lower() in base.lower():
                hits.append((role, name, mp))
    if not hits:
        print("MOD|no match: %s" % needle)
        return 1
    if len(hits) > 1:
        print("MOD|ambiguous %d hits:" % len(hits))
        for role, name, _mp in hits:
            print("   %s/%s" % (role, name))
        return 2
    role, name, mp = hits[0]
    parent = os.path.dirname(mp)
    if flag in ("off", "disable"):
        if name.startswith(DISABLED):
            print("MOD|already off: %s/%s" % (role, name))
            return 0
        dst = os.path.join(parent, DISABLED + name)
    else:
        if not name.startswith(DISABLED):
            print("MOD|already on: %s/%s" % (role, name))
            return 0
        dst = os.path.join(parent, name[len(DISABLED):])
    os.rename(mp, dst)
    print("MOD|%s -> %s" % (name, os.path.basename(dst)))
    return 0


def cmd_click_screen(sx, sy, n=1):
    """按屏幕坐标点：找该点下的窗口 → 转到它的 client 坐标 → PostMessage。"""
    h, _title, _cls = find_window()
    WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
    pt = wt.POINT(sx, sy)
    target = user32.WindowFromPoint(pt)
    root = user32.GetAncestor(target, 2)
    for w in (target, root):
        if not w:
            continue
        cp = wt.POINT(sx, sy)
        user32.ScreenToClient(w, ctypes.byref(cp))
        for _ in range(n):
            user32.PostMessageW(w, WM_MOUSEMOVE, 0, (cp.y << 16) | (cp.x & 0xFFFF))
            user32.PostMessageW(w, WM_LBUTTONDOWN, 1, (cp.y << 16) | (cp.x & 0xFFFF))
            user32.PostMessageW(w, WM_LBUTTONUP, 0, (cp.y << 16) | (cp.x & 0xFFFF))
    print("CLICKSCREEN|(%d,%d) target=%s root=%s x%d" % (sx, sy, hex(target), hex(root), n))
    return 0


def cmd_wins():
    rows = []

    def cb(h, l):
        n = user32.GetWindowTextLengthW(h)
        buf = ctypes.create_unicode_buffer(n + 2)
        user32.GetWindowTextW(h, buf, n + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, cls, 256)
        p = wt.DWORD(0)
        user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if buf.value or "ImGui" in cls.value:
            rows.append((h, p.value, cls.value, buf.value))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    shown = 0
    for h, pid, cls, ttl in rows:
        if "ImGui" not in cls and "Rocket" not in ttl:
            continue
        x, y, w, hh = win_rect(h)
        print("WIN|%s pid=%s vis=%s rect=(%d,%d %dx%d) class=%r title=%r"
              % (hex(h), pid, user32.IsWindowVisible(h), x, y, w, hh, cls, ttl[:40]))
        shown += 1
    print("WINS|shown=%d total=%d" % (shown, len(rows)))
    return 0


def iter_procs():
    """枚举进程：(pid, exe 名)。"""
    TH32CS_SNAPPROCESS = 0x2

    class PE32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD),
                    ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap in (0, -1, 0xFFFFFFFF):
        return []
    pe = PE32W()
    pe.dwSize = ctypes.sizeof(PE32W)
    out = []
    ok = k32.Process32FirstW(snap, ctypes.byref(pe))
    while ok:
        out.append((pe.th32ProcessID, pe.szExeFile))
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    return out


def proc_modules(pid):
    """枚举某进程已加载模块名（小写）。"""
    TH32CS_SNAPMODULE = 0x8
    TH32CS_SNAPMODULE32 = 0x10

    class ME32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.c_void_p),
                    ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE), ("szModule", ctypes.c_wchar * 256),
                    ("szExePath", ctypes.c_wchar * 260)]

    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snap in (0, -1, 0xFFFFFFFF):
        return None
    me = ME32W()
    me.dwSize = ctypes.sizeof(ME32W)
    out = []
    ok = k32.Module32FirstW(snap, ctypes.byref(me))
    while ok:
        out.append(me.szModule.lower())
        ok = k32.Module32NextW(snap, ctypes.byref(me))
    k32.CloseHandle(snap)
    return out


def read_ini_simple(path):
    """极简 ini 读取：{section: [(k, v), ...]}，保留顺序，忽略 ; 注释。"""
    import io
    sec = "?"
    data = {}
    for raw in io.open(path, encoding="utf-8-sig", errors="replace").read().splitlines():
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            sec = line[1:-1]
            data.setdefault(sec, [])
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            data.setdefault(sec, []).append((k.strip(), v.strip()))
    return data


def scan_mods_detail():
    """扫 Mods\\AP：角色 / mod / 启用态 / keyNames / 每个 ini 的 [Constants] 变量。"""
    import json
    import os
    rows = []
    if not os.path.isdir(MODS_AP):
        return rows
    for role in sorted(os.listdir(MODS_AP)):
        rp = os.path.join(MODS_AP, role)
        if not os.path.isdir(rp):
            continue
        for name in sorted(os.listdir(rp)):
            mp = os.path.join(rp, name)
            if not os.path.isdir(mp):
                continue
            on = not name.startswith(DISABLED)
            base = name[len(DISABLED):] if name.startswith(DISABLED) else name
            keys, keymap = [], {}
            cfg = os.path.join(mp, ".Rocket_ModConfig.json")
            if os.path.isfile(cfg):
                try:
                    d = json.load(open(cfg, encoding="utf-8-sig"))
                    keymap = d.get("keyNames", {}) or {}
                    keys = sorted(set(keymap.values()))
                except Exception:
                    pass
            inis, consts = [], []
            for root, _dirs, files in os.walk(mp):
                for f in files:
                    if not f.lower().endswith(".ini"):
                        continue
                    p = os.path.join(root, f)
                    rel = os.path.relpath(p, mp)
                    ini = read_ini_simple(p)
                    for _sec, kvs in ini.items():
                        for k, v in kvs:
                            if k == "namespace":
                                consts.append(("ns", v))
                    for k, v in ini.get("Constants", []):
                        if not k.startswith("global"):
                            continue
                        nm = k
                        for w in ("global", "persist"):
                            nm = nm.replace(w, "")
                        nm = nm.strip()
                        if nm:
                            consts.append((rel, "%s=%s" % (nm, v.strip())))
                    inis.append(rel)
            rows.append({"role": role, "name": base, "dir": mp, "on": on,
                         "keys": keys, "keymap": keymap, "inis": inis, "consts": consts})
    return rows


def cmd_state(full=False):
    import os
    h, title, cls = find_window()
    if h:
        x, y, w, hh = win_rect(h)
        print("STATE|rocket=up pid=%s hwnd=%s title=%r rect=(%d,%d %dx%d) visible=%s foreground=%s"
              % (pid_of(h), hex(h), title, x, y, w, hh, user32.IsWindowVisible(h), fg_title()))
    else:
        print("STATE|rocket=absent")

    ini_path = os.path.join(ROCKET_ROOT, "backing", "config.ini")
    if os.path.isfile(ini_path):
        ini = read_ini_simple(ini_path)
        sel = dict(ini.get("用户选择", [])).get("游戏选择", "?")
        ap = dict(ini.get("蓝色星原", []))
        print("CFG|file=%s|游戏选择=%s|包名=%s|目录=%s|路径=%s"
              % (ini_path, sel, ap.get("蓝色星原包名", "?"),
                 ap.get("蓝色星原目录", "?"), ap.get("蓝色星原路径", "?")))
        for sec in ini:
            if sec in ("教程", "用户设置", "用户选择", "界面6分类布局", "管理器界面", "蓝色星原"):
                continue
            print("CFG.sec|%s|%s" % (sec, ",".join("%s=%s" % kv for kv in ini[sec])))

    gp = [(p, n) for p, n in iter_procs() if n.lower() in ("azurpromiliajp.exe", "azurpromilia.exe")]
    if not gp:
        print("GAME|not running")
    for pid, name in gp:
        mods = proc_modules(pid) or []
        hit = [m for m in mods if m in ("d3d11.dll", "dwmapi.dll", "d3d9.dll", "version.dll")]
        print("GAME|exe=%s pid=%d modules=%d loaded=%s" % (name, pid, len(mods), ",".join(hit) or "-"))

    rows = scan_mods_detail()
    for r in rows:
        vars_ = ",".join(v for _f, v in r["consts"] if not v.startswith("namespace"))
        print("MOD|%s|%s|%s|local_keys=%s|ini_consts=%s|inis=%s"
              % ("ON " if r["on"] else "OFF", r["role"], r["name"],
                 ",".join(r["keys"]), vars_[:300], ";".join(r["inis"][:4])))
    print("MODS|total=%d root=%s" % (len(rows), MODS_AP))
    return 0


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "status":
        return cmd_status()
    if cmd == "shot":
        out = argv[1] if len(argv) > 1 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\rocket_shot.png"
        return cmd_shot(out, front="--front" in argv)
    if cmd == "click":
        return cmd_click(int(argv[1]), int(argv[2]), int(argv[3]) if len(argv) > 3 else 1)
    if cmd == "key":
        return cmd_key(int(argv[1], 0), int(argv[2]) if len(argv) > 2 else 1)
    if cmd == "clickscreen":
        return cmd_click_screen(int(argv[1]), int(argv[2]), int(argv[3]) if len(argv) > 3 else 1)
    if cmd == "state":
        return cmd_state()
    if cmd == "wins":
        return cmd_wins()
    if cmd == "mods":
        return cmd_mods()
    if cmd == "mod":
        return cmd_mod(argv[1], argv[2])
    print("unknown cmd: %s" % cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
