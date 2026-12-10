# -*- coding: utf-8 -*-
"""k254 —— 快捷键通道自证：注入一次 `VK`，看 `i18n_hotkey.py` 是否落 `HOT|vk=0x??` 行。

为什么可以注入：`GetAsyncKeyState` 读的是**系统级异步键状态**，与焦点无关；注入前先确认前台是游戏
（`run/k187_fg.py` 的 `is_game_foreground`），避免把字符打进她的输入框。
判据：日志新增一行 `HOT|vk=0x??|…`；`changed` 与 `miss` 都在行里（`#171` 的回显判据）。
"""
import ctypes
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOGF = os.path.join(HERE, 'i18n_hotkey.log')
user32 = ctypes.windll.user32


def lines():
    try:
        return open(LOGF, encoding='utf-8').read().splitlines()
    except Exception:
        return []


def press(vk):
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.10)
    user32.keybd_event(vk, 0, 2, 0)


def main():
    argv = sys.argv[1:]
    vk = 0xC0
    if '--vk' in argv:
        vk = int(argv[argv.index('--vk') + 1], 0)
    before = lines()
    print('before_lines=%d' % len(before))
    press(vk)
    time.sleep(2.5)
    after = lines()
    new = after[len(before):]
    print('after_lines=%d new=%d' % (len(after), len(new)))
    for line in new:
        print('  ' + line)
    hit = [l for l in new if 'HOT|vk=' in l]
    print('VERDICT|%s' % ('HOT_SEEN' if hit else 'NO_HOT'))
    return 0 if hit else 1


if __name__ == '__main__':
    sys.exit(main())
