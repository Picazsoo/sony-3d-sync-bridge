// SPDX-License-Identifier: GPL-2.0-or-later
// Host test of ir_in.h: the photodiode as a source of sync, and changing between it and the cable. run_host_test.sh runs it.
//   ./test_ir_in <folder docs/captures>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <string>
#include <vector>
#include "ir_in.h"

static double rnd() { return rand() / (RAND_MAX + 1.0); }
static int failures = 0;
#define CHECK(c, ...) do { bool ok_ = (c); printf("  %s ", ok_ ? "ok  " : "FAIL"); printf(__VA_ARGS__); puts(""); if (!ok_) failures++; } while (0)

struct Lit { double t, w; };                               // light on from t for w us
struct Report { double at; IrLight l; };

// The RMT unit: joins what overlaps, ignores less than 1.25 us, reports after 450 us without a change. It counts whole us, and the
// interrupt is a few us late, now and then much more.
static std::vector<Report> rmt(std::vector<Lit> p, bool late = true) {
  std::sort(p.begin(), p.end(), [](const Lit &a, const Lit &b) { return a.t < b.t; });
  std::vector<Lit> q;
  for (auto &x : p) { if (x.w < 1.25) continue; if (!q.empty() && x.t < q.back().t + q.back().w + 1.25) q.back().w = std::max(q.back().w, x.t + x.w - q.back().t); else q.push_back(x); }
  std::vector<Report> out; size_t i = 0;
  while (i < q.size()) {
    size_t j = i; while (j + 1 < q.size() && q[j + 1].t - (q[j].t + q[j].w) < 450 && q[j].w < 450 && j - i < 127) j++;
    if (j - i >= 126) { double dead = q[j].t + 6000; i = j + 1; while (i < q.size() && q[i].t < dead) i++; continue; }     // memory full: rests
    Report r; double lag = late ? 3 + 5 * rnd() + (rnd() < 0.01 ? 40 * rnd() : 0) : 0;
    for (size_t k = i; k <= j; k++) r.l.add((int64_t)(q[k].t + lag), (int32_t)q[k].w);
    r.at = q[j].t + q[j].w + 450 + lag; out.push_back(r); i = j + 1;
  }
  return out;
}

static void code(std::vector<Lit> &out, double t, int gap, double w) {
  for (double d : {0., 40., 80., 100. + gap, 140. + gap}) out.push_back({t + d, w});
}

// ---------------------------------------------------------------- a whole evening: projector, cable, photodiode, bridge, glasses
struct Scene {
  double period = 16683.522, seconds = 30;
  std::function<double(double)> high = [](double) { return 7273.; };         // s -> how long the port is high
  std::function<double(double)> jump = [](double) { return 0.; };            // s -> where the rising edge lies
  std::function<bool(double)> plugged = [](double) { return false; };        // s -> cable plugged in
  std::function<bool(double)> film = [](double) { return true; };            // s -> 3D picture shown
  std::function<bool(double)> seen = [](double) { return true; };            // s -> light reaches the photodiode
  std::function<void(std::vector<Lit> &)> noise;                             // more light
  std::function<void(std::vector<std::pair<double, bool>> &)> hum;           // more edges on GPIO27
  double lose = 0, width = 34, dead = 0;                                     // share of codes lost; pulse width; s for changing over
  Source::Mode mode = Source::AUTO; bool swap = false, output = true;
  std::function<bool(double)> let_go = [](double) { return false; };         // s -> the bridge lets go of DET
  bool diode = true, fitted = true;                                          // photodiode there; and known from an earlier run
};
struct Result {
  int beacons = 0, blank = 0, grids = 0, changes = 0, wrong_eye = 0; double worst = 0, open_worst = 0, first = -1, last = -1, longest_blank = 0; int restarts = 0, share = -1;
  std::vector<double> error; std::map<int, int> used; bool sent_on_light = false; int sent = 0, flicker = 0; bool fitted = false; std::string sources;
};

