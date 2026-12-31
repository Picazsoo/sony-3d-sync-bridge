// SPDX-License-Identifier: GPL-2.0-or-later
// The projector's own infrared as a source of sync, free of any hardware so it can be tested on a PC (see test_host/).
//
// Each code is five pulses of 20 us; the gap after the third says which one it is (docs/protocols.md). OPEN L comes 12 to 15 us after
// the 3D SYNC port would go high and CLOSE L 23 to 26 us after it would go low (docs/hw40es-3d-sync-port.md), so the two become the
// edges the port would have shown. SyncLock and HighTime then work as with the cable, and shift and swap mean the same.
#pragma once
#include <math.h>
#include <stdint.h>
#include "sync_lock.h"

struct IrToken { int64_t t; char eye; bool open; };        // t = first rising edge

// One stretch of light pulses, as the receiver hands it over after 450 us without a change.
struct IrLight {
  static const int MAX = 24, QUIET = 450;                  // pulses kept; more than four codes at once are not from the projector
  static const int CLEAR = 250;                            // us without a new pulse before and after a code. The nearest codes are 600 apart
  int64_t rise[MAX]; int32_t width[MAX]; int n = 0; bool over = false;
  void clear() { n = 0; over = false; }
  void add(int64_t t, int32_t w) { if (n < MAX) { rise[n] = t; width[n++] = w; } else over = true; }

  // Strong light stretches the pulses until neighbours run together. So each place of the code must either have a rising edge or
  // still be lit from the pulse before, and there must be no other edges. Returns the number of codes; bad counts unread pulses.
  int tokens(IrToken *out, int most, int *bad) const {
    int found = 0, i = 0;
    if (over) { *bad += n; return 0; }
    while (i < n) {
      IrToken k; int used = one(i, k);
      if (used && found < most) { out[found++] = k; i += used; } else { (*bad)++; i++; }
    }
    return found;
  }

 private:
  static const int EDGE = 9;                               // us, for the 40 us steps
  // `places` pulses 40 us apart from pulse i on. Returns how many recorded pulses they are, 0 = not that.
  int group(int i, int places) const {
    int64_t t0 = rise[i]; int k = i;
    for (int p = 1; p < places; p++) {
      int64_t want = t0 + 40 * p;
      if (k + 1 < n && llabs(rise[k + 1] - want) <= EDGE) k++;
      else if (rise[k] + width[k] < want + 12) return 0;   // dark where a pulse should be
    }
    return k - i + 1;
  }
  int one(int i, IrToken &k) const {
    if (i && rise[i] - rise[i - 1] < CLEAR) return 0;
    int a = group(i, 3); if (!a || i + a >= n) return 0;
    int j = i + a, b = group(j, 2); if (!b) return 0;
    if (j + b < n && rise[j + b] - rise[j + b - 1] < CLEAR) return 0;
    int end = (int)(rise[i + a - 1] + width[i + a - 1] - rise[i]), last = (int)(rise[j + b - 1] + width[j + b - 1] - rise[j]);
    if (end < 85 || end > 230 || last < 45 || last > 230) return 0;
    int gap = (int)(rise[j] - rise[i]) - 100;
    static const struct { int gap; char eye; bool open; } codes[] = {{140, 'L', false}, {220, 'L', true}, {300, 'R', false}, {380, 'R', true}};
    for (auto &c : codes) if (abs(gap - c.gap) <= 35) { k = {rise[i], c.eye, c.open}; return a + b; }
    return 0;
  }
};

struct Input { SyncLock lock; HighTime high; void reset() { lock.reset(); high.reset(); } };

// Codes -> lock, and the share of codes that arrive.
class IrInput : public Input {
 public:
  static const int OPEN = 13, CLOSE = 24;                  // us from the port's edges to the codes
  static const int64_t CARRY = 5000000;                    // go on this long without light
  uint32_t codes = 0, bad = 0;

  // 32 ms is less than two cycles, so that lost codes cannot pass for a cycle of twice the length
  IrInput() { lock.hold = high.hold = CARRY; lock.reach = 8; lock.longest = 32000; }
  void reset() { Input::reset(); from_ = 0; share_ = -1; rate_ = 0; }

  void light(const IrLight &l) {
    IrToken k[4]; int unread = 0, m = l.tokens(k, 4, &unread);
    bad += unread;
    for (int i = 0; i < m; i++) {
      codes++;
      if (k[i].eye != 'L') continue;                       // the right eye's codes only count for the share
      if (k[i].open) lock.rising(k[i].t - OPEN);
      high.edge(k[i].t - (k[i].open ? OPEN : CLOSE), k[i].open);
    }
  }

