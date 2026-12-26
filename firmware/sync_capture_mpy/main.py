# SPDX-License-Identifier: GPL-2.0-or-later
# Sync capture for the VPL-HW40ES 3D SYNC port. Runs on an ESP32 with MicroPython, on its own.
#
#   RJ-45 pin 4 (EMIT_SYNC) -> 1 kOhm -> GPIO27        RJ-45 pin 7/8 (GND) -> ESP32 GND
#   Never connect RJ-45 pins 1/2 (12.9 V) to the ESP32.
#
# Starts at power-up, so any USB charger will do. Whenever the sync pin toggles it stores the time of
# up to 2000 edges in flash, then again every 10 s. Every start of the board is a new recording: run it
# once per projector setting and press EN (reset) in between. Files are cap<recording>_<number>.bin;
# sync_tool.py on the PC reads them back. LED (GPIO2, if the board has one): slow blink = no signal, on = capturing,
# 5 quick flashes = saved.
import array, os, time
import micropython
from machine import Pin

SYNC = 27
EDGES = 2000
MAX_FILES = 48
PER_START = 12
EVERY_MS = 10000


# Edge n is stored as (time in us << 1) | new level. Returns the number of edges; stops early after
# a silence of `idle` polls.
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


def capture(pin=SYNC, n=EDGES, idle=1000000):
    buf = array.array('I', bytearray(4 * n))
    got = grab(buf, n, 1 << pin, idle, time.ticks_us)
    return buf, got


def log(text):
    print(text)
    try:
        if 'log.txt' in os.listdir() and os.stat('log.txt')[6] > 20000:
            os.remove('log.txt')
        with open('log.txt', 'a') as f:
            f.write('%d ms: %s\n' % (time.ticks_ms(), text))
    except OSError:
        pass


def caps():
    return sorted(f for f in os.listdir() if f.startswith('cap') and f.endswith('.bin'))


def run():
    pin = Pin(SYNC, Pin.IN, Pin.PULL_DOWN)
    led = Pin(2, Pin.OUT)
    try:
        with open('count.txt') as f:
            rec = int(f.read()) + 1
    except (OSError, ValueError):
        rec = 1
    with open('count.txt', 'w') as f:
        f.write(str(rec))
    number = 1
    log('start of recording %d' % rec)
    probe = array.array('I', bytearray(4 * 20))
    state = None
    while True:
        # a real signal gives 20 edges well before the idle limit
        if number > PER_START:
            led.value(0)
            time.sleep_ms(1000)
            continue
        got = grab(probe, 20, 1 << SYNC, 300000, time.ticks_us)
        if got < 20:
            now = 'no signal, pin is %s' % ('high' if pin.value() else 'low')
            if now != state:
                log(now)
                state = now
            led.value(not led.value())
            time.sleep_ms(400)
            continue
        state = 'signal'
        led.value(1)
        buf, got = capture()
        name = 'cap%03d_%02d.bin' % (rec, number)
        names = caps()
        while len(names) >= MAX_FILES:
            os.remove(names.pop(0))
        with open(name, 'wb') as f:
            f.write(memoryview(buf)[:got])
        log('saved %s, %d edges' % (name, got))
        number += 1
        for _ in range(10):
            led.value(not led.value())
            time.sleep_ms(80)
        led.value(0)
        time.sleep_ms(EVERY_MS)


if __name__ == '__main__':
    run()
