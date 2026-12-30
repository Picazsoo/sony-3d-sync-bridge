// SPDX-License-Identifier: GPL-2.0-or-later
#include <initializer_list>
#include <stdio.h>
#include "sleep.h"
#include "ir_in.h"
static int bad = 0;
static void check(bool ok, const char *what) { printf("  %s %s\n", ok ? "ok  " : "FAIL", what); if (!ok) bad++; }
typedef Sleeper S;
static const uint32_t MIN = 60000;

// Runs for a while in 10 ms steps; returns when the first thing happened (ms after the start), or -1
static int64_t run(S &s, uint32_t &ms, uint32_t span, bool signal, bool busy, S::Act want) {
  for (uint32_t t = 0; t < span; t += 10, ms += 10) {
    S::Act a = s.step(ms, signal, busy);
    if (a == want) { ms += 10; return t; }
    if (a != S::NONE) return -2;
  }
  return -1;
}

int main() {
  for (uint32_t start : {0u, 0xFFFFFFFFu - 2 * MIN}) {   // also across the overflow of millis() after 49.7 days
    printf("sleep, starting at %u ms\n", start);
    uint32_t ms = start; S s;
    if (start) s.step(ms, true, false);
    check(run(s, ms, 5 * MIN - 1000, false, false, S::SLEEP) == -1, "awake for almost 5 minutes without a signal");
    check(run(s, ms, 2000, false, false, S::SLEEP) >= 0 && s.asleep, "asleep after 5 minutes");
    check(run(s, ms, 200 * MIN, false, false, S::WAKE) == -1 && s.asleep, "stays asleep, once only");
    check(s.step(ms, true, false) == S::WAKE && !s.asleep, "a signal wakes it at once");
    check(run(s, ms, 180 * MIN, true, false, S::SLEEP) == -1, "awake through a three-hour film");
    check(run(s, ms, 4 * MIN, false, false, S::SLEEP) == -1, "awake through 4 minutes of menus");
    check(run(s, ms, 1000, true, false, S::SLEEP) == -1 && run(s, ms, 4 * MIN, false, false, S::SLEEP) == -1, "3D in between starts the count again");
    s.touch(); s.step(ms, false, false);
    check(run(s, ms, 4 * MIN, false, false, S::SLEEP) == -1, "a button or command starts the count again");
    check(run(s, ms, 60 * MIN, false, true, S::SLEEP) == -1, "awake during a test or with Wi-Fi");
    int64_t t = run(s, ms, 6 * MIN, false, false, S::SLEEP);
    check(t >= 5 * MIN - 20 && t <= 5 * MIN + 20, "5 minutes after the end of the test asleep");
    s.touch(); check(s.step(ms, false, false) == S::WAKE, "a button or command wakes it");
    s.now(); check(s.step(ms, true, false) == S::NONE && s.step(ms + 10, false, false) == S::NONE, "\"sleep now\" does nothing while locked, nor later");
    s.now(); check(s.step(ms, false, true) == S::NONE, "\"sleep now\" does nothing during a test");
    s.touch(); s.now(); check(s.step(ms, false, false) == S::SLEEP, "\"sleep now\" sleeps, though it is a command itself");
    check(s.step(ms, false, true) == S::WAKE, "a test wakes it");
    s.minutes = 0; check(run(s, ms, 3000 * MIN, false, false, S::SLEEP) == -1, "sleep 0: never");
    s.minutes = 1; check(run(s, ms, MIN - 1000, false, false, S::SLEEP) == -1 && run(s, ms, 2000, false, false, S::SLEEP) >= 0, "sleep 1, set much later, counts from then");
  }
  printf("with the real inputs\n");
  {
    Inputs in; S s; s.minutes = 1; s.asleep = true;      // asleep, the cable starts at 60 Hz: how long until it wakes?
    double p = 16683.5; int64_t start = 1000000, woke = -1;
    for (int64_t us = start; us < start + 5000000 && woke < 0; us += 1000) {
      for (int64_t k = (int64_t)((us - 1000 - start) / p) - 1; k * p + start < us; k++)
        for (int up = 1; up >= 0; up--) { int64_t e = start + (int64_t)(k * p) + (up ? 0 : 7273); if (k >= 0 && e >= us - 1000 && e < us) in.edge(e, up); }
      in.step(us, false);
      if (s.step(us / 1000, in.locked(us), false) == S::WAKE) woke = us - start;
    }
    printf("  cable: awake %.0f ms after the first edge\n", woke / 1e3);
    check(woke > 0 && woke < 2000000, "the cable's signal wakes it within 2 s");
  }
  if (bad) printf("%d FAILED\n", bad); else puts("sleep: ALL PASSED");
  return bad != 0;
}