static Result play(const Scene &sc) {
  srand(4);
  Result r; const double P = sc.period, off = 987654321.7, end = sc.seconds * 1e6, late = P > 18770 ? 15 : 12;
  std::vector<Lit> lit; std::vector<std::pair<double, bool>> wire; std::vector<double> rises;
  double pulled = -1e12; bool was = sc.plugged(0);
  for (double t0 = 5000; t0 < end; t0 += P) {
    double s = t0 / 1e6, t = t0 + sc.jump(s), h = sc.high(s); rises.push_back(t);
    if (sc.plugged(s) != was) { was = !was; pulled = t0; }
    if (!sc.film(s) || t0 - pulled < sc.dead * 1e6) continue;
    if (sc.plugged(s)) { wire.push_back({t + 4 * rnd(), true}); wire.push_back({t + h + 4 * rnd(), false}); }
    else if (sc.seen(s)) {
      double w = h + 11;
      const struct { double t; int gap; } c[] = {{t + late, 220}, {t + late + w, 140}, {t + late + P / 2 + 2, 380}, {t + late + P / 2 + 2 + w, 300}};
      for (auto &x : c) if (rnd() >= sc.lose) code(lit, x.t + 2 * rnd(), x.gap, sc.width);
    }
  }
  if (!sc.diode) lit.clear();                              // cable in, DET let go of: as if it were unplugged
  if (sc.noise) sc.noise(lit);
  if (sc.hum) sc.hum(wire);
  std::sort(wire.begin(), wire.end());
  std::vector<Report> light = rmt(lit);
  srand(8);                                                // more light must not change the rest of the scene
  Inputs *in = new Inputs; in->source.mode = sc.mode; in->fitted = sc.fitted; BtClock c; Shutter sh; Settings set; set.swap = sc.swap;
  size_t iw = 0, il = 0, ir = 0; double next_b = 0, next_c = 0, next_own = 0, blank_from = -1;
  for (double t = 1000; t < end; t += 1000) {              // one turn of the main loop
    int64_t now = (int64_t)t; in->released = sc.let_go(t / 1e6);
    for (; iw < wire.size() && wire[iw].first <= t; iw++) in->edge((int64_t)wire[iw].first, wire[iw].second);
    bool sending = sc.output && now < in->send_until(now, false);
    if (sending) {
      r.sent++;
      in->sending(now);
      if (in->source.ir) r.sent_on_light = true;
      if (t >= next_own && sc.diode) {                                 // our own LEDs shine on the photodiode as well
        double e = in->cable.lock.edge(), p = in->cable.lock.period(); e += ceil((t + 2000 - e) / p) * p; next_own = e;
        std::vector<Lit> own; code(own, e + 13, 220, 30); code(own, e + 13 + 7283, 140, 30); code(own, e + 13 + p / 2, 380, 30);
        for (auto &x : rmt(own)) light.push_back(x);
        std::sort(light.begin() + il, light.end(), [](const Report &a, const Report &b) { return a.at < b.at; });
      }
    }
    for (; il < light.size() && light[il].at <= t; il++) in->burst(light[il].l, now, false);
    if (in->step(now, false)) { r.changes++; r.sources += in->source.ir ? "I" : "C"; }
    if (in->carrying(now)) r.flicker++;
    if (t >= next_c) { next_c = t + 60000 + 20000 * rnd(); c.add(now, now + 150, (uint32_t)((int64_t)((t + 75 + off) / 625) & 0x0FFFFFFF)); }
    if (t < next_b) continue;
    next_b = t + 80000;
    bool lock = in->locked(now) && c.ready(); r.beacons++;
    if (in->light.share() >= 0) r.share = in->light.share();
    if (!lock) { sh.stop(); r.blank++; if (blank_from < 0) blank_from = t; if (r.first >= 0) r.longest_blank = std::max(r.longest_blank, t - blank_from); continue; }
    blank_from = -1; if (r.first < 0) r.first = t; r.last = t; r.used[in->source.ir]++;
    Settings u = lens_times(set, in->in().high.value(now), in->in().lock.period());
    Beacon b = sh.make(now, in->in().lock, c, u);
    while (ir + 1 < rises.size() && rises[ir + 1] <= t) ir++;
    double pd = b.period + b.frac / 256.0, day = 625 * 134217728.0, at = b.clk * 625.0 + b.phase + b.lo - (rises[ir] + 2 + off + set.follow_shift + (set.swap ? P / 2 : 0));
    at -= floor(at / day + 0.5) * day; at -= floor(at / pd + 0.5) * pd;
    r.error.push_back(at); if (fabs(at) > 4000) r.wrong_eye++;
    r.worst = std::max(r.worst, fabs(at)); r.open_worst = std::max(r.open_worst, fabs(b.lc - b.lo - (sc.high(t / 1e6) + 10)));
  }
  r.grids = sh.grids; r.fitted = in->fitted; r.restarts = in->in().lock.restarts; delete in;
  return r;
}

