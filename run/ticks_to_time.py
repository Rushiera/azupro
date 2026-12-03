# -*- coding: utf-8 -*-
"""只读：.NET ticks → 本地时间。"""
import datetime
import sys

for s in sys.argv[1:]:
    t = int(s)
    print(s, datetime.datetime(1, 1, 1) + datetime.timedelta(microseconds=t // 10))
