// SPDX-License-Identifier: GPL-2.0-or-later
// 2D mode: what the beacon says, and the wire on GPIO4.
#include <initializer_list>
#include <stdio.h>
#include <stdlib.h>
#include <string>
#include "ir_in.h"
#include "sleep.h"
#include "touch.h"
static int bad = 0;
static void check(bool ok, const std::string &what) { printf("  %s %s\n", ok ? "ok  " : "FAIL", what.c_str()); if (!ok) bad++; }

// The same signal goes to a 3D and a 2D bridge. Changes to 2D and back while it runs.
static void beacons(double period, double high, bool swap, bool other) {
  SyncLock *s = new SyncLock; HighTime h; BtClock c; Shutter a, b; Settings set; set.swap = swap;
  const double off = 55555555.5; double edge = 5000, next_clk = 0, next_b = 0; int seen = 0, wrong = 0, width = 0;
  for (double t = 0; t < 40e6; t += 1000) {
    while (edge + high <= t) { s->rising((int64_t)edge); h.edge((int64_t)edge, true); h.edge((int64_t)(edge + high), false); edge += period; }
    if (t >= next_clk) { next_clk = t + 71300; c.add((int64_t)t, (int64_t)t + 150, (uint32_t)((int64_t)((t + 75 + off) / 625) & 0x0FFFFFFF)); }
    if (t < next_b) continue;
    next_b = t + 80000;
    int64_t now = (int64_t)t;
    if (!s->locked(now) || !c.ready()) continue;
    Settings u = lens_times(set, h.value(now), s->period()), f = u;
    f.flat = (int)(t / 5e6) % 2; f.other = other;
    Beacon x = a.make(now, *s, c, u), y = b.make(now, *s, c, f);
    seen++; width = y.lc - y.lo;
    bool stamp = x.clk == y.clk && x.phase == y.phase && x.period == y.period && x.frac == y.frac;
    int lo = other ? x.ro : x.lo, lc = other ? x.rc : x.lc;
    bool right = f.flat ? y.lo == lo && y.lc == lc && y.ro == lo && y.rc == lc : y.lo == x.lo && y.lc == x.lc && y.ro == x.ro && y.rc == x.rc;
    if (!stamp || !right || y.lo >= y.lc || y.lc >= y.period) wrong++;
  }
  char w[160]; snprintf(w, sizeof w, "%.2f Hz, high %.0f us, swap %d, %s eye's picture: %d beacons, %d wrong, open %d us, %d grid", 1e6 / period, high, swap, other ? "other" : "one", seen, wrong, width, b.grids);
  check(seen > 400 && !wrong && b.grids == 1 && abs(width - (int)(high + 10)) < 6, w);
  delete s;
}

struct Seen { int down = 0, brief = 0, hold = 0; uint32_t held_at = 0; };
// Contact from 1000 ms for len; near both ends, and rarely in between, the wire scratches
static Seen touch(uint32_t start, uint32_t len, int scratch, int every = 1) {
  Touch t; Seen r;
  for (uint32_t i = 0; i < len + 4000; i += every) {
    bool low = i >= 1000 && i < 1000 + len;
    bool edge = (i > 1000 && i < 1000 + (uint32_t)scratch) || (i > 1000 + len - scratch && i < 1000 + len + scratch);
    if (scratch && edge) low = rand() & 1;
    if (scratch && low && len > 500 && i % 311 < 30) low = false;                     // slips off for 30 ms
    Touch::Act a = t.step(start + i, low, false);
    if (a == Touch::DOWN) r.down++;
    if (a == Touch::SHORT) r.brief++;
    if (a == Touch::HOLD) { r.hold++; r.held_at = i - 1000; }
  }
  return r;
}

