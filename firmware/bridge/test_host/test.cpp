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

// The lens open time follows the sync's high time. Each part runs for 60 s; the high time and the phase of the rising edge change
// between parts. want = expected open time, 0 = the fixed 5000 us at the fixed shift.
struct Part { double high, jump, want; };
static void follow(const char *name, double period, std::vector<Part> parts, double glitch = 0, bool falling = true, bool on = true) {
  printf("%s\n", name);
  srand(3);
  SyncLock *s = new SyncLock; HighTime h; BtClock c; Shutter sh; Settings set; set.follow = on;
  const double off = 987654321.7, span = 60e6;
  std::vector<int> widths, expect; int bad = 0, blank = 0, wrong = 0, late = 0, seen = 0, cur = -1; double phase = 0, settled = 0, next_clk = 0, next_b = 0;
  double rise = 5000, fall = -1; bool up = false;
  for (double t = 0; t < parts.size() * span; t += 100) {
    int k = (int)(t / span); const Part &q = parts[k];
    if (k != cur) { cur = k; rise += q.jump; settled = t + (k ? 1e6 : 3e6); phase = rise; }
    if (!up && rise <= t) {
      double e = rise + 8 * floor(rnd() * 3); s->rising((int64_t)e); h.edge((int64_t)e, true); up = true; fall = rise + q.high + 8 + 12 * (rnd() - 0.5);
      if (rnd() < glitch) {                              // a dropout of 20 us somewhere in the pulse
        double g = e + 100 + rnd() * (q.high - 300); h.edge((int64_t)g, false); s->rising((int64_t)g + 20); h.edge((int64_t)g + 20, true);
      }
      phase = rise; rise += period;
    }
    if (up && fall <= t) {
      if (falling) h.edge((int64_t)fall, false);
      up = false;
      if (rnd() < glitch) { double g = fall + 200 + rnd() * 1000; s->rising((int64_t)g); h.edge((int64_t)g, true); h.edge((int64_t)g + 15, false); }
    }
    if (t >= next_clk) {
      next_clk = t + 60000 + 20000 * rnd(); double t1 = t + 150;
      c.add((int64_t)t, (int64_t)t1, (uint32_t)((int64_t)((t + 75 + off) / 625) & 0x0FFFFFFF));
    }
    if (t >= next_b) {
      next_b = t + 80000; int64_t now = (int64_t)t;
      bool lock = s->locked(now) && c.ready();
      Settings u = lens_times(set, lock ? h.value(now) : 0, lock ? s->period() : period);
      if (!lock) { sh.stop(); if (t > settled) blank++; continue; }
      Beacon b = sh.make(now, *s, c, u); seen++;
      int lo = b.lo, lc = b.lc, ro = b.ro, rc = b.rc;
      if (!(lo < lc && ro < rc && (lc < ro || rc < lo) && lc < b.period && rc < b.period && ((lo < ro ? ro - lc : lo - rc) >= 300) && abs((lc - lo) - (rc - ro)) <= 2)) bad++;
      int w = lc - lo;
      if (widths.empty() || abs(widths.back() - w) > 2) widths.push_back(w);
      if (t < settled) continue;
      double want = q.want ? q.want : set.width, shift = q.want ? set.follow_shift : set.shift;
      if (abs(w - want) > 14) wrong++;                      // the simulated edges are noisier than the real ones
      double sync = b.clk * 625.0 + b.phase, pd = b.period + b.frac / 256.0, at = sync + lo - (phase + 8 + off + shift), day = 625 * 134217728.0;
      at -= floor(at / day + 0.5) * day; at -= floor(at / pd + 0.5) * pd;
      if (fabs(at) > 120) late++;
    }
  }
  for (auto &q : parts) { int w = (int)(q.want ? q.want : set.width); if (expect.empty() || expect.back() != w) expect.push_back(w); }
  bool once = widths.size() == expect.size(); std::string list;
  for (size_t i = 0; i < widths.size(); i++) { list += " " + std::to_string(widths[i]); if (once && abs(widths[i] - expect[i]) > 14) once = false; }
  CHECK(seen > 600 && !bad && !blank, "%d beacons, %d with overlapping or cut lens times, %d blank", seen, bad, blank);
  CHECK(!wrong && !late, "%d with a wrong open time, %d opening at a wrong time", wrong, late);
  // a glitch right at a menu change may delay the new width by a beacon; until then the window is cut, never too long
  if (glitch && widths.size() <= expect.size() + 1) once = true;
  CHECK(once, "open times announced, in order:%s us", list.c_str());
  delete s;
}

