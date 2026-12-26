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
  int restarts = 0;

  void reset() { n_ = head_ = 0; misses_ = 0; k_ = 0; fitted_ = false; }

  void rising(int64_t t) {
    if (n_ == 0) { push(t, 0); return; }
    double dt = (double)(t - last_);
    if (n_ < 8) {                        // no fit yet: only accept plausible, equal spacings
      if (dt < 7000 || dt > 45000 || (n_ > 1 && fabs(dt - rough_) > 300)) { reset(); push(t, 0); return; }
      rough_ = dt;
      push(t, k_ + 1);
      if (n_ == 8) fit();
      return;
    }
    // where does this edge fall on the grid? A few pulses may be missing.
    double x = (double)(t - ref_) / period_;
    int64_t k = llround(x);
    if (fabs(x - (double)k) * period_ > 300 || k + kref_ <= k_) {
      if (++misses_ >= 4) { reset(); restarts++; push(t, 0); }
      return;
    }
    misses_ = 0;
    push(t, kref_ + k);
    fit();
  }

  bool locked(int64_t now) const { return fitted_ && n_ >= MIN_EDGES && rms_ < 60 && now - last_ < 500000; }
  double period() const { return period_; }
  double edge() const { return (double)ref_ + ref_frac_; }   // fitted instant of a recent rising edge
  double rms() const { return rms_; }
  int count() const { return n_; }
  int64_t last() const { return last_; }

 private:
  int64_t t_[N]; int64_t i_[N];
  int n_ = 0, head_ = 0, misses_ = 0;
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

// Offset between esp_timer and the Bluetooth clock, from Read_Clock values (whole 625 us units on an ESP32).
// Each reading c taken between t0 and t1 proves c*625 - t1 <= offset < (c+1)*625 - t0; many readings at different
// phases narrow that to some tens of microseconds.
class BtClock {
 public:
  int conflicts = 0;
  void add(int64_t t0, int64_t t1, uint32_t clk28) {
    if (have_) units_ += (clk28 - (uint32_t)units_) & 0x0FFFFFFF; else units_ = clk28;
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
  bool swap = true;          // true = right lens first after the rising edge, not yet confirmed on the HW40ES
  double lag_max = 0;        // us, 0 = no limit: how far the announced instant may fall behind real time (see Shutter)
};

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
// Upstream found that glasses may ignore a moved sync instant but follow moved lens offsets at once. So the announced
// instants stay on a fixed grid of exactly the announced period, and tracking and user tuning only move the offsets.
// When the windows no longer fit inside the period, a new grid starts after a short spell of 2D beacons.
// The announced instant also falls behind real time by whole periods, at half speed: upstream needed that for the right lens.
class Shutter {
 public:
  int regrids = 0;
  double lag = 0;            // age of the last announced instant, us
  double error = 0;          // how far the windows sit from the centre of their room

  void stop() { on_ = false; }
  bool active() const { return on_; }

  Beacon make(int64_t now, const SyncLock &s, const BtClock &c, const Settings &set) {
    double T = (double)now + c.offset();
    int div = 1;
    while (s.period() / div > 32000) div++;                  // the glasses fail above about 32.7 ms
    double p = s.period() / div;
    double w = set.width, wmax = p / 2 - 400;
    if (w > wmax) w = wmax;
    double room = (p / 2 - w) / 2;                           // offsets of the left window: room +- (room - 100)
    // BT time at which the left lens opens. Exchanging the eyes moves everything by half a cycle, so the beacon always
    // lists the left lens first: the first attempt, a beacon with the right lens first, did not change what was seen.
    double want = s.edge() + c.offset() + set.shift + (set.swap ? p / 2 : 0);

    if (on_ && fabs(p - pa_) > 3.0) on_ = false;             // another video mode
    if (!on_) {
      if (T < hold_) return Beacon::clear();
      pa_ = quant(p); grid_ = want - room; on_ = true; t_period_ = T;
    }
    if (T - t_period_ > 60e6) {                              // follow slow crystal drift
      t_period_ = T;
      if (fabs(quant(p) - pa_) > 0.001) {
        grid_ += floor((T - grid_) / pa_) * pa_;
        pa_ = quant(p);
      }
    }
    double lo = want - grid_;
    lo -= floor((lo - room) / pa_ + 0.5) * pa_;              // nearest to the centre
    error = lo - room;
    if (fabs(error) > room - 100) {
      on_ = false; hold_ = T + 1.5e6; regrids++;
      return Beacon::clear();
    }
    double behind = 0.5 * (double)now;
    if (set.lag_max > 0) behind = fmod(behind, set.lag_max);
    double n = floor((T - grid_) / pa_) - floor(behind / pa_);
    double ref = grid_ + n * pa_;
    lag = T - ref;
    double ticks = floor(ref / 312.5);
    Beacon b;
    b.clk = (uint32_t)((int64_t)ticks & 0x0FFFFFFF);
    b.phase = (uint16_t)lround(ref - ticks * 312.5);
    uint16_t l1 = (uint16_t)lround(lo), l2 = (uint16_t)lround(lo + w);
    uint16_t r1 = (uint16_t)lround(lo + pa_ / 2), r2 = (uint16_t)lround(lo + pa_ / 2 + w);
    b.lo = l1; b.lc = l2; b.ro = r1; b.rc = r2;
    b.period = (uint16_t)floor(pa_);
    b.frac = (uint8_t)lround((pa_ - floor(pa_)) * 256);
    return b;
  }

 private:
  bool on_ = false;
  double pa_ = 0, grid_ = 0, hold_ = 0, t_period_ = 0;
  static double quant(double p) { return floor(p * 256 + 0.5) / 256; }
};
