// SPDX-License-Identifier: GPL-2.0-or-later
// Host test of sync_lock.h: g++ -std=c++17 -O2 -I../src test.cpp -o test && ./test [capture.bin ...]
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <algorithm>
#include <string>
#include "sync_lock.h"
#include "ir_out.h"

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

// ---------------------------------------------------------------- infrared
struct Pulse { double t, w; };
struct Code { double t; char eye; bool open; };

// Same rules as firmware/ir_capture_mpy/ir_tool.py: only the times between rising edges count, and strong light merges pulses.
static std::vector<Code> decode(const std::vector<Pulse> &p, int *rest = nullptr) {
  static const struct { int gap; char eye; bool open; } codes[] = {{220, 'L', true}, {140, 'L', false}, {380, 'R', true}, {300, 'R', false}};
  std::vector<Code> out; size_t i = 0; int left = 0;
  while (i < p.size()) {
    double gap = -1; int used = 0;
    if (i + 4 < p.size() && fabs(p[i + 1].t - p[i].t - 40) <= 9 && fabs(p[i + 2].t - p[i + 1].t - 40) <= 9 && fabs(p[i + 4].t - p[i + 3].t - 40) <= 9) { gap = p[i + 3].t - p[i + 2].t - 20; used = 5; }
    else if (i + 1 < p.size() && p[i].w >= 90 && p[i + 1].w >= 55) { gap = p[i + 1].t - p[i].t - 100; used = 2; }
    bool ok = false;
    for (auto &c : codes) if (used && fabs(c.gap - gap) <= 35) { out.push_back({p[i].t, c.eye, c.open}); i += used; ok = true; break; }
    if (!ok) { left++; i++; }
  }
  if (rest) *rest = left;
  return out;
}
static double median(std::vector<double> v) { if (v.empty()) return -1; std::nth_element(v.begin(), v.begin() + v.size() / 2, v.end()); return v[v.size() / 2]; }
struct IrTimes { double open[2], dark[2], cycle; };        // left, right; from close L to open R and from close R to open L
static IrTimes ir_times(const std::vector<Code> &c) {
  std::vector<double> o[2], d[2], cy; double lastL = -1;
  for (size_t i = 0; i < c.size(); i++) {
    if (c[i].open && c[i].eye == 'L') { if (lastL >= 0 && c[i].t - lastL < 45000) cy.push_back(c[i].t - lastL); lastL = c[i].t; }
    if (i + 1 >= c.size()) break;
    int e = c[i].eye == 'R'; double dt = c[i + 1].t - c[i].t;
    if (c[i].open && !c[i + 1].open && c[i].eye == c[i + 1].eye) o[e].push_back(dt);
    if (!c[i].open && c[i + 1].open && c[i].eye != c[i + 1].eye) d[e].push_back(dt);
  }
  return {{median(o[0]), median(o[1])}, {median(d[0]), median(d[1])}, median(cy)};
}

// Plays the timer interrupt and the RMT unit: the interrupt comes 2 to 15 us late, now and then 300 us.
struct IrBench {
  IrSender ir; std::vector<Pulse> out; double wake = 0, last_end = 0; int overlaps = 0, late = 0;
  void run(double t) {
    while (wake <= t) {
      double at = wake + 2 + 13 * rnd() + (rnd() < 0.01 ? 300 : 0);
      IrSender::Todo d = ir.due((int64_t)at);
      if (d.send) {
        double x = (double)d.start; if (x < at + 5) late++;
        if (at < last_end) overlaps++;
        for (int i = 0; i < IrFrame::PULSES; i++) {
          uint32_t v = d.send->item[i]; if (i) x += v & 0x7FFF;
          if (i && !(v & 0x7FFF)) overlaps++;              // a zero would end the list early
          if ((v & 0x8000) || !(v >> 31)) overlaps++;
          out.push_back({x, (double)(v >> 16 & 0x7FFF)}); x += v >> 16 & 0x7FFF;
        }
        if (d.send->item[IrFrame::PULSES]) overlaps++;
        last_end = x;
      }
      wake = std::max((double)d.wake, at + 20);
    }
  }
};

static bool sound(const std::vector<Pulse> &p, const std::vector<Code> &c, int rest) {    // whole codes only, in the right order, apart from each other
  bool ok = !rest && c.size() * 5 == p.size();
  for (size_t i = 0; i + 1 < c.size(); i++) {
    if (c[i + 1].t - c[i].t < 400) ok = false;
    if (c[i + 1].t - c[i].t < 12000 && (c[i].open ? c[i + 1].open || c[i].eye != c[i + 1].eye : !c[i + 1].open || c[i].eye == c[i + 1].eye)) ok = false;
  }
  for (auto &x : p) if (x.w != 20) ok = false;
  return ok;
}

