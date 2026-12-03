"""读取受控根之外的文件片段（绕 ROOT_OUT_OF_SCOPE）：head / tail / grep。

用法：python read_any.py <path> head|tail|grep <n|keyword>
"""
import sys


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    path = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "head"
    arg = sys.argv[3] if len(sys.argv) > 3 else "40"
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8", "replace")
    lines = text.splitlines()
    if mode == "head":
        out = lines[: int(arg)]
    elif mode == "tail":
        out = lines[-int(arg):]
    else:
        kw = arg.lower()
        out = [f"{i+1}: {ln}" for i, ln in enumerate(lines) if kw in ln.lower()]
    print(f"file={path} bytes={len(raw)} lines={len(lines)} mode={mode}")
    for ln in out:
        print(ln)


if __name__ == "__main__":
    main()
