"""Slow, visible glasses test: the lenses take turns being clear and dark, a few seconds each.

The glasses cannot shutter slower than about 31 left+right pairs per second, so instead of a slow
shutter this runs them at 32 Hz and changes the windows: one lens open almost the whole time, the
other almost never, then swapped.

    python wink.py COM3 [seconds per side, default 2] [total seconds, default 3600]
"""
import os
import sys

# Uses bt3dd.py from https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses (GPL-2.0-or-later). BT3DD_DIR is its
# emitter folder; by default a clone in projekty/bt3d-glasses-test, next to this repository.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get('BT3DD_DIR') or os.path.join(
    HERE, '..', '..', '..', 'bt3d-glasses-test', 'MiSTer-3D-Shutter-Glasses', 'emitter'))
import bt3dd

PERIOD = 31250   # us, below the glasses' ~32.7 ms limit
SHORT = 500      # us the "dark" lens is still open (keeps all four offsets valid and in order)

# (period, fraction, left open, left close, right open, right close)
bt3dd.TIMING_TESTS['LEFT-clear'] = (PERIOD, 0, 600, 29400, 30000, 30000 + SHORT)
bt3dd.TIMING_TESTS['RIGHT-clear'] = (PERIOD, 0, 600, 600 + SHORT, 1700, 30500)

port = sys.argv[1]
side = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
total = sys.argv[3] if len(sys.argv) > 3 else '3600'
sys.argv = ['bt3dd.py', 'beacon', '--dev', port, '--seconds', total,
            '--phases', 'LEFT-clear:%g,RIGHT-clear:%g' % (side, side)]
sys.exit(bt3dd.main())