// The sync as the projector sends it, through lock, high time and infrared output, for 20 s.
static std::vector<Code> ir_run(const char *name, double period, double high, bool swap, int shift, double want_open, bool follow = true, int width = 5000) {
  srand(5);
  SyncLock *s = new SyncLock; HighTime h; IrBench b; Settings set; set.swap = swap; set.follow = follow; set.width = width;
  double rise = 5000, fall = -1, plan = 0; std::vector<double> rises;
  for (double t = 0; t < 20e6; t += 50) {
    if (rise <= t) { double e = rise + 4 * rnd(); s->rising((int64_t)e); h.edge((int64_t)e, true); rises.push_back(rise + 2); fall = rise + high; rise += period; }
    if (fall >= 0 && fall <= t) { h.edge((int64_t)(fall + 4 * rnd()), false); fall = -1; }
    if (t >= plan) {
      plan = t + 40000 + 3000 * rnd(); int64_t now = (int64_t)t; IrFrame f; bool lock = s->locked(now);
      Settings u = lens_times(set, lock ? h.value(now) : 0, lock ? s->period() : 16683.5);
      if (lock) f.make(s->edge(), s->period(), u.width, shift, u.swap, s->last() + 500000);
      if (f.on || b.ir.on()) b.ir.put(f);
    }
    b.run(t);
  }
  int rest; std::vector<Code> c = decode(b.out, &rest); IrTimes m = ir_times(c);
  double worst = 0; char first = swap ? 'R' : 'L'; size_t k = 0; int opens = 0;
  for (auto &x : c) if (x.open && x.eye == first && x.t < rises.back() + shift + period / 2) {     // the last frame may run past the last edge
    while (k + 1 < rises.size() && fabs(rises[k + 1] + shift - x.t) < fabs(rises[k] + shift - x.t)) k++;
    worst = std::max(worst, fabs(rises[k] + shift - x.t)); opens++;
  }
  CHECK(sound(b.out, c, rest) && !b.overlaps && !b.late, "%s: %d codes, all whole and in order", name, (int)c.size());
  CHECK(opens > 18e6 / period - 5 && worst < 8 && !b.ir.skipped, "  %d frames, %d skipped, first eye %c opens within %.1f us of its time", opens, (int)b.ir.skipped, first, worst);
  CHECK(fabs(m.open[0] - want_open) < 8 && fabs(m.open[1] - want_open) < 8 && fabs(m.cycle - period) < 2, "  open L %.0f, R %.0f us, dark %.0f and %.0f us, cycle %.0f us", m.open[0], m.open[1], m.dark[0], m.dark[1], m.cycle);
  delete s;
  return c;
}

