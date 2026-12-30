// SPDX-License-Identifier: GPL-2.0-or-later
// Timing logic of the bridge, free of any hardware so it can be tested on a PC (see test_host/).
// All times are microseconds. "BT time" is the Bluetooth controller's native clock in microseconds; it runs from the
// same crystal as esp_timer, so the two differ only by a constant.
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

// Locks to the rising edges of the projector's sync: a line fit over the last few seconds.
class SyncLock {
 public:
  static const int N = 512;              // 8.5 s at 60 Hz
  static const int MIN_EDGES = 60;       // about 1 s before the lock counts
  static const int64_t HOLD = 500000;    // goes on for this long without an edge
  int64_t hold = HOLD;
  int reach = 1;                         // how many cycles may lie between edges while starting; more than 1 tolerates missing edges
  double longest = 45000;                // longest cycle, us
  int restarts = 0, steps = 0;           // locks lost, and jumps of the phase followed without losing it

  void reset() { n_ = head_ = 0; misses_ = same_ = 0; k_ = 0; fitted_ = false; }

  void rising(int64_t t) {
    if (n_ && t - last_ > hold) { reset(); restarts++; }   // after an interruption the phase may be new
    if (n_ == 0) { push(t, 0); return; }
    double dt = (double)(t - last_);
    if (n_ < 8) {                        // no fit yet: only accept plausible, equal spacings
      int m = n_ > 1 ? (int)fmax(1, fmin(reach, floor(dt / rough_ + 0.5))) : 1;
      if (dt < 7000 * m || dt > longest * m || (n_ > 1 && fabs(dt - m * rough_) > 300)) { reset(); push(t, 0); return; }
      rough_ = dt / m;
      push(t, k_ + m);
      if (n_ == 8) fit();
      return;
    }
    // where does this edge fall on the grid? A few pulses may be missing.
    double x = (double)(t - ref_) / period_;
    int64_t k = llround(x);
    double off = (double)(t - ref_) - ref_frac_ - (double)k * period_;
    if (fabs(off) > 60 || k + kref_ <= k_) {
      // A new brightness setting moves the edge once, by up to 1.7 ms, at the same period: four edges in a row that are off
      // by the same amount move the whole line and keep the lock.
      if (same_ && fabs(off - off0_) <= 40 && k + kref_ > klast_) { same_++; sum_ += off; } else { same_ = 1; off0_ = sum_ = off; }
      klast_ = k + kref_;
      misses_++;
      if (same_ >= 4) {
        int64_t d = llround(sum_ / same_);
        for (int j = 0; j < n_; j++) t_[j] += d;
        steps++;
      } else if (misses_ < 4) return;
      else if (fabs(off) > 300 || k + kref_ <= k_) { reset(); restarts++; push(t, 0); return; }
    }
    misses_ = same_ = 0;
    push(t, kref_ + k);
    fit();
  }

  bool locked(int64_t now) const { return fitted_ && n_ >= MIN_EDGES && rms_ < 60 && now - last_ < hold; }
  double period() const { return period_; }
  double edge() const { return (double)ref_ + ref_frac_; }   // fitted instant of a recent rising edge
  double rms() const { return rms_; }
  int count() const { return n_; }
  int64_t last() const { return last_; }

 private:
  int64_t t_[N]; int64_t i_[N];
  int n_ = 0, head_ = 0, misses_ = 0, same_ = 0;
  double off0_ = 0, sum_ = 0; int64_t klast_ = 0;
  int64_t last_ = 0, k_ = 0, ref_ = 0, kref_ = 0;
  double rough_ = 0, period_ = 0, ref_frac_ = 0, rms_ = 0;
  bool fitted_ = false;

  void push(int64_t t, int64_t k) {
    t_[head_] = t; i_[head_] = k; head_ = (head_ + 1) % N;
    if (n_ < N) n_++;
    last_ = t; k_ = k;
  }

  void fit() {
    double sx = 0, sy = 0, sxx = 0, sxy = 0;
    for (int j = 0; j < n_; j++) { sx += (double)(i_[j] - k_); sy += (double)(t_[j] - last_); }
    double mx = sx / n_, my = sy / n_;
    for (int j = 0; j < n_; j++) {
      double x = (double)(i_[j] - k_) - mx, y = (double)(t_[j] - last_) - my;
      sxx += x * x; sxy += x * y;
    }
    period_ = sxy / sxx;
    double at = my - period_ * mx;       // fitted time of edge k_, relative to last_
    double e2 = 0;
    for (int j = 0; j < n_; j++) {
      double e = (double)(t_[j] - last_) - at - period_ * (double)(i_[j] - k_);
      e2 += e * e;
    }
    rms_ = sqrt(e2 / n_);
    ref_ = last_ + (int64_t)floor(at); ref_frac_ = at - floor(at); kref_ = k_;
    fitted_ = true;
  }
};

