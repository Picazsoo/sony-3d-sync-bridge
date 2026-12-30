# SPDX-License-Identifier: GPL-2.0-or-later
# Infrared grabber for Sony's 3D glasses signal. Runs on an ESP32 with MicroPython, on its own.
#
#   BPW34 cathode -> 3V3        BPW34 anode -> GPIO27, GPIO32 and 10 kOhm to GND
#   for the self-test only: GPIO26 -> 3x 470 Ohm in parallel -> SFH4550 anode, cathode -> GND
#   (check the LED with a multimeter: on ours the short leg is the anode)
#
# Light makes GPIO27 go high. GPIO32 is the same wire, measured as a voltage to help with aiming.
# Every start of the board is a new recording: one per projector setting, press EN (reset) in between.
# Files are ir<recording>_<number>.bin; ir_tool.py on the PC reads them back. LED on GPIO2:
#   short blink every second = no pulses seen        fast flicker = pulses seen, too weak: move closer
#   steady = recording                               slow even blink = finished, three captures saved
import array, os, time
import micropython
from machine import ADC, Pin

SIGNAL = 27
LEVEL = 32
EDGES = 4000
MAX_FILES = 60
PER_START = 3
PAUSE_MS = 2000
WEAK = 0.25         # V of pulses above the resting level that count as "something is there"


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


def capture(pin=SIGNAL, n=EDGES, idle=1000000):
    buf = array.array('I', bytearray(4 * n))
    got = grab(buf, n, 1 << pin, idle, time.ticks_us)
    return buf, got


def meter(ms=400):
    """(resting, highest) voltage. The pulses are lit about 2 % of the time, so a few samples hit one."""
    adc = ADC(Pin(LEVEL))
    adc.atten(ADC.ATTN_11DB)
    total = count = high = 0
    end = time.ticks_add(time.ticks_ms(), ms)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        v = adc.read()
        total += v
        count += 1
        if v > high:
            high = v
    return total / count * 3.3 / 4095, high * 3.3 / 4095


def log(text):
    print(text)
    try:
        if 'irlog.txt' in os.listdir() and os.stat('irlog.txt')[6] > 20000:
            os.remove('irlog.txt')
        with open('irlog.txt', 'a') as f:
            f.write('%d ms: %s\n' % (time.ticks_ms(), text))
    except OSError:
        pass


def files():
    return sorted(f for f in os.listdir() if f.startswith('ir') and f.endswith('.bin'))


def next_recording():
    try:
        with open('ircount.txt') as f:
            rec = int(f.read()) + 1
    except (OSError, ValueError):
        rec = 1
    with open('ircount.txt', 'w') as f:
        f.write(str(rec))
    return rec


def run():
    Pin(SIGNAL, Pin.IN)
    led = Pin(2, Pin.OUT)
    rec = None                      # numbered at the first capture, so a start without a signal costs no number
    number = 1
    probe = array.array('I', bytearray(4 * 40))
    state = None
    while number <= PER_START:
        led.value(0)
        rest, high = meter()
        got = grab(probe, 40, 1 << SIGNAL, 300000, time.ticks_us)
        if got < 40:
            weak = high - rest > WEAK
            now = 'pulses, but too weak: move closer' if weak else 'no pulses'
            if rest > 1.5:
                now = 'always high: photodiode the wrong way round, or too much light'
                weak = False
            if now != state:
                log('%s (rest %.2f V, peak %.2f V)' % (now, rest, high))
                state = now
            for _ in range(10 if weak else 1):
                led.value(1)
                time.sleep_ms(40)
                led.value(0)
                time.sleep_ms(40)
            if not weak:
                time.sleep_ms(500)
            continue
        led.value(1)
        buf, got = capture()
        if rec is None:
            rec = next_recording()
            log('recording %d' % rec)
        name = 'ir%03d_%02d.bin' % (rec, number)
        names = files()
        while len(names) >= MAX_FILES:
            os.remove(names.pop(0))
        with open(name, 'wb') as f:
            f.write(memoryview(buf)[:got])
        log('saved %s, %d edges (rest %.2f V, peak %.2f V)' % (name, got, rest, high))
        state = 'saved'
        number += 1
        time.sleep_ms(PAUSE_MS)
    log('finished recording %d' % rec)
    while True:
        led.value(not led.value())
        time.sleep_ms(1000)


if __name__ == '__main__':
    run()