  // Call often. Every two seconds: how many of the four codes per cycle came, in percent, and codes per second.
  void tick(int64_t now) {
    if (!from_) { from_ = now; codes0_ = codes; return; }
    if (now - from_ < 2000000) return;
    double got = codes - codes0_;
    rate_ = (int)lround(got * 1e6 / (now - from_));
    share_ = lock.locked(now) ? (int)lround(100 * got * lock.period() / (4.0 * (now - from_))) : -1;
    if (share_ > 100) share_ = 100;
    from_ = now; codes0_ = codes;
  }
  int share() const { return share_; }                     // -1 = not known without a lock
  int rate() const { return rate_; }

 private:
  int64_t from_ = 0; uint32_t codes0_ = 0; int share_ = -1, rate_ = 0;
};

// Cable or infrared. The projector sends its infrared only while the cable is unplugged, so auto takes the cable whenever it carries
// a real sync. Whichever was in use goes on by itself until the other has locked, so changing over in the middle of a film shows no gap.
class Source {
 public:
  enum Mode { AUTO, CABLE, IR };
  static const int64_t LIVE = 200000;                      // an input without an edge for this long is not live
  Mode mode = AUTO;
  bool ir = false;                                         // what is in use

  // An unplugged cable is an aerial: pulses that reach GPIO27 from elsewhere must not pass as sync. The port is high for 3.1 to
  // 9.1 ms and always for less than half the cycle.
  static bool real_sync(const Input &c, int64_t now) {
    double h = c.high.value(now);
    return c.lock.locked(now) && h > 2000 && h < 0.47 * c.lock.period();
  }

  // Every edge of the cable, before it goes to the lock.
  static void cable_edge(Input &c, int64_t t, bool level) {
    if (level) c.lock.rising(t);
    c.high.edge(t, level);
    c.lock.hold = c.high.hold = SyncLock::HOLD;
  }

  // Codes arrive although the cable is silent: it was unplugged. Let its rhythm go on until the infrared has locked.
  static void light_seen(Input &c, int64_t now) {
    if (c.lock.locked(now) && now - c.lock.last() > LIVE) c.lock.hold = c.high.hold = 2500000;
  }

  // Returns true if the input changed.
  bool pick(const Input &c, const Input &r, int64_t now) {
    bool was = ir;
    if (mode != AUTO) ir = mode == IR;
    else {
      bool cable = real_sync(c, now), light = r.lock.locked(now);
      if (cable && now - c.lock.last() < LIVE) ir = false;
      else if (light && (now - r.lock.last() < LIVE || !cable)) ir = true;
      else if (cable) ir = false;
    }
    return ir != was;
  }
};

// Both inputs and the choice between them, as the main loop uses them.
class Inputs {
 public:
  Input cable; IrInput light; Source source;
  bool loop = false;                                       // the bridge listens to its own codes, for a test
  bool released = false;                                   // the bridge has let go of the plug's DET pin: no sync should come by cable
  bool fitted = false;                                     // a photodiode has heard codes at some time; without one all stays as with the cable alone
  static const int64_t OURS = 40000;                       // light this soon after our own codes may be ours

  Input &in() { return source.ir ? (Input &)light : cable; }
  // Is there timing to pass on? With a photodiode, or after letting go of DET, the cable may be hanging loose, so its signal has to look like a sync.
  bool locked(int64_t now) {
    return in().lock.locked(now) && (source.ir || test_ || (!fitted && !released) || source.mode == Source::CABLE || Source::real_sync(cable, now));
  }
  void edge(int64_t t, bool level) { Source::cable_edge(cable, t, level); }

  // How long our own infrared output may go on, going by the cable's last edge. With auto and a photodiode, or after letting go of
  // DET, silence means that the projector may be using its own infrared: stop soon, so that the photodiode hears the projector and not us.
  int64_t send_until(int64_t now, bool test_signal) {
    if (source.ir || !locked(now)) return 0;
    return (now < cable.lock.last() ? now : cable.lock.last()) + (((fitted && source.mode == Source::AUTO) || released) && !test_signal ? Source::LIVE : 500000);
  }
  void sending(int64_t now) { sent_ = now; if (!loop && !source.ir) light.reset(); }     // call while our own output is on

  void burst(const IrLight &l, int64_t now, bool test_signal) {
    IrToken k[4]; int unread = 0;
    if (!fitted && l.tokens(k, 4, &unread)) fitted = true;                               // our own codes will do as well
    if (!loop && ((sent_ && now - sent_ < OURS) || source.mode == Source::CABLE)) return;
    uint32_t before = light.codes;
    light.light(l);
    if (light.codes != before && !test_signal) Source::light_seen(cable, now);
  }
  // The rhythm goes on without a signal, for longer than it always has with the cable.
  bool carrying(int64_t now) {
    const SyncLock &l = in().lock; return l.hold > SyncLock::HOLD && l.locked(now) && now - l.last() > 300000;
  }
  // Returns true if the input in use changed.
  bool step(int64_t now, bool test_signal) {
    test_ = test_signal;
    light.tick(now);
    if (!loop && !test_signal) return source.pick(cable, light, now);
    bool was = source.ir; source.ir = loop; return source.ir != was;
  }

 private:
  int64_t sent_ = 0; bool test_ = false;
};