// How long the sync stays high. The HW40ES makes that the lens open time less 10 us, following its 3D Glasses Bri'ness menu
// (docs/hw40es-3d-sync-port.md). The value only moves when four pulses in a row agree on a new one, so jitter and glitches
// change nothing. SyncLock takes four as well, so after a menu change the start and the length of the window move together.
class HighTime {
 public:
  static const int ROW = 4;
  static constexpr double SAME = 40;     // us. The menu's steps are 650 us and more, the jitter is below 10
  int64_t hold = SyncLock::HOLD;

  void reset() { n_ = 0; up_ = false; value_ = 0; }

  // every edge, with the level after it
  void edge(int64_t t, bool level) {
    if (t - last_ > hold) reset();
    last_ = t;
    if (level) { rise_ = t; up_ = true; return; }
    if (!up_) return;
    up_ = false;
    double h = (double)(t - rise_);
    if (n_ && fabs(h - first_) <= SAME) { n_++; sum_ += h; } else { n_ = 1; first_ = sum_ = h; }
    if (n_ < ROW) return;
    double m = sum_ / n_;
    n_ = 0;
    if (fabs(m - value_) > SAME) value_ = m;
  }
  double value(int64_t now) const { return now - last_ < hold ? value_ : 0; }      // 0 = not known

 private:
  int n_ = 0; bool up_ = false; double first_ = 0, sum_ = 0, value_ = 0;
  int64_t rise_ = 0, last_ = 0;
};

// Offset between esp_timer and the Bluetooth clock, from Read_Clock values (whole 625 us units on an ESP32).
// Each reading c taken between t0 and t1 proves c*625 - t1 <= offset < (c+1)*625 - t0; many readings at different
// phases narrow that to some tens of microseconds.
class BtClock {
 public:
  int conflicts = 0;
  void add(int64_t t0, int64_t t1, uint32_t clk28) {
    if (have_) units_ += (clk28 - (uint32_t)units_) & 0x07FFFFFF; else units_ = clk28;
    double lo = (double)(units_ * 625 - t1), hi = (double)((units_ + 1) * 625 - t0);
    if (!have_) { lo_ = lo; hi_ = hi; have_ = true; }
    else {
      double leak = 2e-6 * (double)(t1 - tl_);        // let old proofs age by 2 ppm
      lo_ -= leak; hi_ += leak;
      if (lo > lo_) lo_ = lo;
      if (hi < hi_) hi_ = hi;
      if (lo_ > hi_) { lo_ = lo; hi_ = hi; n_ = 0; conflicts++; }
    }
    tl_ = t1; n_++;
  }
  bool ready() const { return n_ >= 30; }
  double offset() const { return (lo_ + hi_) / 2; }
  double spread() const { return hi_ - lo_; }

 private:
  bool have_ = false; int n_ = 0;
  int64_t units_ = 0, tl_ = 0; double lo_ = 0, hi_ = 0;
};

struct Settings {
  int32_t shift = 2500;      // the first lens opens this long after the rising edge
  int32_t width = 5000;      // each lens is open for this long
  bool swap = false;         // false = left lens first after the rising edge, as the HW40ES needs
  bool flat = false;         // 2D: both lenses open together, for one eye's picture. Not kept in flash
  bool other = false;        // 2D: the other eye's picture
  bool fresh = true;         // true = start a new, centred grid after every interruption (full lens time)
  bool follow = true;        // true = open time from the sync's high time, and follow_shift instead of shift
  int32_t follow_shift = 1360;   // same for every brightness. At the brightest, the middle is where 2500 + 5000 / 2 has it
  int32_t room = 0, lead = 0;    // set by lens_times(): a new grid leaves space for a window this long that starts this much
                                 // earlier. 0 = only for the present one
};

// The settings to use now: with follow on and a plausible high time, its shift and open time go into shift and width, and room
// is not 0. Otherwise the fixed shift and width stay.
inline Settings lens_times(Settings s, double high, double period) {
  s.room = s.lead = 0;
  double scale = period / 16683.5, most = 8000 * scale;  // a film's longer cycle leaves more room
  if (most > period / 2 - 400) most = period / 2 - 400;  // both lenses are never open together
  double w = high + 10;
  if (!s.follow || high <= 0 || period > 32000 || w < 2500 || w > most) return s;
  s.shift = s.follow_shift; s.width = (int32_t)lround(w);
  s.room = (int32_t)lround(7283 * scale);                // the brightest setting
  if (s.room < s.width) s.room = s.width;
  // The menu moves the window within the brightest one: how much later it starts (docs/hw40es-3d-sync-port.md, 60 Hz). Only
  // used to place the grid so that a later change to any other setting fits as well.
  static const double start[][2] = {{6500, 0}, {5200, 1302}, {4200, 1171}, {0, 1690}};
  for (auto &x : start) if (w >= x[0] * scale) { s.lead = (int32_t)lround(x[1] * scale); break; }
  return s;
}

// The 17-byte shutter beacon of the 3D Synchronization Profile's Reference Protocol.
struct Beacon {
  uint32_t clk; uint16_t phase, lo, lc, ro, rc, period; uint8_t frac;
  void pack(uint8_t *p) const {
    memcpy(p, &clk, 4); memcpy(p + 4, &phase, 2); memcpy(p + 6, &lo, 2); memcpy(p + 8, &lc, 2);
    memcpy(p + 10, &ro, 2); memcpy(p + 12, &rc, 2); memcpy(p + 14, &period, 2); p[16] = frac;
  }
  static Beacon clear() { return Beacon{0, 0, 0xFFFF, 0, 0, 0, 0, 0}; }      // 2D: both lenses open
};

