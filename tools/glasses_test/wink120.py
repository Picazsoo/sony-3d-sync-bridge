"""Projector-rate glasses test: 120 left+right pairs per second (240 Hz frames, as on the HW40ES).

Cycle: left lens clear 2 s, right lens clear 2 s, normal 3D alternation 4 s. The first two prove that
the glasses follow the windows at this rate; the last is too fast to see and should look evenly dim.

    python wink120.py COM3 [total seconds, default 3600]
"""
import os
import sys

# Uses bt3dd.py from https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses (GPL-2.0-or-later). BT3DD_DIR is its
# emitter folder; by default a clone in projekty/bt3d-glasses-test, next to this repository.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get('BT3DD_DIR') or os.path.join(
    HERE, '..', '..', '..', 'bt3d-glasses-test', 'MiSTer-3D-Shutter-Glasses', 'emitter'))
import bt3dd

P, FRAC = 8333, 85          # 8333.33 us
# (period, fraction, left open, left close, right open, right close)
bt3dd.TIMING_TESTS['LEFT-clear'] = (P, FRAC, 300, 7200, 7500, 7800)
bt3dd.TIMING_TESTS['RIGHT-clear'] = (P, FRAC, 300, 600, 900, 7800)
bt3dd.TIMING_TESTS['ALTERNATE'] = bt3dd.pattern(120.0)

total = sys.argv[2] if len(sys.argv) > 2 else '3600'
sys.argv = ['bt3dd.py', 'beacon', '--dev', sys.argv[1], '--seconds', total,
            '--phases', 'LEFT-clear:2,RIGHT-clear:2,ALTERNATE:4']
sys.exit(bt3dd.main())
