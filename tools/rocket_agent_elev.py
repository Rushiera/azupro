# -*- coding: utf-8 -*-
"""Rocket 提权控制面 agent（一次 UAC，之后全走 HTTP）。

为什么需要它（2026-12-14 实测）：
  Rocket 必须以 High 完整性运行才能注入 High 的游戏（medium 注入必失败）；
  但 medium 进程既不能 PrintWindow 它的窗口、也不能 PostMessage 进去（UIPI）。
  ⇒ 控制面自己也必须提权，并通过本机回环 HTTP 暴露给 medium 的调用方。

自举：以 Medium 启动 → 自己 ShellExecuteW(runas) 重启 → 以 High 起 HTTP 服务。
端点（127.0.0.1:18795）：
  GET /state                      窗口/进程/几何
  GET /wins                       只有 ImGui 类的窗口
  GET /shot?out=<png>[&front=1]   截图（PrintWindow，返回 nonblack 计数）
  GET /click?x=&y=[&n=]           客户区坐标点击
  GET /clickscreen?x=&y=[&n=]     屏幕坐标点击
  GET /key?vk==&n=                PostMessage 按键

判据：/state 回 IL=high；/shot 的 nonblack>0。
"""
import ctypes
import json
import os
import sys
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rocketctl as R  # noqa: E402

PORT = 18795
LOG = os.path.join(HERE, "CatTemp", "rocket_agent_elev.log")


def il_high():
    adv = ctypes.windll.advapi32
    k32 = ctypes.windll.kernel32
    h = k32.GetCurrentProcess()
    tok = ctypes.c_void_p()
    if not adv.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):
        return False, "token_fail"
    e = ctypes.c_uint32(0)
    sz = ctypes.c_uint32(4)
    ok = adv.GetTokenInformation(tok, 20, ctypes.byref(e), sz, ctypes.byref(sz))  # TokenElevation
    k32.CloseHandle(tok)
    return bool(ok and e.value), ("elevated=%d" % e.value)


def log(msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


def self_elevate():
    script = os.path.abspath(__file__)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable,
                                             '"%s"' % script, HERE, 1)
    return rc


def main():
    high, info = il_high()
    if not high:
        rc = self_elevate()
        print("BOOTSTRAP|not elevated (%s) -> ShellExecuteW(runas) rc=%s （UAC 需本人点「是」）" % (info, rc))
        return 0

    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path == "/state":
                    h, title, cls = R.find_window()
                    if not h:
                        return self._json({"ok": False, "rocket": "absent"})
                    x, y, w, hh = R.win_rect(h)
                    cw, ch = R.client_size(h)
                    return self._json({"ok": True, "hwnd": hex(h), "pid": R.pid_of(h),
                                       "title": title, "class": cls,
                                       "rect": [x, y, w, hh], "client": [cw, ch],
                                       "visible": bool(R.user32.IsWindowVisible(h)),
                                       "foreground": R.fg_title(), "il": info})
                if u.path == "/wins":
                    rows = []

                    def cb(h, l):
                        cls = ctypes.create_unicode_buffer(256)
                        R.user32.GetClassNameW(h, cls, 256)
                        if "ImGui" in cls.value:
                            n = R.user32.GetWindowTextLengthW(h)
                            buf = ctypes.create_unicode_buffer(n + 2)
                            R.user32.GetWindowTextW(h, buf, n + 1)
                            rows.append({"hwnd": hex(h), "title": buf.value,
                                         "rect": list(R.win_rect(h))})
                        return True

                    R.user32.EnumWindows(R.WNDENUMPROC(cb), 0)
                    return self._json({"ok": True, "wins": rows})
                if u.path == "/shot":
                    out = q.get("out", os.path.join(HERE, "CatTemp", "rocket_shot.png"))
                    front = q.get("front") == "1"
                    rc = R.cmd_shot(out, front=front)
                    nz = -1
                    try:
                        from PIL import Image
                        img = Image.open(out).convert("RGB")
                        small = img.resize((max(1, img.size[0] // 8), max(1, img.size[1] // 8)))
                        nz = sum(1 for px in small.get_flattened_data() if px != (0, 0, 0))
                    except Exception as ex:
                        log("shot nz err %s" % ex)
                    return self._json({"ok": rc == 0, "out": out, "nonblack": nz})
                if u.path == "/click":
                    rc = R.cmd_click(int(q["x"]), int(q["y"]), int(q.get("n", 1)))
                    return self._json({"ok": rc == 0})
                if u.path == "/clickscreen":
                    rc = R.cmd_click_screen(int(q["x"]), int(q["y"]), int(q.get("n", 1)))
                    return self._json({"ok": rc == 0})
                if u.path == "/key":
                    rc = R.cmd_key(int(q["vk"], 0), int(q.get("n", 1)))
                    return self._json({"ok": rc == 0})
                return self._json({"ok": False, "err": "unknown endpoint"}, 404)
            except Exception as ex:
                log("ERR %s %s" % (u.path, ex))
                return self._json({"ok": False, "err": str(ex)}, 500)

    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    log("listening 127.0.0.1:%d il=%s" % (PORT, info))
    print("AGENT|listening 127.0.0.1:%d il=%s" % (PORT, info))
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