int main() {
  printf("beacons in 2D mode\n");
  for (double p : {16683.5, 20854.2}) for (double h : {7273.0, 4810.0}) for (bool s : {false, true}) for (bool o : {false, true})
    beacons(p, h * p / 16683.5, s, o);
  printf("wire on GPIO4\n");
  for (uint32_t start : {0u, 0xFFFFFFFFu - 1500}) for (int scratch : {0, 30}) for (int every : {1, 7}) {
    std::string n = scratch ? ", scratching" : ", clean"; int miss = 0, slow = 0, twice = 0, mid = 0;
    for (int k = 0; k < 200; k++) {
      Seen a = touch(start, 150 + k * 6, scratch, every); if (a.down != 1 || a.brief != 1 || a.hold) miss++;      // to 1344 ms
      Seen b = touch(start, 2200 + k * 40, scratch, every); if (b.down != 1 || b.brief || b.hold != 1) twice++;
      if (b.held_at < 1990 || b.held_at > 2150) slow++;
      Seen c = touch(start, 1600 + k, scratch, every); if (c.down != 1 || c.brief || c.hold) mid++;
    }
    check(!miss, "short touch: one swap on letting go" + n);
    check(!twice && !slow, "hold: once at 2 s, no swap afterwards" + n);
    check(!mid, "1.6 to 1.8 s: nothing" + n);
  }
  { Seen a = touch(0, 25, 0); check(!a.down && !a.brief, "a contact of 25 ms is ignored"); }
  {
    Stepper t; int n = 0; for (uint32_t ms = 0; ms < 5000; ms++) n += t.step(ms, ms >= 1000 && ms < 1300, false) == Stepper::STEP;
    Stepper h; int m = 0; for (uint32_t ms = 0; ms < 5000; ms++) m += h.step(ms, ms >= 1000 && ms < 2600, false) == Stepper::STEP;
    check(n == 1 && m == 4, "GPIO25 and 32, awake: one step per touch, then one every half second");
  }
  printf("asleep\n");
  for (int len : {100, 300, 1000, 2500, 20000}) for (bool scratch : {false, true}) {       // as in main.cpp; starting Bluetooth holds the loop up
    Sleeper s; s.asleep = true; Touch t; Stepper p; int did = 0, woke = 0; int64_t slept = -1; uint32_t last = 0;
    for (uint32_t ms = 0; ms < 400000 && slept < 0; ms++) {
      bool low = ms >= 1000 && ms < 1000u + len;
      if (low && scratch && (ms < 1030 || ms % 311 < 30)) low = rand() & 1;
      Touch::Act a = t.step(ms, low, s.asleep); Stepper::Act b = p.step(ms, low, s.asleep);
      if (a != Touch::NONE || b != Stepper::NONE) { s.touch(); last = ms; }
      did += a == Touch::SHORT || a == Touch::HOLD || b == Stepper::STEP;
      Sleeper::Act x = s.step(ms, false, false);
      if (x == Sleeper::WAKE) { woke++; ms += 500; }
      if (x == Sleeper::SLEEP) slept = ms;
    }
    check(woke == 1 && !did && slept - last >= 299000 && slept - last <= 301000,
          "touched for " + std::to_string(len) + " ms" + (scratch ? ", scratching" : "") + ": wakes, nothing else, asleep again after 5 minutes");
  }
  {
    Sleeper s; s.asleep = true; Touch t; Stepper p; int swaps = 0, steps = 0;
    for (uint32_t ms = 0; ms < 6000; ms++) {
      bool low = (ms >= 1000 && ms < 1200) || (ms >= 3000 && ms < 3200);
      Touch::Act a = t.step(ms, low, s.asleep); Stepper::Act b = p.step(ms, low, s.asleep);
      if (a != Touch::NONE || b != Stepper::NONE) s.touch();
      swaps += a == Touch::SHORT; steps += b == Stepper::STEP; s.step(ms, false, false);
    }
    check(swaps == 1 && steps == 1, "the next touch works as usual");
  }
  printf("LED\n");
  for (bool flat : {true, false}) {
    int on = 0, flashes = 0, last = 0; uint32_t ms = 0;
    for (; answer(ms, flat) >= 0; ms++) { int v = answer(ms, flat); on += v; if (v && !last) flashes++; last = v; }
    check(flat ? flashes == 2 && on == 240 : flashes == 1 && on == 1000, flat ? "two quick flashes for 2D" : "one long flash for 3D");
  }
  if (bad) printf("%d FAILED\n", bad); else puts("2D mode: ALL PASSED");
  return bad != 0;
}
