// SPDX-License-Identifier: GPL-2.0-or-later
// When to stop sending Bluetooth, so that the glasses switch themselves off instead of emptying their batteries. No hardware here.
#pragma once
#include <stdint.h>

struct Sleeper {
  enum Act { NONE, SLEEP, WAKE };
  static const int MOST = 1440;
  int minutes = 5;                      // without a signal; 0 = never
  bool asleep = false;

  void touch() { poked = true; }        // someone uses the bridge: a command, a button, the tuning page
  void now() { asked = true; }          // sleep at once, for trying it out

  // Call often. signal: locked, or carrying on through a dropout. busy: a test or Wi-Fi is running.
  Act step(uint32_t ms, bool signal, bool busy) {
    bool use = signal || busy || poked, ask = asked;
    poked = asked = false;
    if (asleep) {
      if (!use) return NONE;
      asleep = false; since = ms;
      return WAKE;
    }
    if (use) since = ms;
    if (minutes <= 0) since = ms;       // so that it also counts from zero when it is turned on later
    if (signal || busy || !(ask || (minutes > 0 && ms - since >= (uint32_t)minutes * 60000))) return NONE;
    asleep = true;
    return SLEEP;
  }

private:
  uint32_t since = 0;
  bool poked = false, asked = false;
};
