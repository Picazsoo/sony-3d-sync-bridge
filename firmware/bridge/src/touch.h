// SPDX-License-Identifier: GPL-2.0-or-later
// Pins touched to GND with a bare wire. GPIO4: a short touch, two of them, or a hold. GPIO25 and 32: steps, repeated while held. A touch that finds the
// bridge asleep only wakes it, however long it lasts. And the LED's answer. No hardware here.
#pragma once
#include <stdint.h>

class Touch {
 public:
  enum Act { NONE, DOWN, SHORT, HOLD, DOUBLE };          // DOWN = touched, SHORT = let go before 1.5 s, HOLD = 2 s reached, DOUBLE = two short ones
  static const uint32_t AGAIN = 350;                     // ms: a second touch must start this soon. A short one only counts after that
  // Call often. A wire scratches: a touch counts after 40 ms of steady contact, and gaps of less than 50 ms belong to the same one.
  // Asleep, a touch only wakes the bridge. DOUBLE counts even then. Waking up blocks the loop for a while, so that DOWN then waits until it
  // is clear that no second touch comes.
  Act step(uint32_t ms, bool low, bool asleep) {
    if (low != raw_) { raw_ = low; changed_ = ms; }
    uint32_t steady = ms - changed_;
    if (!down_) {
      if (!low || steady < 40) return NONE;
      down_ = on_ = true; held_ = late_ = false; mute_ = wait_ = asleep; touches_ = 1; from_ = changed_;
      return asleep ? NONE : DOWN;
    }
    if (low) {
      if (!on_) {
        if (steady < 40) return NONE;
        on_ = true; from_ = changed_; touches_++;
      }
      if (wait_ && ms - from_ > 600) { wait_ = false; return DOWN; }
      if (held_ || ms - from_ < 2000) return NONE;
      held_ = true;
      return mute_ ? NONE : HOLD;
    }
    if (on_) {
      if (steady < 50) return NONE;
      on_ = false;
      if (changed_ - from_ >= 1500) late_ = true;        // in between it is not clear what was meant: nothing
    }
    if (steady < AGAIN) return NONE;
    down_ = false;
    if (touches_ == 2 && !held_ && !late_) return DOUBLE;
    if (wait_) return DOWN;
    return held_ || late_ || mute_ || touches_ > 2 ? NONE : SHORT;
  }

 private:
  bool raw_ = false, down_ = false, on_ = false, held_ = false, late_ = false, mute_ = false, wait_ = false;
  int touches_ = 0;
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

// The LED's answer, ms after the change: two quick flashes = 2D on, one long flash = back to 3D, four quick flashes = the projector's own
// infrared, two long flashes = cable. -1 = over.
enum Answer { TO_3D, TO_2D, TO_INFRARED, TO_CABLE };
inline int answer(uint32_t ms, Answer a) {
  uint32_t on = a == TO_3D ? 1000 : a == TO_CABLE ? 700 : 120, off = a == TO_CABLE ? 400 : 200;
  uint32_t n = a == TO_3D ? 1 : a == TO_INFRARED ? 4 : 2;
  if (ms < 300) return 0;
  ms -= 300;
  if (ms < n * (on + off)) return ms % (on + off) < on;
  return ms < n * (on + off) + 200 ? 0 : -1;
}
