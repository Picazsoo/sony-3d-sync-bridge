# SPDX-License-Identifier: GPL-2.0-or-later
"""Checks sync_tool's analysis on made-up signals: python test_analyse.py"""
import random
import struct
from sync_tool import analyse

random.seed(1)


def pack(edges):
    return b''.join(struct.pack('<I', ((int(t) & 0x3FFFFFFF) << 1) | l) for t, l in edges)


def square(period, high, n, start=(1 << 30) - 500000):     # crosses the 30-bit time wrap
    return pack([x for i in range(n) for x in ((start + i * period + random.random() * 2, 1),
                                               (start + i * period + high + random.random() * 2, 0))])


def sony(n, period=8333.33):
    out = []
    for i in range(n):
        for off, gap in ((0, 140), (3500, 380), (4166, 300), (7700, 220)):
            t = i * period + off
            for h, l in ((20, 20), (20, 20), (20, gap), (20, 20), (20, 0)):
                out += [(t, 1), (t + h, 0)]
                t += h + l
    return pack(out)


a = analyse(square(8333.33, 3640, 900))
print(a)
assert 'plain square wave' in a and 'period 8333.3' in a and 'high 43.7 %' in a
a = analyse(sony(50))      # the first token is lost with the dropped first edge
print(a)
assert '199 Sony-style tokens' in a and all(k in a for k in ('open L', 'close L', 'open R', 'close R')) and '120.00' in a
print('OK')
