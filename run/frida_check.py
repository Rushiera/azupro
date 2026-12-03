# -*- coding: utf-8 -*-
try:
    import frida
    print("frida", frida.__version__)
except Exception as e:
    print("NO", repr(e))