// Locked within 5 s and from then on right and without a gap.
static bool fine(const Result &r) { return r.first > 0 && r.first < 5e6 && r.error.size() > 50 && !r.longest_blank && !r.wrong_eye && r.worst < 60; }

static void scenes() {
  puts("photodiode only");
  const double highs[] = {7273, 5840, 4670, 3763, 3113};
  double most = 0;
  for (double P : {16683.522, 20854.44}) for (double h : highs) for (int sw = 0; sw < 2; sw++) {
    Scene s; s.seconds = 12; s.period = P; double hh = h * (P > 18000 ? 1.25 : 1); s.high = [hh](double) { return hh; }; s.swap = sw;
    Result a = play(s); s.plugged = [](double) { return true; }; Result b = play(s);
    double diff = 0; size_t n = std::min(a.error.size(), b.error.size());
    for (size_t i = 0; i < n; i++) diff = std::max(diff, fabs(a.error[a.error.size() - 1 - i] - b.error[b.error.size() - 1 - i]));
    most = std::max(most, diff);
    if (sw && h != 7273) { if (!(a.used[1] && b.used[0] && fine(a) && fine(b) && diff < 20 && a.open_worst < 14)) CHECK(false, "swapped, high %.0f", hh); continue; }
    CHECK(a.used[1] && !a.used[0] && b.used[0] && !b.used[1] && fine(a) && fine(b) && diff < 20 && a.open_worst < 14,
          "%.2f Hz, high %.0f us%s: Bluetooth differs from cable mode by up to %.0f us, open time by %.0f us; first after %.1f s", 1e6 / P, hh, sw ? ", swapped" : "", diff, a.open_worst, a.first / 1e6);
  }
  printf("       largest difference of all %.0f us\n", most);
  { Scene s; s.seconds = 50; s.high = [&](double t) { return highs[std::min(4, (int)(t / 10))]; };
    static const double j[] = {0, 1302, 1171, 1690, 1690}; s.jump = [](double t) { return j[std::min(4, (int)(t / 10))]; };
    Result a = play(s); std::vector<double> e = a.error; int far = 0; for (double x : e) far += fabs(x) > 60;
    CHECK(a.first > 0 && !a.longest_blank && !a.wrong_eye && far <= 8 && a.grids == 1, "Bri'ness max to min: never blank, %d of %d beacons not yet at the new time, %d grid", far, (int)e.size(), a.grids); }
  puts("lost light");
  for (double l : {0.1, 0.3, 0.5}) { Scene s; s.lose = l; Result a = play(s); CHECK(fine(a) && a.open_worst < 14, "%.0f %% of the codes lost at random: first after %.1f s, lens error %.0f us, share shown %d %%", l * 100, a.first / 1e6, a.worst, a.share); }
  { Scene s; s.lose = 0.7; Result a = play(s);             // too few to know the lens time: the fixed one, 2.5 ms after the edge for 5 ms
    CHECK(a.first > 0 && a.first < 5e6 && !a.longest_blank && !a.wrong_eye && a.worst < 1250, "70 %% lost: right eye, never blank, but up to %.0f us off", a.worst); }
  for (double g : {0.5, 2., 4.8}) for (double from : {3., 12.}) { Scene s; s.seen = [g, from](double t) { return t < from || t > from + g; }; Result a = play(s);
    CHECK(fine(a) && a.grids == 1 && !a.restarts, "covered for %.1f s after %.0f s: goes on, lens error %.0f us, no new grid", g, from, a.worst); }
  { Scene s; s.seen = [](double t) { return t < 12 || t > 20; }; Result a = play(s);
    CHECK(a.longest_blank > 3.5e6 && a.longest_blank < 4.3e6 && a.worst < 60, "covered for 8 s: goes on for 5 s, back %.1f s after the light", (a.longest_blank - 3e6) / 1e6); }
  { Scene s; s.film = [](double t) { return t < 12; }; Result a = play(s); CHECK(fabs(a.last / 1e6 - 17) < 0.3, "3D ends without a cable: lenses stay open %.1f s later", a.last / 1e6 - 12); }
  puts("other light");
  auto remote = [](double from, double to, double every, double carrier, int bits) { return [=](std::vector<Lit> &l) {
    for (double t = from * 1e6; t < to * 1e6; t += every) { double x = t; for (int b = 0; b < bits; b++) { int n = b ? 22 : 90; for (int i = 0; i < n; i++) l.push_back({x + i * carrier, carrier / 3}); x += n * carrier + (rnd() < 0.5 ? 560 : 1690); } } }; };
  for (double carrier : {26.3, 27.8, 33.3, 17.9}) { Scene s; s.noise = remote(8, 14, 110000, carrier, 33); Result a = play(s);
    CHECK(fine(a) && a.open_worst < 14 && !a.restarts, "remote control, %.0f kHz, held for 6 s: lens error %.0f us", 1000 / carrier, a.worst);
    s.film = [](double) { return false; }; s.noise = remote(1, 25, 60000, carrier, 33); a = play(s); CHECK(a.first < 0, "  without a film: no lock"); }
  { Scene s; s.noise = [](std::vector<Lit> &l) { for (double t = 3e6; t < 28e6; t += 10000) l.push_back({t + 50 * rnd(), 150 + 100 * rnd()}); }; Result a = play(s);
    CHECK(fine(a), "lamp flickering at 100 Hz: lens error %.0f us, share %d %%", a.worst, a.share); }
  { Scene s; s.noise = [](std::vector<Lit> &l) { for (double t = 3e6; t < 28e6; t += 30000 * rnd()) l.push_back({t, 60 * rnd()}); }; Result a = play(s);
    CHECK(fine(a), "stray pulses, 67 per second: lens error %.0f us, share %d %%", a.worst, a.share); }
  { Scene s; s.film = [](double) { return false; }; s.seconds = 60; s.noise = [](std::vector<Lit> &l) { for (double t = 0; t < 60e6; t += 400 * rnd()) l.push_back({t, 5 + 60 * rnd()}); }; Result a = play(s);
    CHECK(a.first < 0, "one minute of dense random pulses without a film: no lock"); }
  { Scene s; s.noise = [](std::vector<Lit> &l) { l.push_back({10e6, 2e6}); }; Result a = play(s); CHECK(fine(a), "sunlight for 2 s: goes on, lens error %.0f us", a.worst); }
  for (double w : {8., 20., 45., 90.}) { Scene s; s.width = w; Result a = play(s); CHECK(fine(a) && a.share >= 98, "pulses of %.0f us: %d %% received", w, a.share); }

  puts("cable only, nothing on the photodiode's pin");
  auto wires = [](std::vector<Lit> &l) { for (double t = 0; t < 60e6; t += 900 * rnd()) { l.push_back({t, 40 * rnd()}); if (rnd() < 0.01) for (int i = 0; i < 300; i++) l.push_back({t + 6 * i, 2}); } };
  for (int cut = 0; cut < 2; cut++) for (int noisy = 0; noisy < 3; noisy++) {
    Scene s; s.seconds = 40; s.diode = false; s.fitted = false;
    s.plugged = [](double) { return true; }; s.film = [cut](double t) { return !cut || !((t > 10 && t < 10.4) || (t > 15 && t < 18) || t > 35); };
    s.mode = Source::CABLE; Result a = play(s); s.mode = Source::AUTO;
    if (noisy == 1) s.noise = wires;
    if (noisy == 2) s.noise = [](std::vector<Lit> &l) { for (double t = 0; t < 40e6; t += 16683.522) for (double c : {13., 7286.}) l.push_back({t + c, 5}); };
    Result b = play(s);
    CHECK(a.first > 0 && a.error == b.error && a.beacons == b.beacons && a.blank == b.blank && a.grids == b.grids && a.first == b.first && a.last == b.last && a.sent == b.sent && !b.used[1] && !a.flicker && !b.flicker && !b.fitted && b.changes == 0,
          "%s%s: the same as cable mode in every beacon (%d, %d blank), own infrared and light", cut ? "with interruptions" : "one run", noisy == 1 ? ", noise on the pin" : noisy == 2 ? ", crosstalk on the pin" : "", b.beacons, b.blank);
  }
  { Scene s; s.diode = false; s.fitted = false; s.noise = wires; Result a = play(s); CHECK(a.first < 0 && !a.fitted, "nothing connected at all, noise on the pin: no lock"); }
  { Scene s; s.fitted = false; s.seconds = 40; s.plugged = [](double t) { return t < 15; }; Result a = play(s); CHECK(fine(a) && a.fitted, "photodiode added later: known by our own codes, first unplugging without a gap"); }

  puts("cable and photodiode, source auto");
  for (double cut : {0.15, 0.4}) { Scene s; s.seconds = 40; s.plugged = [](double) { return true; }; s.film = [cut](double t) { return !(t > 15 && t < 15 + cut); }; Result a = play(s);
    CHECK(fine(a) && !a.used[1], "cable in, %.2f s without a signal: stays on the cable", cut); }
  for (double dead : {0., 0.1, 0.2}) for (int sw = 0; sw < 2; sw++) for (int out = 0; out < 2; out++) {
    Scene s; s.seconds = 60; s.dead = dead; s.swap = sw; s.output = out; s.plugged = [](double t) { return (t > 10 && t < 20) || (t > 30 && t < 31.7) || t > 40.003; }; Result a = play(s);
    CHECK(fine(a) && !a.wrong_eye && a.grids == 1 && !a.sent_on_light && a.sources == "ICICIC", "plugged in and out during a film (%.1f s without a signal%s%s): never blank, lens error %.0f us, %d grid, sources %s", dead, sw ? ", swapped" : "", out ? "" : ", own output off", a.worst, a.grids, a.sources.c_str()); }
  { Scene s; s.seconds = 40; s.plugged = [](double) { return true; }; s.film = [](double t) { return t > 10 && t < 25; }; Result a = play(s);
    CHECK(a.first > 11e6 && a.first < 11.4e6 && a.last < 25.6e6 && !a.used[1] && !a.sent_on_light, "cable in, 2D, 3D, 2D: locks %.1f s after 3D starts, lenses open %.1f s after it ends", a.first / 1e6 - 10, a.last / 1e6 - 25); }
  { Scene s; s.seconds = 40; s.plugged = [](double) { return true; }; s.film = [](double) { return false; }; Result a = play(s); CHECK(a.first < 0, "cable in, only 2D: no lock"); }
  puts("cable stays in, the button changes over");
  for (double dead : {0., 0.2, 1.}) for (int out = 0; out < 2; out++) for (int diode = 0; diode < 2; diode++) {
    Scene s; s.seconds = 60; s.dead = dead; s.output = out; s.diode = s.fitted = diode; s.let_go = [](double t) { return (t > 15 && t < 30) || t > 45; }; s.plugged = [s](double t) { return !s.let_go(t); }; Result a = play(s);
    if (diode && dead == 1.) CHECK(!a.wrong_eye && a.worst < 60 && !a.sent_on_light && a.sources == "ICI" && a.longest_blank < 2.5e6, "with photodiode, %.1f s without a signal%s: lenses open for %.1f s, then right again", dead, out ? "" : ", own output off", a.longest_blank / 1e6);
    else if (diode) CHECK(fine(a) && a.grids == 1 && !a.sent_on_light && a.sources == "ICI", "with photodiode (%.1f s without a signal%s): never blank, lens error %.0f us, sources %s", dead, out ? "" : ", own output off", a.worst, a.sources.c_str());
    else CHECK(!a.used[1] && !a.wrong_eye && a.worst < 60 && a.longest_blank > 13e6 && a.longest_blank < 16e6 + dead * 1e6 && a.last < 45.7e6, "without photodiode (%.1f s without a signal): lenses open %.1f s after letting go, back %.1f s after the change", dead, a.last / 1e6 - 45, (a.longest_blank - 14.5e6) / 1e6); }
  { Scene s; s.seconds = 40; s.plugged = [](double) { return true; }; s.diode = s.fitted = false; Result a = play(s); s.let_go = [](double t) { return t > 10 && t < 20; }; Result b = play(s);
    CHECK(fine(a) && a.error == b.error && a.blank == b.blank && a.sent == b.sent, "resistor still on GND: the button changes nothing, the same in every beacon"); }
  { Scene s; s.seconds = 30; s.diode = s.fitted = false; s.let_go = [](double) { return true; }; s.film = [](double) { return false; };
    s.hum = [](std::vector<std::pair<double, bool>> &e) { for (double t = 1000; t < 30e6; t += 20000) { e.push_back({t + 20 * rnd(), true}); e.push_back({t + 10000 + 20 * rnd(), false}); } }; Result a = play(s);
    CHECK(a.first < 0, "let go, 50 Hz hum on the cable's wire: no lock"); }
  auto hum = [](double p, double w, double jit) { return [=](std::vector<std::pair<double, bool>> &e) { for (double t = 1000; t < 40e6; t += p) { double x = t + jit * rnd(); e.push_back({x, true}); e.push_back({x + w, false}); } }; };
  const struct { const char *name; double p, w, jit; } hums[] = {{"50 Hz hum", 20000, 10000, 20}, {"100 Hz hum", 10000, 5000, 10}, {"60 Hz spikes", 16683.522, 20, 4}, {"60 Hz, 1 ms pulses", 16683.522, 1000, 4}, {"random", 1700, 300, 1500}};
  for (auto &h : hums) for (int film = 0; film < 2; film++) { Scene s; s.seconds = 30; s.hum = hum(h.p, h.w, h.jit); s.film = [film](double) { return film == 1; }; Result a = play(s);
    CHECK(film ? fine(a) && !a.used[0] : a.first < 0, "cable out, %s on GPIO27, %s", h.name, film ? "film: stays on the photodiode" : "no film: no lock"); }
  { Scene s; s.hum = [](std::vector<std::pair<double, bool>> &e) { for (double t0 = 5000; t0 < 30e6; t0 += 16683.522) for (double c : {12., 7296., 8356., 15640.}) for (double d : {0., 40., 80., 320., 360.}) { e.push_back({t0 + c + d, true}); e.push_back({t0 + c + d + 5, false}); } };
    Result a = play(s); CHECK(fine(a) && !a.used[0], "cable out, photodiode pulses couple into GPIO27: stays on the photodiode"); }
  { Scene s; s.mode = Source::CABLE; Result a = play(s); CHECK(a.first < 0, "source cable: ignores the light"); s.mode = Source::IR; s.plugged = [](double) { return true; }; a = play(s); CHECK(a.first < 0, "source ir: ignores the cable"); }
}

