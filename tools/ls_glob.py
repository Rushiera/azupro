"""按通配符列目录（受控根之外也能读）：输出 大小 / 修改时间 / 路径。

用法：python ls_glob.py <dir> <pattern>
"""
import fnmatch
import os
import sys
import time


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    d = sys.argv[1]
    pat = sys.argv[2] if len(sys.argv) > 2 else "*"
    n = 0
    for name in sorted(os.listdir(d)):
        if not fnmatch.fnmatch(name.lower(), pat.lower()):
            continue
        p = os.path.join(d, name)
        try:
            st = os.stat(p)
            n += 1
            print(f"{st.st_size}\t{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime))}\t{'DIR' if os.path.isdir(p) else ''}\t{name}")
        except Exception:
            pass
    print(f"matched={n}")


if __name__ == "__main__":
    main()
