// SPDX-License-Identifier: GPL-2.0-or-later
// Pins touched to GND with a bare wire. GPIO4: a short touch or a hold. GPIO25 and 32: steps, repeated while held. A touch that finds the
// bridge asleep only wakes it, however long it lasts. And the LED's answer. No hardware here.
#pragma once
#include <stdint.h>

class Touch {
 public:
  enum Act { NONE, DOWN, SHORT, HOLD };                  // DOWN = touched, SHORT = let go before 1.5 s, HOLD = 2 s reached
  // Call often. A wire scratches: a touch counts after 40 ms of steady contact, letting go after 150 ms without any.
  Act step(uint32_t ms, bool low, bool asleep) {
    if (low != raw_) { raw_ = low; changed_ = ms; }
    if (!down_) {
      if (!low || ms - changed_ < 40) return NONE;
      down_ = true; held_ = false; mute_ = asleep; from_ = changed_;
      return DOWN;
    }
    if (low) {
      if (held_ || ms - from_ < 2000) return NONE;
      held_ = true;
      return mute_ ? NONE : HOLD;
    }
    if (ms - changed_ < 150) return NONE;
    down_ = false;
    return !mute_ && !held_ && changed_ - from_ < 1500 ? SHORT : NONE;     // in between it is not clear what was meant: nothing
  }

 private:
  bool raw_ = false, down_ = false, held_ = false, mute_ = false;
  uint32_t changed_ = 0, from_ = 0;
};

class Stepper {
 public:
  enum Act { NONE, DOWN, STEP };                         // DOWN = it only woke the bridge
  Act step(uint32_t ms, bool low, bool asleep) {
    if (low != raw_) { raw_ = low; changed_ = ms; }
    if (!low) { if (ms - changed_ >= 150) down_ = false; return NONE; }
    if (ms - changed_ < 40) return NONE;
    if (!down_) {
      down_ = true; mute_ = asleep; last_ = ms;
      return mute_ ? DOWN : STEP;
    }
    if (mute_ || ms - last_ < 500) return NONE;
    last_ = ms;
    return STEP;
  }

 private:
  bool raw_ = false, down_ = false, mute_ = false;
  uint32_t changed_ = 0, last_ = 0;
};

// The LED's answer, ms after the change: two quick flashes = 2D on, one long flash = back to 3D. -1 = over.
inline int answer(uint32_t ms, bool flat) {
  if (flat) return ms < 300 ? 0 : ms < 420 ? 1 : ms < 620 ? 0 : ms < 740 ? 1 : ms < 1100 ? 0 : -1;
  return ms < 300 ? 0 : ms < 1300 ? 1 : ms < 1600 ? 0 : -1;
}