static void decoder() {
  puts("reading single codes");
  auto read = [](std::vector<Lit> p) { std::string r; int bad = 0; for (auto &x : rmt(p, false)) { IrToken k[4]; int n = x.l.tokens(k, 4, &bad); for (int i = 0; i < n; i++) r += std::string(k[i].open ? "o" : "c") + k[i].eye; } return r; };
  const struct { int gap; const char *name; } all[] = {{220, "oL"}, {140, "cL"}, {380, "oR"}, {300, "cR"}};
  bool right = true, alone = true, joined = true;
  for (auto &c : all) for (double w : {8., 20., 30., 45., 60.}) {
    std::vector<Lit> p; code(p, 1000, c.gap, w); if (read(p) != c.name) right = false;
    for (double extra : {800., 900., 1000. + c.gap + 230, 1000. + c.gap + 300}) { std::vector<Lit> q = p; q.push_back({extra, 20}); if (!read(q).empty()) alone = false; }
    std::vector<Lit> q = p; code(q, 1000 + 850, all[1].gap, w); if (read(q) != std::string(c.name) + "cL") joined = false;
  }
  CHECK(right, "all four codes, pulses of 8 to 60 us"); CHECK(joined, "two codes close together are both read");
  CHECK(alone, "a code with other pulses 100 to 200 us before or after it is not taken");
}

