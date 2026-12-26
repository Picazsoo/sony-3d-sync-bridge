// SPDX-License-Identifier: GPL-2.0-or-later
// sync_capture: use an ESP32 as a poor man's logic analyzer for the
// Sony VPL-HW40ES 3D SYNC port (RJ-45 pin 4, EMIT_SYNC, 3.3 V logic).
//
// Wiring (see docs/hw40es-3d-sync-port.md):
//   RJ-45 pin 4 (EMIT_SYNC) -> 1 kOhm -> ESP32 GPIO27
//   RJ-45 pin 7 (GND)       -> ESP32 GND
//   RJ-45 pin 3 (EMIT_DET)  -> ~200 Ohm -> GND (1 kOhm is too weak; pins 1/2 then carry 12.9 V)
//   Do NOT connect RJ-45 pins 1/2 (12 V) to the ESP32.
//   Check with a multimeter first that pin 4 never exceeds 3.3 V.
//
// Never compiled. Use ../sync_capture_mpy instead, which needs no toolchain.
//
// Serial monitor at 115200 baud. Every second it prints a summary:
//   - edges per second, high-pulse widths, burst (token) rate
//   - for each burst: number of pulses and the low gaps inside it
//   - a decode attempt against the Sony IR token table
//     (20 us pulses, gap 140 = open L, 220 = close R, 300 = open R, 380 = close L)
// Commands: 'r' = dump the next 400 raw edges, 's' = toggle summaries.

#include <Arduino.h>

static const int SYNC_PIN = 27;
static const uint32_t BURST_GAP_US = 1000;   // silence that ends a burst/token

// ---- edge capture (ISR -> ring buffer) ----
static const int RING = 4096;
static volatile uint32_t ring_t[RING];
static volatile uint8_t ring_l[RING];
static volatile uint32_t ring_head = 0;
static volatile uint32_t overruns = 0;
static uint32_t ring_tail = 0;

void IRAM_ATTR on_edge() {
  uint32_t t = micros();
  uint32_t h = ring_head;
  uint32_t next = (h + 1) % RING;
  if (next == ring_tail) { overruns++; return; }
  ring_t[h] = t;
  ring_l[h] = (uint8_t)digitalRead(SYNC_PIN);
  ring_head = next;
}

// ---- analysis state ----
static const int MAX_GAPS = 40;
struct Burst {
  uint32_t start_us;
  uint16_t pulses;       // high pulses in the burst
  uint32_t max_gap_us;   // longest low gap inside the burst
  uint32_t max_high_us;  // longest high pulse
  uint32_t min_high_us;
  uint16_t ngaps;
  uint16_t gaps[MAX_GAPS];  // low gap after pulse 1, 2, ...
};

static bool summaries = true;
static int raw_dump_left = 0;

static uint32_t last_t = 0;
static uint8_t last_l = 0;
static bool have_last = false;

static Burst cur;
static bool in_burst = false;

// per-second stats
static uint32_t stat_edges = 0, stat_bursts = 0;
static uint32_t stat_high_min = UINT32_MAX, stat_high_max = 0;
static uint64_t stat_high_sum = 0; static uint32_t stat_high_n = 0;
static uint32_t stat_burst_period_min = UINT32_MAX, stat_burst_period_max = 0;
static uint32_t last_burst_start = 0;
static String token_log;
static uint32_t token_counts[5] = {0};  // openL, closeR, openR, closeL, unknown

static const char *decode_gap(uint32_t gap) {
  // allow +-40 us around the nominal gaps
  if (gap >= 100 && gap < 180) { token_counts[0]++; return "oL"; }
  if (gap >= 180 && gap < 260) { token_counts[1]++; return "cR"; }
  if (gap >= 260 && gap < 340) { token_counts[2]++; return "oR"; }
  if (gap >= 340 && gap < 420) { token_counts[3]++; return "cL"; }
  token_counts[4]++;
  return "?";
}

static void end_burst() {
  stat_bursts++;
  if (last_burst_start) {
    uint32_t p = cur.start_us - last_burst_start;
    if (p < stat_burst_period_min) stat_burst_period_min = p;
    if (p > stat_burst_period_max) stat_burst_period_max = p;
  }
  last_burst_start = cur.start_us;
  // Sony tokens are 5 pulses each; the command is the gap after the 3rd pulse.
  String entry = String(cur.pulses) + "p[";
  if (cur.pulses % 5 == 0) {
    for (int k = 0; k < cur.pulses / 5; k++) {
      int idx = k * 5 + 2;
      uint32_t g = (idx < cur.ngaps) ? cur.gaps[idx] : 0;
      entry += String(g) + "=" + decode_gap(g) + " ";
    }
  } else {
    token_counts[4]++;
    for (int i = 0; i < cur.ngaps && i < 12; i++) entry += String(cur.gaps[i]) + " ";
  }
  entry += "] ";
  if (token_log.length() < 600) token_log += entry;
  in_burst = false;
}

