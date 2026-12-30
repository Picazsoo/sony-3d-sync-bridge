# SPDX-License-Identifier: GPL-2.0-or-later
# Measures when the projector's own infrared opens the lenses, compared with its 3D SYNC port. Runs on an ESP32 with MicroPython.
#
#   RJ-45 pin 4 (SYNC) -> 1 kOhm -> GPIO27        RJ-45 pins 7/8 -> GND
#   RJ-45 pin 3 (DET)  -> 200 Ohm -> GPIO4        instead of GND (GPIO33 is switched alike and works as well)
#   BPW34 cathode -> 3V3        BPW34 anode -> GPIO25 and 10 kOhm to GND
#   Never connect RJ-45 pins 1/2 (12.9 V) to the ESP32.
#
# The projector sends its 3D signal either to the port (DET low) or to its built-in infrared (DET open), never to both. This
# switches DET back and forth and stores both signals with times from one clock. The DET pin is only ever pulled low or let go.
# One recording per start: press EN (reset) for the next. offset_tool.py on the PC reads them back. LED on GPIO2:
#   slow blink (about 1 per s) = no 3D signal on the cable       fast flicker = no infrared: aim the photodiode
#   steady = recording, about a minute and a half                even blink, 1 s on and 1 s off = finished
import array, os, time
import micropython
from machine import Pin

SYNC = 27
LIGHT = 25
ROUNDS = 8
SYNC_EDGES = 400            # 3 to 4 s
LIGHT_EDGES = 4000          # about 2 s
SETTLE_MS = 1500            # after each switch, not recorded
ROOM = 250000               # bytes one recording needs at most

det = [Pin(4, Pin.OPEN_DRAIN, value=0), Pin(33, Pin.OPEN_DRAIN, value=0)]
led = Pin(2, Pin.OUT)


def cable(on):
    for p in det:
        p.value(0 if on else 1)         # open drain: 1 lets go, it never drives high


# Edge n is stored as (time in us << 1) | new level. Returns the number of edges; stops early after
# a silence of `idle` polls. Same routine as in sync_capture_mpy.
@micropython.viper
def grab(buf: ptr32, n: int, mask: int, idle: int, tick) -> int:
    gpio = ptr32(0x3FF4403C)            # GPIO_IN_REG (GPIO0-31)
    last = gpio[0] & mask
    i = 0
    while i < n:
        k = 0
        while (gpio[0] & mask) == last:
            k += 1
            if k > idle:
                return i
        t = int(tick())
        last = last ^ mask
        buf[i] = (t << 1) | (1 if last else 0)
        i += 1
    return i


def log(text):
    print(text)
    try:
        if 'offlog.txt' in os.listdir() and os.stat('offlog.txt')[6] > 20000:
            os.remove('offlog.txt')
        with open('offlog.txt', 'a') as f:
            f.write('%d ms: %s\n' % (time.ticks_ms(), text))
    except OSError:
        pass


def blink(on, off):
    led.value(1)
    time.sleep_ms(on)
    led.value(0)
    time.sleep_ms(off)


def wait_for(pin, edges, idle, blinking, text):
    """Blocks until the pin shows a signal; blinks meanwhile."""
    probe = array.array('I', bytearray(4 * edges))
    told = False
    while grab(probe, edges, 1 << pin, idle, time.ticks_us) < edges:
        if not told:
            log(text)
            told = True
        blinking()


def next_recording():
    recs = [int(f[3:6]) for f in os.listdir() if f.startswith('off') and f.endswith('.bin')]
    return max(recs) + 1 if recs else 1


def record(buf):
    rec = next_recording()
    log('recording %d' % rec)
    for n in range(2 * ROUNDS + 1):
        sync = n % 2 == 0
        cable(sync)
        time.sleep_ms(SETTLE_MS)
        want = SYNC_EDGES if sync else LIGHT_EDGES
        got = grab(buf, want, 1 << (SYNC if sync else LIGHT), 1000000, time.ticks_us)
        with open('off%03d_%02d%s.bin' % (rec, n + 1, 's' if sync else 'i'), 'wb') as f:
            f.write(memoryview(buf)[:got])
        if got < want:
            log('recording %d broken off: %s stopped in part %d' % (rec, 'cable signal' if sync else 'infrared', n + 1))
            return False
    log('finished recording %d' % rec)
    return True


def run():
    Pin(SYNC, Pin.IN, Pin.PULL_DOWN)
    Pin(LIGHT, Pin.IN)
    buf = array.array('I', bytearray(4 * LIGHT_EDGES))
    s = os.statvfs('/')
    if s[0] * s[3] < ROOM:
        log('flash is full: copy the recordings to the PC and clear them')
        while True:
            blink(60, 60)
            blink(60, 1500)
    done = False
    while not done:
        cable(True)
        time.sleep_ms(300)
        wait_for(SYNC, 20, 300000, lambda: blink(100, 700), 'no signal on the cable')
        cable(False)
        time.sleep_ms(SETTLE_MS)
        wait_for(LIGHT, 400, 100000, lambda: [blink(40, 40) for _ in range(5)], 'no infrared')
        led.value(1)
        done = record(buf)
    cable(True)
    while True:
        blink(1000, 1000)


if __name__ == '__main__':
    run()