// Turns the lock into beacons.
//
// The instant's clock field counts 625 us slots, like the ESP32's Read_Clock, not the 312.5 us ticks of the profile: that is
// what the glasses' behaviour points to (2026-12-26, SSG-5100GB). In ticks, recent instants lie in the future for them and
// both lenses stay black, and with upstream's half-speed lag they run at a phase that is different for every grid.
//
// Upstream found that glasses may ignore a moved instant but follow moved lens offsets at once. So the announced instants stay on one fixed grid for as long as the period stays the same, also while the projector's signal is away, and
// everything else (tracking, tuning, a new phase after a pause) only moves the offsets, anywhere within the period.
// A window that would run past the end of the period is cut there, and the other eye's equally, to keep both as bright.
class Shutter {
 public:
  int grids = 0;             // grids started; more than one means the video mode changed
  double at = 0, open = 0;   // offset of the left window and the width in use, us

  void stop() { on_ = false; }

  // 2D: both lenses open. Keeps announcing the grid, in case the glasses go on counting.
  Beacon clear(int64_t now, const BtClock &c) {
    if (pa_ == 0) return Beacon::clear();
    Beacon b = stamp(now, c);
    b.lo = 0xFFFF; b.lc = b.ro = b.rc = 0;
    return b;
  }

  Beacon make(int64_t now, const SyncLock &s, const BtClock &c, const Settings &set) {
    double T = (double)now + c.offset();
    int div = 1;
    while (s.period() / div > 32000) div++;                  // the glasses fail above about 32.7 ms
    double p = s.period() / div;
    double w = set.width, wmax = p / 2 - 400;
    if (w > wmax) w = wmax;
    // BT time at which the left lens opens. Exchanging the eyes moves everything by half a cycle; the beacon always
    // describes the left lens in the left fields.
    bool half = set.swap != (set.flat && set.other);
    double want = s.edge() + c.offset() + set.shift + (half ? p / 2 : 0);

    if (pa_ == 0 || fabs(p - pa_) > 3.0 || (set.fresh && !on_)) {                   // first signal, or another video mode
      double room = set.room > w ? (set.room < wmax ? set.room : wmax) : w;
      pa_ = quant(p); grid_ = want - (p / 2 - room) / 2 - set.lead; grids++; on_ = false;
    }
    if (!on_) { on_ = true; t_period_ = T; }                 // a fresh lock's period is still rough: keep the known one
    if (T - t_period_ > 60e6) {                              // follow slow crystal drift
      t_period_ = T;
      if (fabs(quant(p) - pa_) > 0.001) {
        grid_ += floor((T - grid_) / pa_) * pa_;
        pa_ = quant(p);
      }
    }
    double lo = wrap(want - grid_), ro = wrap(lo + pa_ / 2);
    double end = pa_ - 100, cut = 0;                         // where the period ends for a window
    for (double a : {lo, ro})
      if (a + w > end) {
        double before = end - a, after = a + w - pa_;        // what fits at the end, or at the start of the period
        cut = w - (before > after ? before : after);
      }
    // The straddling window keeps its longer part; the other eye loses the same part.
    double head = 0, tail = 0;
    for (double a : {lo, ro})
      if (a + w > end) { if (end - a > a + w - pa_) tail = cut; else head = cut; }
    lo = wrap(lo + head); ro = wrap(ro + head);
    at = lo; open = w - head - tail;
    Beacon b = stamp(now, c);
    b.lo = (uint16_t)lround(lo); b.lc = (uint16_t)lround(lo + open);
    b.ro = (uint16_t)lround(ro); b.rc = (uint16_t)lround(ro + open);
    if (set.flat) { b.ro = b.lo; b.rc = b.lc; }
    return b;
  }

 private:
  bool on_ = false;
  double pa_ = 0, grid_ = 0, t_period_ = 0;
  static double quant(double p) { return floor(p * 256 + 0.5) / 256; }
  double wrap(double x) const { return x - floor(x / pa_) * pa_; }

  // The newest instant whose rest within its slot fits the profile's 0..312 us for the phase field.
  Beacon stamp(int64_t now, const BtClock &c) {
    double T = (double)now + c.offset(), n = floor((T - grid_) / pa_), ref = 0, slot = 0;
    for (int i = 0; i < 40; i++) {
      ref = grid_ + (n - i) * pa_; slot = floor(ref / 625);
      if (ref - slot * 625 < 312) break;
    }
    Beacon b = Beacon::clear();
    b.clk = (uint32_t)((int64_t)slot & 0x07FFFFFF);
    b.phase = (uint16_t)lround(ref - slot * 625);
    b.period = (uint16_t)floor(pa_);
    b.frac = (uint8_t)lround((pa_ - floor(pa_)) * 256);
    return b;
  }
};
