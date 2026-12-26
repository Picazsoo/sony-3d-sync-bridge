// SPDX-License-Identifier: GPL-2.0-or-later
// Host test of sync_lock.h: g++ -std=c++17 -O2 -I../src test.cpp -o test && ./test [capture.bin ...]
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <algorithm>
#include <string>
#include "sync_lock.h"

static double rnd() { return rand() / (RAND_MAX + 1.0); }
static int failures = 0;
#define CHECK(c, ...) do { bool ok_ = (c); printf("  %s ", ok_ ? "ok  " : "FAIL"); printf(__VA_ARGS__); puts(""); if (!ok_) failures++; } while (0)

// Two ways glasses might use the beacon: A = take every announced instant, B = keep the instant from the first 3D
// beacon for good, also through 2D spells, and free-run on the announced period, following only offsets and period.
struct Glasses {
  bool freerun, have = false, flat = true; double sync = 0, period = 0; Beacon b{};
  void hear(const Beacon &x, double T) {
    flat = x.lo == 0xFFFF; if (flat) return;
    double p = x.period + x.frac / 256.0, day = 625 * 134217728.0;
    double s = x.clk * 625.0 + x.phase; s += floor((T - s) / day) * day;
    if (!freerun || !have) sync = s;
    else if (p != period) sync += floor((T - sync) / period) * period;      // new period counts from now
    period = p; b = x; have = true;
  }
  double left_open(double T) const { return sync + floor((T - sync) / period) * period + b.lo; }
};

static void run(const char *name, double period, double ppm_per_hour, double hours, bool swap, int shift, bool gaps = false, bool fresh = false) {
  printf("%s\n", name);
  srand(7);
  SyncLock *s = new SyncLock; BtClock c; Shutter sh; Settings set; set.swap = swap; set.shift = shift; set.fresh = fresh;
  Glasses g[2]; g[0].freerun = false; g[1].freerun = true;
  const double off = 123456789.3;
  double edge = 5000, next_clk = 0, next_b = 0, worst[2] = {0, 0}; int seen = 0, blank = 0, ngap = 0; double next_gap = 40e6, quiet = 20e6, thin = 1e9;
  for (double t = 0; t < hours * 3.6e9; t += 1000) {
    double p = period * (1 + ppm_per_hour * 1e-6 * t / 3.6e9);
    if (gaps && t >= next_gap) {                         // signal away for 1 to 9 s, back at any phase
      edge = t + 1e6 + 8e6 * rnd(); next_gap = t + 40e6; quiet = edge + 3e6; ngap++;
    }
    while (edge <= t) { s->rising((int64_t)(edge + 8 * floor(rnd() * 3) + 3 * rnd())); edge += p; }
    if (t >= next_clk) {
      next_clk = t + 60000 + 20000 * rnd();
      double t0 = t + 1000 * rnd(), t1 = t0 + 150 + 200 * rnd() * rnd();
      double at = t0 + 0.5 * (t1 - t0);
      c.add((int64_t)t0, (int64_t)t1, (uint32_t)((int64_t)((at + off) / 625) & 0x0FFFFFFF));
    }
    if (t >= next_b) {
      next_b = t + 80000;
      Beacon b = Beacon::clear();
      if (s->locked((int64_t)t) && c.ready()) b = sh.make((int64_t)t, *s, c, set); else sh.stop();
      double T = t + off;
      for (auto &x : g) x.hear(b, T);
      if (t > quiet) {
        if (b.lo == 0xFFFF) { blank++; continue; }
        uint16_t a1 = b.lo, a2 = b.lc, b1 = b.ro, b2 = b.rc;
        thin = std::min(thin, (double)(a2 - a1));
        if (!(a1 < a2 && b1 < b2 && (a2 < b1 || b2 < a1) && a2 < b.period && b2 < b.period && b.phase <= 313 &&
              abs((a2 - a1) - (b2 - b1)) <= 2 && abs(abs(b1 - a1) - b.period / 2) <= 2)) { CHECK(false, "bad beacon order at %.0f s", t / 1e6); delete s; return; }
        // edge is the next true one; the mean of the simulated jitter is 9.5 us
        int div = 1; while (period / div > 32000) div++;
        double want = edge + 9.5 + off + shift + (swap ? p / div / 2 : 0), pd = p / div;
        for (int i = 0; i < 2; i++) {
          double e = g[i].left_open(T) - want; e -= floor(e / pd + 0.5) * pd;
          double w = b.lc - b.lo;                        // the open time must lie inside the wanted 5 ms
          worst[i] = std::max(worst[i], std::max(-e, e + w - set.width));
        }
        seen++;
      }
    }
  }
  CHECK(fabs(s->period() - period * (1 + ppm_per_hour * 1e-6 * hours)) < period * 1e-6, "period %.4f us", s->period());
  CHECK(worst[0] < 120, "lens error, glasses following every beacon: %.0f us worst", worst[0]);
  if (!fresh) CHECK(worst[1] < 120, "lens error, free-running glasses: %.0f us worst", worst[1]);
  CHECK(blank == 0 && sh.grids == (fresh ? ngap + 1 : 1), "%d of %d beacons blank when locked, %d grid", blank, seen + blank, sh.grids);
  CHECK(thin > (fresh ? 4999 : 2350), "%d interruptions, lenses open for at least %.0f of 5000 us", ngap, thin);
  CHECK(c.conflicts == 0, "Bluetooth clock +-%.0f us, no conflicts", c.spread() / 2);
  delete s;
}

int main(int argc, char **argv) {
  run("60 Hz, 1 hour", 16683.522, 0, 1, false, 1000);
  run("60 Hz, crystal drifting 5 ppm per hour, eyes swapped", 16683.522, 5, 1, true, 9000);
  run("48 Hz pairs", 20854.2, 1, 0.2, false, 16000);
  run("48 Hz pairs, interrupted every 40 s", 20854.2, 1, 1, true, 2500, true);
  run("60 Hz pairs, interrupted every 40 s", 16683.522, 1, 1, false, 2500, true);
  run("48 Hz pairs, interrupted every 40 s, new grid each time", 20854.2, 1, 1, true, 2500, true, true);
  run("24 Hz pairs (announced at double rate)", 41708.3, 0, 0.2, false, 1000);
  for (int a = 1; a < argc; a++) {
    FILE *f = fopen(argv[a], "rb"); if (!f) { CHECK(false, "cannot open %s", argv[a]); continue; }
    std::vector<uint32_t> w(4000); w.resize(fread(w.data(), 4, 4000, f)); fclose(f);
    SyncLock *s = new SyncLock; int64_t t = 0, prev = w[0] >> 1; int lock_at = -1, i = 0; double worst = 0;
    for (size_t k = 1; k < w.size(); k++) {
      int64_t x = w[k] >> 1; t += (x - prev) & 0x3FFFFFFF; prev = x;
      if (!(w[k] & 1)) continue;
      s->rising(t); i++;
      if (s->locked(t)) { if (lock_at < 0) lock_at = i; worst = std::max(worst, s->rms()); }
    }
    printf("%s\n", std::string(argv[a]).substr(std::string(argv[a]).find_last_of('/') + 1).c_str());
    CHECK(lock_at > 0 && fabs(s->period() - 16683.52) < 0.2, "locked after %d edges, period %.3f us, worst jitter %.1f us, relocks %d", lock_at, s->period(), worst, s->restarts);
    delete s;
  }
  printf("%s\n", failures ? "FAILED" : "ALL PASSED");
  return failures != 0;
}