// ---------------------------------------------------------------- recordings from the projector
static bool load(const std::string &path, std::vector<uint32_t> &w) {
  FILE *f = fopen(path.c_str(), "rb"); if (!f) return false;
  w.assign(4001, 0); w.resize(fread(w.data(), 4, 4000, f)); fclose(f); return true;
}
struct Clock { int64_t base = 0, prev = -1; double at(uint32_t w) { int64_t t = w >> 1; if (prev >= 0 && t < prev) base += 1 << 30; prev = t; return (double)(base + t); } };
static std::vector<Lit> lights(const std::vector<uint32_t> &w, Clock &c) {
  std::vector<Lit> p; for (size_t k = 0; k < w.size(); k++) { double t = c.at(w[k]); if (!k) continue; if (w[k] & 1) p.push_back({t, 20}); else if (!p.empty()) p.back().w = t - p.back().t; } return p;
}

static void recordings(const std::string &dir) {
  puts("recordings of the projector's infrared");
  static const double highs[] = {7273, 5840, 5840, 4670, 3763, 3113};
  for (int r = 1; r <= 6; r++) for (int n = 1; n <= 3; n++) {
    char name[80]; snprintf(name, sizeof(name), "/2026-12-30-hw40es-ir/ir%03d_%02d.bin", r, n);
    std::vector<uint32_t> w; if (!load(dir + name, w)) { CHECK(false, "cannot open %s", name); continue; }
    Clock c; std::vector<Lit> p = lights(w, c); IrInput *in = new IrInput; double last = 0;
    for (auto &x : rmt(p, false)) { in->light(x.l); last = x.at; }
    double want = 4 * (p.back().t - p[0].t) / 16683.5, share = 100 * in->codes / want, h = in->high.value((int64_t)last);
    CHECK(share > 97 && fabs(h - highs[r - 1]) < 8 && fabs(in->lock.period() - 16683.52) < 0.3, "%s: %.0f %% of the codes, %d unread pulses, high %.0f us (cable %.0f), jitter %.1f us", strrchr(name, '/') + 1, share, in->bad, h, highs[r - 1], in->lock.rms());
    delete in;
  }
  puts("recordings that alternate between cable and infrared");
  double most = 0; int compared = 0;
  for (int rec : {1, 7, 11, 12}) {
    Clock c; Input *cable = new Input; double from = 0, period = 0, cable_high = 0; int parts = 0;
    Inputs *all = new Inputs; int beacons = 0; double phase = -1, worst_phase = 0; std::string used;
    for (int n = 1; n <= 12; n++) {
      char name[80]; std::vector<uint32_t> w;
      snprintf(name, sizeof(name), "/2026-12-30-hw40es-ir-offset/off%03d_%02d%c.bin", rec, n, n % 2 ? 's' : 'i');
      if (!load(dir + name, w)) break;
      parts++;
      auto step = [&](double t) {                          // through the whole switching logic as well
        int64_t now = (int64_t)t; all->step(now, false);
        if (!all->locked(now)) return;
        double p = all->in().lock.period(), x = all->in().lock.edge(); beacons++;
        if (used.empty() || used.back() != (all->source.ir ? 'I' : 'C')) used += all->source.ir ? 'I' : 'C';
        if (phase >= 0) { double d = x - phase; d -= floor(d / p + 0.5) * p; if (fabs(x - phase) < 6e6) worst_phase = std::max(worst_phase, fabs(d)); }
        phase = x;
      };
      if (n % 2) {
        cable->reset();
        for (size_t k = 0; k < w.size(); k++) { double t = c.at(w[k]); if (!k) continue; bool up = w[k] & 1; if (up) cable->lock.rising((int64_t)t); cable->high.edge((int64_t)t, up); all->edge((int64_t)t, up); step(t); }
        from = cable->lock.edge(); period = cable->lock.period(); cable_high = cable->high.value(cable->lock.last());
      } else {
        IrInput *in = new IrInput; double last = 0; std::vector<Lit> p = lights(w, c);
        for (auto &x : rmt(p, false)) { in->light(x.l); all->burst(x.l, (int64_t)x.at, false); step(x.at); last = x.at; }
        double share = p.size() > 1 ? 100 * in->codes / (4 * (p.back().t - p[0].t) / period + 1) : 0;
        if (in->lock.locked((int64_t)last)) {
          double d = in->lock.edge() - from; d -= floor(d / period + 0.5) * period; double h = in->high.value((int64_t)last);
          most = std::max(most, fabs(d)); compared++;
          CHECK(fabs(d) < 12 && fabs(h - cable_high) < 8, "%s: virtual edge %+.1f us from the cable's, high %.0f us (cable %.0f), %.0f %% of the codes", strrchr(name, '/') + 1, d, h, cable_high, share);
        } else CHECK(p.size() < 600, "%s: broke off, %d pulses, %d codes, no lock", strrchr(name, '/') + 1, (int)p.size(), (int)in->codes);
        delete in;
      }
    }
    CHECK(beacons && worst_phase < 40, "recording %d, %d parts played through source auto: in use %s, timing moves by at most %.0f us", rec, parts, used.c_str(), worst_phase);
    delete cable; delete all;
  }
  CHECK(compared == 10, "%d parts compared, largest error %.1f us", compared, most);
}

int main(int argc, char **argv) {
  decoder();
  scenes();
  if (argc > 1) recordings(argv[1]);
  puts(failures ? "SOME CHECKS FAILED" : "ALL PASSED");
  return failures != 0;
}
