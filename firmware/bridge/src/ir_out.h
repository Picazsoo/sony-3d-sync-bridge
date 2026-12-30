// SPDX-License-Identifier: GPL-2.0-or-later
// Sony's infrared codes for the 3D glasses, free of any hardware so it can be tested on a PC (see test_host/). docs/protocols.md
// has the codes and the recordings they come from. All times are microseconds of esp_timer.
//
// One cycle of the projector is one frame of four codes, sent by the ESP32's RMT unit from a single list of pulses, so everything
// within a frame is timed by hardware. A frame starts with a CLOSE code and ends with the next OPEN code of the same eye: between
// frames that lens is open and nothing is sent for milliseconds. The interrupt that starts the next frame may come at any time in
// that pause: the first entry of the list is the remaining wait, so a late interrupt moves nothing.
#pragma once
#include <math.h>
#include <stdint.h>

struct IrFrame {
  static const int PULSES = 20, PULSE = 20;        // four codes of five pulses of 20 us
  static const int LONGEST = 540, PAUSE = 100;     // the longest code, and the least dark time wanted between two codes
  bool on = false;
  int64_t start = 0, until = 0;                    // start of one frame in 1/65536 us; no new frame after `until`
  int64_t period = 0;                              // in 1/65536 us
  int32_t lead = 0, length = 0;                    // how long before its start a frame is handed over; first pulse to last
  uint32_t item[PULSES + 1] = {0};                 // RMT entries: low for .., then high for 20 us. 0 ends the list

  static uint32_t entry(int32_t low) { return (uint32_t)low | (uint32_t)PULSE << 16 | 1u << 31; }

  // The first eye opens `shift` after the rising edge and is open for `width`, the other one half a cycle later. The first eye is
  // the left one, or with swap the right one, as in the Bluetooth beacon. Returns false, with the frame off, if the codes would
  // not fit between each other.
  bool make(double edge, double cycle, double width, double shift, bool swap, int64_t valid_until) {
    on = false;
    int div = 1;
    while (cycle / div > 32000) div++;             // as the Bluetooth beacon does
    double p = cycle / div, half = p / 2;
    if (!(p > 7000)) return false;
    double most = half - LONGEST - PAUSE;          // a close code must end before the other eye's open code
    if (width > most) width = most;
    if (width < LONGEST + 4 * PAUSE) return false; // an open code must end, and the next frame be handed over, before the close
    // command gaps: open L 220, close L 140, open R 380, close R 300
    const int open1 = swap ? 380 : 220, close1 = swap ? 300 : 140, open2 = swap ? 220 : 380, close2 = swap ? 140 : 300;
    const double at[4] = {0, half - width, half, p - width};     // from the first close code
    const int gap[4] = {close1, open2, close2, open1};
    int n = 0; int32_t end = 0;                    // end of the pulse before
    for (int c = 0; c < 4; c++) {
      int32_t t = (int32_t)lround(at[c]);
      for (int i = 0; i < 5; i++) {
        if (i) t += PULSE + (i == 3 ? gap[c] : PULSE);
        item[n++] = entry(t - end);
        end = t + PULSE;
      }
    }
    item[n] = 0;
    length = end;
    lead = (int32_t)((width - LONGEST) / 2);
    if (lead > 2000) lead = 2000;
    start = (int64_t)llround((edge + shift + width) * 65536.0);
    period = (int64_t)llround(p * 65536.0);
    until = valid_until;
    on = true;
    return true;
  }
};

// Decides in the timer interrupt when to send. put() is for the main loop on the same core: it fills the copy that is not in use
// and then switches, so the interrupt never sees half a frame.
class IrSender {
 public:
  static const int IDLE = 5000, LATE = 30;         // look again after this long; least time left before a frame's start
  volatile uint32_t frames = 0, skipped = 0;

  void put(const IrFrame &f) { int i = 1 - now_; frame_[i] = f; now_ = i; }
  void off() { IrFrame f; put(f); }
  bool on() const { return frame_[now_].on; }

  struct Todo { const IrFrame *send; int64_t start, wake; };     // send this frame at `start` or nothing; call again at `wake`

  // Always inlined: the interrupt also runs while flash is written, when only code in RAM can be executed.
  __attribute__((always_inline)) inline Todo due(int64_t now) {
    const IrFrame &f = frame_[now_];
    if (!f.on || now > f.until) { last_ = 0; return {nullptr, 0, now + IDLE}; }
    if (now < busy_) return {nullptr, 0, busy_ + 20};
    int64_t s = f.start, soon = (now + LATE) << 16;
    int guard = 0;
    while (s - f.period >= soon && guard++ < 200) s -= f.period;
    while (s < soon && guard++ < 200) s += f.period;
    if (guard >= 200) return {nullptr, 0, now + IDLE};
    int64_t at = s >> 16, cycle = f.period >> 16;
    if (at - now > f.lead + 200) return {nullptr, 0, at - f.lead};
    if (last_ && at - last_ > cycle + cycle / 2) skipped = skipped + 1;
    last_ = at; busy_ = at + f.length + IrFrame::PAUSE;
    frames = frames + 1;
    return {&f, at, at + cycle - f.lead};
  }

 private:
  IrFrame frame_[2];
  volatile int now_ = 0;
  int64_t busy_ = 0, last_ = 0;
};