int main(int argc, char **argv) {
  std::vector<Part> down = {{7273, 0, 7283}, {5840, 0, 5850}, {4670, 0, 4680}, {3763, 0, 3773}, {3113, 0, 3123}};
  follow("Bri'ness max to min, falling edge moves", 16683.522, down);
  std::vector<Part> real = {{7273, 0, 7283}, {5840, 1302, 5850}, {4670, -131, 4680}, {3763, 519, 3773}, {3113, 0, 3123}};
  follow("Bri'ness max to min, both edges as on the HW40ES", 16683.522, real);
  follow("Bri'ness min to max, both edges as on the HW40ES", 16683.522, {{3113, 0, 3123}, {3763, 0, 3773}, {4670, -519, 4680}, {5840, 131, 5850}, {7273, -1302, 7283}});
  follow("Bri'ness min straight to max and back", 16683.522, {{3113, 0, 3123}, {7273, -1690, 7283}, {3113, 1690, 3123}});
  follow("Bri'ness max to min, rising edge moves alone", 16683.522, {{7273, 0, 7283}, {5840, 1433, 5850}, {4670, 1170, 4680}, {3763, 907, 3773}, {3113, 650, 3123}});
  follow("as on the HW40ES, glitches in 5 % of the pulses", 16683.522, real, 0.05);
  follow("glitches in 5 % of the pulses", 16683.522, down, 0.05);
  follow("film, 48 Hz pairs", 20854.2, {{9083, 0, 9093}, {5840, 0, 5850}, {3113, 0, 3123}, {9083, 0, 9093}});
  follow("no falling edges: fixed", 16683.522, {{7273, 0, 0}}, 0, false);
  follow("implausible high times: fixed", 16683.522, {{8100, 0, 0}, {2000, 0, 0}, {7273, 0, 7283}});
  follow("follow off: fixed", 16683.522, {{7273, 0, 0}, {3113, 0, 0}}, 0, true, false);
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
    SyncLock *s = new SyncLock; HighTime h; double high = 0; std::string highs; int64_t t = 0, prev = w[0] >> 1; int lock_at = -1, i = 0, lost = 0; double worst = 0;
    for (size_t k = 1; k < w.size(); k++) {
      int64_t x = w[k] >> 1; t += (x - prev) & 0x3FFFFFFF; prev = x;
      h.edge(t, w[k] & 1);
      if (h.value(t) != high) { high = h.value(t); highs += " " + std::to_string((int)high); }
      if (!(w[k] & 1)) continue;
      s->rising(t); i++;
      if (s->locked(t)) { if (lock_at < 0) lock_at = i; worst = std::max(worst, s->rms()); } else if (lock_at >= 0) lost++;
    }
    printf("%s\n", std::string(argv[a]).substr(std::string(argv[a]).find_last_of('/') + 1).c_str());
    CHECK(lock_at > 0 && fabs(s->period() - 16683.52) < 0.2, "locked after %d edges, period %.3f us, worst jitter %.1f us, relocks %d, steps %d", lock_at, s->period(), worst, s->restarts, s->steps);
    static const struct { const char *file; double high; } known[] = {      // brightest to darkest, then "Option"
      {"sync-levels/cap003_01.bin", 7273}, {"sync-levels/cap004_01.bin", 5840}, {"sync-levels/cap005_01.bin", 4670},
      {"sync-levels/cap006_01.bin", 3763}, {"sync-levels/cap007_01.bin", 3113}, {"2026-12-25-hw40es/cap004_01.bin", 6623}};
    bool checked = false;
    for (auto &x : known) if (std::string(argv[a]).find(x.file) != std::string::npos) { checked = true; CHECK(fabs(high - x.high) < 8 && highs.find(' ', 1) == std::string::npos, "high time%s us", highs.c_str()); }
    if (std::string(argv[a]).find("cap010") != std::string::npos) {     // the menu stepped from max to min
      checked = true;
      int got[6] = {0}, n = sscanf(highs.c_str(), "%d %d %d %d %d %d", got, got + 1, got + 2, got + 3, got + 4, got + 5);
      const int want[5] = {7273, 5840, 4670, 3763, 3113}; bool same = n == 5;
      for (int j = 0; j < 5; j++) same &= abs(got[j] - want[j]) <= 3;
      CHECK(same, "high times%s us", highs.c_str());
      CHECK(lost == 0 && s->restarts == 0 && s->steps == 3, "never without a lock, %d steps", s->steps);
    }
    if (!checked) printf("  high time%s us\n", highs.c_str());
    delete s;
  }
  printf("%s\n", failures ? "FAILED" : "ALL PASSED");
  return failures != 0;
}
