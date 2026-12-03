"""关闭标题含关键词的 #32770 消息框（ACE 弹窗等）。

用法：py-run close_msgbox.py <keyword>
做法：EnumWindows 找可见 #32770 顶层窗口 → 标题匹配 → 枚举子窗口点按钮（BM_CLICK）
      → 兜底 PostMessage WM_CLOSE。宿主可能是 csrss（服务类消息框），直接杀进程不可行。
输出：每命中一行 hwnd/标题/动作；末行计数。
"""

import ctypes
import ctypes.wintypes as wt
import sys

u32 = ctypes.windll.user32

WM_CLOSE = 0x0010
BM_CLICK = 0x00F5

EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def title_of(hwnd):
    n = u32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    u32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def children(hwnd):
    out = []

    def cb(h, _l):
        out.append(h)
        return True

    u32.EnumChildWindows(hwnd, EnumProc(cb), 0)
    return out


def main() -> int:
    kw = sys.argv[1] if len(sys.argv) > 1 else "17026"
    targets = []

    def cb(hwnd, _l):
        if not u32.IsWindowVisible(hwnd):
            return True
        cls = ctypes.create_unicode_buffer(64)
        u32.GetClassNameW(hwnd, cls, 64)
        if cls.value != "#32770":
            return True
        t = title_of(hwnd)
        if kw and kw not in t:
            return True
        targets.append((hwnd, t))
        return True

    u32.EnumWindows(EnumProc(cb), 0)
    hit = 0
    for hwnd, t in targets:
        hit += 1
        clicked = 0
        for ch in children(hwnd):
            cls = ctypes.create_unicode_buffer(64)
            u32.GetClassNameW(ch, cls, 64)
            if cls.value == "Button":
                u32.PostMessageW(ch, BM_CLICK, 0, 0)
                clicked += 1
        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        print(f"hwnd={hwnd} buttons={clicked} title={t}")
    print(f"total_hit={hit} keyword={kw}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