static void infrared() {
  puts("infrared output");
  ir_run("max", 16683.522, 7273, false, 0, 7283); ir_run("min", 16683.522, 3113, false, 0, 3123);
  ir_run("max, eyes swapped", 16683.522, 7273, true, 0, 7283);
  ir_run("shift +2000", 16683.522, 5840, false, 2000, 5850); ir_run("shift -3000", 16683.522, 5840, false, -3000, 5850);
  ir_run("shift 8000", 16683.522, 7273, true, 8000, 7283);
  ir_run("film, 48 Hz pairs", 20854.2, 9083, false, 0, 9093); ir_run("film, darkest, swapped", 20854.2, 3893, true, 0, 3903);
  ir_run("fixed 5 ms", 16683.522, 7273, false, 0, 5000, false); ir_run("fixed, set far too long", 16683.522, 7273, false, 0, 16683.522 / 2 - 640, false, 15000);
  {
    IrFrame f; bool none = !f.make(0, 16683.5, 500, 0, false, 1) && !f.on && !f.make(0, 0, 5000, 0, false, 1) && !f.make(0, NAN, 5000, 0, false, 1);
    CHECK(none, "lens time too short for the codes, or no cycle: nothing is sent");
    bool fits = true;
    for (double p : {16683.5, 20854.2, 41708.3}) for (int w = 940; w < 15000; w += 7) for (int sw = 0; sw < 2; sw++) {
      IrFrame g; if (!g.make(1000, p, w, 0, sw, 1)) { fits = false; continue; }
      double q = g.period / 65536.0, sum = 0;
      for (int i = 0; i < 20; i++) { int low = g.item[i] & 0x7FFF; if (i && low < 20) fits = false; if (i && i % 5 == 0 && low < IrFrame::PAUSE - 1) fits = false; sum += (i ? low : 0) + 20; }
      if (fabs(sum - g.length) > 0.1 || g.lead < 150 || g.length + IrFrame::PAUSE > q - g.lead) fits = false;
    }
    CHECK(fits, "every lens time from 0.94 to 15 ms: codes at least 0.1 ms apart, next frame handed over after the last one ended");
  }
  {                                                        // signal lost, back at another phase, menu changed
    srand(9); SyncLock *s = new SyncLock; HighTime h; IrBench b; Settings set; double rise = 5000, fall = -1, plan = 0; double high = 7273; int stage = 0; const double p = 16683.522;
    for (double t = 0; t < 40e6; t += 50) {
      if (stage == 0 && t > 10e6) { stage = 1; high = 5840; rise += 1302; }
      if (stage == 1 && t > 15e6) { stage = 2; high = 7273; rise -= 1302; }
      if (stage == 2 && t > 20e6) { stage = 3; rise = 26e6 + 777; fall = -1; }
      if (rise <= t) { s->rising((int64_t)rise); h.edge((int64_t)rise, true); fall = rise + high; rise += p; }
      if (fall >= 0 && fall <= t) { h.edge((int64_t)fall, false); fall = -1; }
      if (t >= plan) {
        plan = t + 40000; int64_t now = (int64_t)t; IrFrame f; bool lock = s->locked(now);
        Settings u = lens_times(set, lock ? h.value(now) : 0, lock ? s->period() : 16683.5);
        if (lock) f.make(s->edge(), s->period(), u.width, 0, u.swap, s->last() + 500000);
        if (f.on || b.ir.on()) b.ir.put(f);
      }
      b.run(t);
    }
    int rest; std::vector<Code> c = decode(b.out, &rest); double silent_from = 0, back = 1e12; int early = 0; double longest = 0;
    for (auto &x : c) { if (x.t < 5000 + 59 * p) early++; if (x.t < 24e6) silent_from = std::max(silent_from, x.t); else back = std::min(back, x.t); }
    for (size_t i = 0; i + 1 < c.size(); i++) if (c[i + 1].t < 20e6 && c[i].open) longest = std::max(longest, c[i + 1].t - c[i].t);
    CHECK(sound(b.out, c, rest) && !b.overlaps && !b.late, "menu changes and a lost signal: %d codes, all whole and in order", (int)c.size());
    CHECK(!early && silent_from < 20.55e6 && back > 26.9e6 && back < 27.3e6, "  silent until locked, %.2f s after the signal ends, back after %.2f s", silent_from / 1e6 - 20, back / 1e6 - 26);
    CHECK(longest < 12000, "  no lens left open for longer than %.0f us at a menu change", longest);
    delete s;
  }
  {                                                        // the main loop hangs
    IrBench b; IrFrame f; f.make(1000, 16683.5, 7283, 0, false, 500000); b.ir.put(f); b.run(5e6);
    CHECK(b.out.size() > 100 && b.out.back().t < 520000, "main loop stuck: last pulse after %.2f s", b.out.back().t / 1e6);
  }
}

static void against_recording(const char *path, double high) {      // the projector's own infrared at this brightness
  FILE *f = fopen(path, "rb"); if (!f) { CHECK(false, "cannot open %s", path); return; }
  std::vector<uint32_t> w(4000); w.resize(fread(w.data(), 4, 4000, f)); fclose(f);
  std::vector<Pulse> p; int64_t t = 0, prev = w[0] >> 1;
  for (size_t k = 1; k < w.size(); k++) { int64_t x = w[k] >> 1; t += (x - prev) & 0x3FFFFFFF; prev = x; if (w[k] & 1) p.push_back({(double)t, 0}); else if (!p.empty()) p.back().w = t - p.back().t; }
  IrTimes real = ir_times(decode(p));
  std::string name = std::string(path).substr(std::string(path).find_last_of('/') + 1);
  IrTimes ours = ir_times(ir_run(("as " + name).c_str(), 16683.522, high, false, 0, high + 10));
  double worst = fabs(real.cycle - ours.cycle);
  for (int i = 0; i < 2; i++) worst = std::max(worst, std::max(fabs(real.open[i] - ours.open[i]), fabs(real.dark[i] - ours.dark[i])));
  CHECK(worst < 15, "  projector: open L %.0f, R %.0f us, dark %.0f and %.0f us. Largest difference %.0f us", real.open[0], real.open[1], real.dark[0], real.dark[1], worst);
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
  infrared();
  for (int a = 1; a < argc; a++) {
    if (const char *ir = strstr(argv[a], "/ir0")) {        // infrared recordings, brightest to darkest; 2 and 3 are the same setting
      static const double highs[] = {7273, 5840, 5840, 4670, 3763, 3113};
      int n = atoi(ir + 3); if (n >= 1 && n <= 6) against_recording(argv[a], highs[n - 1]); else CHECK(false, "unknown recording %s", argv[a]);
      continue;
    }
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