static void process_edge(uint32_t t, uint8_t level) {
  stat_edges++;
  if (raw_dump_left > 0) {
    Serial.printf("%10lu %d\n", (unsigned long)t, level);
    raw_dump_left--;
  }
  if (!have_last) { have_last = true; last_t = t; last_l = level; return; }
  uint32_t dt = t - last_t;

  if (last_l == 1 && level == 0) {          // falling edge: a high pulse ended
    if (!in_burst) {
      in_burst = true;
      cur = {}; cur.start_us = last_t; cur.min_high_us = UINT32_MAX;
    }
    cur.pulses++;
    if (dt > cur.max_high_us) cur.max_high_us = dt;
    if (dt < cur.min_high_us) cur.min_high_us = dt;
    if (dt < stat_high_min) stat_high_min = dt;
    if (dt > stat_high_max) stat_high_max = dt;
    stat_high_sum += dt; stat_high_n++;
  } else if (last_l == 0 && level == 1) {   // rising edge: a low gap ended
    if (in_burst) {
      if (dt > BURST_GAP_US) end_burst();
      else {
        if (dt > cur.max_gap_us) cur.max_gap_us = dt;
        if (cur.ngaps < MAX_GAPS) cur.gaps[cur.ngaps++] = (uint16_t)dt;
      }
    }
  }
  last_t = t; last_l = level;
}

static void print_summary() {
  Serial.println("------------------------------------------------------------");
  Serial.printf("edges/s %lu  bursts/s %lu  overruns %lu  pin now %d\n",
                (unsigned long)stat_edges, (unsigned long)stat_bursts,
                (unsigned long)overruns, digitalRead(SYNC_PIN));
  if (stat_high_n) {
    Serial.printf("high pulse us: min %lu avg %lu max %lu\n",
                  (unsigned long)stat_high_min,
                  (unsigned long)(stat_high_sum / stat_high_n),
                  (unsigned long)stat_high_max);
  }
  if (stat_burst_period_max) {
    Serial.printf("burst-to-burst us: min %lu max %lu\n",
                  (unsigned long)stat_burst_period_min,
                  (unsigned long)stat_burst_period_max);
  }
  Serial.printf("Sony decode: openL %lu closeR %lu openR %lu closeL %lu unknown %lu\n",
                (unsigned long)token_counts[0], (unsigned long)token_counts[1],
                (unsigned long)token_counts[2], (unsigned long)token_counts[3],
                (unsigned long)token_counts[4]);
  if (token_log.length()) Serial.println("bursts: " + token_log);
  if (stat_edges == 0) {
    Serial.println("no edges: is 3D content playing? is pin 3 (EMIT_DET) pulled low?");
  } else if (stat_bursts == 0 && stat_high_n) {
    Serial.println("edges but no bursts: maybe a plain square wave (L/R). Use 'r' to dump.");
  }

  stat_edges = stat_bursts = 0;
  stat_high_min = UINT32_MAX; stat_high_max = 0; stat_high_sum = 0; stat_high_n = 0;
  stat_burst_period_min = UINT32_MAX; stat_burst_period_max = 0;
  token_log = "";
  for (auto &c : token_counts) c = 0;
}

void setup() {
  Serial.begin(115200);
  delay(200);
  pinMode(SYNC_PIN, INPUT_PULLDOWN);
  attachInterrupt(digitalPinToInterrupt(SYNC_PIN), on_edge, CHANGE);
  Serial.println("\nsync_capture ready. 'r' = raw dump, 's' = toggle summaries");
}

void loop() {
  while (ring_tail != ring_head) {
    process_edge(ring_t[ring_tail], ring_l[ring_tail]);
    ring_tail = (ring_tail + 1) % RING;
  }
  // close a burst that has gone silent
  if (in_burst && (micros() - last_t) > BURST_GAP_US && last_l == 0) end_burst();

  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'r') { raw_dump_left = 400; Serial.println("# raw edges: time_us level"); }
    if (c == 's') summaries = !summaries;
  }

  static uint32_t last_print = 0;
  if (millis() - last_print >= 1000) {
    last_print = millis();
    if (summaries && raw_dump_left == 0) print_summary();
  }
}
