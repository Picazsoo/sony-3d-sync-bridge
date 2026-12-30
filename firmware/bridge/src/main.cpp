// SPDX-License-Identifier: GPL-2.0-or-later
// HW40ES 3D bridge: reads the projector's 3D SYNC and drives Bluetooth 3D glasses, all on one ESP32.
//
//   RJ-45 pin 4 (EMIT_SYNC) -> 1 kOhm -> GPIO27      RJ-45 pin 7/8 -> GND
//   RJ-45 pin 3 (EMIT_DET)  -> ~200 Ohm -> GND       RJ-45 pins 1/2 carry 12.9 V: never connect them here
//
// Tuning page (off by default, not tried with glasses yet): send "wifi on" over serial, join "HW40ES-3D" (password
// "3dglasses") and open http://192.168.4.1. Wi-Fi shares the radio with the glasses' broadcast, so it turns itself
// off 10 minutes after the last use.
// Without a PC: touch one of these pins to GND with a jumper wire (hold to repeat):
//   GPIO25 = lenses open later, GPIO32 = earlier (250 us steps), GPIO4 = swap the eyes
// Serial (115200): follow on|off, shift <us>, width <us>, swap, wifi on|off, sim, real, status. Settings are kept in flash.
// follow on (default): each lens is open as long as the projector's 3D Glasses Bri'ness menu says, read from the sync's high
// time. follow off, or no plausible high time: fixed, open for <width>. Each mode has its own shift; pins and commands change
// the one in use.
// Desk test without a projector: "lamp" (60 Hz) or "lamp48" flashes the LED only while the left lens should be open, so
// through the glasses the left eye sees it and the right eye does not. "lamp <us>" moves the flash, "gap" interrupts the
// signal for 3 s. "real" ends it. Not kept in flash.
// LED (GPIO2): on = locked to the projector, slow blink = no 3D signal (lenses stay open).
// GPIO26 is left free for an IR LED driver for the Sony IR glasses.
//
// The Bluetooth sequence follows the 3D Synchronization Profile and what
// https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses (GPL-2.0-or-later) found out about real glasses. The command
// sequence and its parameters are rewritten from that project's emitter/bt3dd.py.
#include <Arduino.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include "esp_bt.h"
#include "esp_timer.h"
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "page.h"
#include "sync_lock.h"

extern "C" bool btInUse() { return true; }      // keep the controller's memory

static const int SYNC_PIN = 27, SIM_PIN = 14, LED_PIN = 2;
static const int LATER_PIN = 25, EARLIER_PIN = 32, SWAP_PIN = 4;

// ---------------------------------------------------------------- sync input
static volatile int64_t edges[64];
static volatile uint32_t edge_head = 0;
static uint32_t edge_tail = 0;
static int sync_pin = SYNC_PIN;

static void IRAM_ATTR on_edge() {                       // time << 1 | new level
  int64_t t = esp_timer_get_time();
  edges[edge_head % 64] = t << 1 | (REG_READ(GPIO_IN_REG) >> sync_pin & 1);     // pins below 32; safe while flash is being written
  edge_head = edge_head + 1;
}

// ---------------------------------------------------------------- Bluetooth controller (HCI)
struct Event { uint8_t len; uint8_t data[72]; };
static QueueHandle_t events;

static void vhci_ready() {}
static int vhci_recv(uint8_t *d, uint16_t n) {          // d[0] = 4 (event), d[1] = code, d[2] = length
  if (n < 3 || d[0] != 4) return 0;
  Event e;
  e.len = n - 1 > (int)sizeof(e.data) ? sizeof(e.data) : n - 1;
  memcpy(e.data, d + 1, e.len);
  xQueueSend(events, &e, 0);
  return 0;
}
static esp_vhci_host_callback_t vhci_cb = {vhci_ready, vhci_recv};

static bool train_ended = false;
static uint32_t hci_errors = 0;

static void other_event(const Event &e) {
  if (e.data[0] == 0x4F) train_ended = true;
}

// Sends a command and waits for its answer. Returns the status byte (0 = ok), -1 = no answer.
static int hci(uint16_t ogf, uint16_t ocf, const void *p, uint8_t n, Event *reply = nullptr) {
  uint16_t op = (ogf << 10) | ocf;
  uint8_t b[260] = {1, (uint8_t)op, (uint8_t)(op >> 8), n};
  if (n) memcpy(b + 4, p, n);
  int64_t end = esp_timer_get_time() + 1000000;
  while (!esp_vhci_host_check_send_available())
    if (esp_timer_get_time() > end) { hci_errors++; return -1; }
  esp_vhci_host_send_packet(b, n + 4);
  Event e;
  while (esp_timer_get_time() < end) {
    if (xQueueReceive(events, &e, pdMS_TO_TICKS(50)) != pdTRUE) continue;
    if (e.data[0] == 0x0E && e.len >= 6 && (e.data[3] | e.data[4] << 8) == op) {
      if (reply) *reply = e;
      return e.data[5];
    }
    if (e.data[0] == 0x0F && e.len >= 6 && (e.data[4] | e.data[5] << 8) == op) return e.data[2];
    other_event(e);
  }
  hci_errors++;
  return -1;
}

static bool step(const char *name, int st) {
  if (st != 0) Serial.printf("  %s FAILED (%d)\n", name, st);
  return st == 0;
}

static bool send_beacon(const Beacon &b) {
  uint8_t p[20] = {1, 3, 17};                            // LT_ADDR 1, unfragmented, 17 bytes
  b.pack(p + 3);
  return hci(3, 0x76, p, sizeof(p)) == 0;
}

static bool start_train() { return step("Start_Synchronization_Train", hci(1, 0x43, nullptr, 0)); }

static bool bt_start() {
  esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
  bool ok = step("controller init", esp_bt_controller_init(&cfg)) &&
            step("controller enable", esp_bt_controller_enable(ESP_BT_MODE_BTDM));
  if (!ok) return false;
  esp_bt_sleep_disable();
  esp_vhci_host_register_callback(&vhci_cb);
  delay(200);
  ok &= step("Reset", hci(3, 0x03, nullptr, 0));
  uint8_t ff[8]; memset(ff, 0xFF, 8);
  ok &= step("Set_Event_Mask", hci(3, 0x01, ff, 8));
  ok &= step("Set_Event_Mask_Page_2", hci(3, 0x63, ff, 8));
  const uint8_t cod[3] = {0x3C, 0x04, 0x00};             // 3D display
  ok &= step("Write_Class_of_Device", hci(3, 0x24, cod, 3));
  uint8_t eir[241] = {1, 0x06, 0xFF, 0x0F, 0x00, 0x00, 0x01, 100, 0x02, 0x0A, 4};   // 3D information, TX power
  ok &= step("Write_Extended_Inquiry_Response", hci(3, 0x52, eir, 241));
  const uint16_t scan[2] = {0x0200, 0x0100};
  ok &= step("Write_Inquiry_Scan_Activity", hci(3, 0x1E, scan, 4));
  ok &= step("Write_Page_Scan_Activity", hci(3, 0x1C, scan, 4));
  const uint8_t both = 3, lt = 1;
  ok &= step("Write_Scan_Enable", hci(3, 0x1A, &both, 1));
  struct __attribute__((packed)) { uint16_t min, max; uint32_t timeout; uint8_t service; } tr = {0x80, 0x80, 5760000, 0};
  ok &= step("Write_Sync_Train_Parameters", hci(3, 0x78, &tr, sizeof(tr)));        // 80 ms, for one hour
  ok &= step("Set_Reserved_LT_ADDR", hci(3, 0x74, &lt, 1));
  struct __attribute__((packed)) { uint8_t on, lt, lpo; uint16_t type, min, max, timeout; } csb =
      {1, 1, 0, 0x0008, 0x80, 0x80, 0x7D00};             // DM1 every 80 ms
  ok &= step("Set_Connectionless_Slave_Broadcast", hci(1, 0x41, &csb, sizeof(csb)));
  ok &= step("Set_CSB_Data", send_beacon(Beacon::clear()) ? 0 : 1);
  ok &= start_train();
  return ok;
}

// ---------------------------------------------------------------- everything else
static SyncLock lock_;
static HighTime high_;
static BtClock btclk;
static Shutter shutter;
static Settings set_, use_;                             // what was set, and what is in use now
static Preferences prefs;
static uint32_t save_at = 0, beacons = 0;
static double seen_period = 0;                          // last projector signal, kept in flash for reading later
static bool bt_ok = false;
static int sim_hz = 60, lamp_at = 0;
static bool lamp = false;
static uint32_t gap_end = 0;

// LED on the same hardware timer as the test signal: 2 ms around the middle of the left lens window, moved by lamp_at.
static void lamp_set() {
  double p = 1e6 / sim_hz;
  double mid = use_.shift + (use_.swap ? p / 2 : 0) + use_.width / 2.0 + lamp_at - 1000;
  mid -= floor(mid / p) * p;
  uint32_t duty = (uint32_t)(2000 / p * 4096), at = (uint32_t)(mid / p * 4096);
  if (at + duty > 4095) at = 4095 - duty;
  ledcAttachPin(LED_PIN, 1);
  ledc_set_duty_with_hpoint(LEDC_HIGH_SPEED_MODE, LEDC_CHANNEL_1, duty, at);
  ledc_update_duty(LEDC_HIGH_SPEED_MODE, LEDC_CHANNEL_1);
}

static void update_use() {
  int64_t now = esp_timer_get_time();
  Settings u = lens_times(set_, lock_.locked(now) ? high_.value(now) : 0, lock_.locked(now) ? lock_.period() : 16683.5);
  bool moved = u.shift != use_.shift || u.width != use_.width || u.swap != use_.swap;
  use_ = u;
  if (moved && lamp) lamp_set();
}

// The shift that pins, page and commands change: the one in use. Without a signal, that of the mode that was set.
static int32_t &tuned_shift() {
  bool fixed = !set_.follow || (lock_.locked(esp_timer_get_time()) && !use_.room);
  return fixed ? set_.shift : set_.follow_shift;
}

static void changed() {
  set_.width = constrain(set_.width, 500, 15000);
  int32_t p = lock_.count() > 8 ? (int32_t)lround(lock_.period()) : 16683;       // keep the shift within one cycle
  int32_t &shift = tuned_shift();
  while (shift < 0) shift += p;
  while (shift >= p) shift -= p;
  update_use();
  save_at = millis() + 3000;
  Serial.printf("follow %d with shift %d us | fixed: shift %d us, width %d us | swap %d\n", set_.follow, (int)set_.follow_shift,
                (int)set_.shift, (int)set_.width, set_.swap);
}

static void use_pin(int pin) {
  detachInterrupt(sync_pin);
  sync_pin = pin;
  lock_.reset(); high_.reset(); shutter.stop();
  if (pin == SIM_PIN) {                                  // our own test signal, read back on the same pin
    ledcSetup(0, sim_hz, 12); ledcAttachPin(SIM_PIN, 0); ledcWrite(0, 1786);
    PIN_INPUT_ENABLE(GPIO_PIN_MUX_REG[SIM_PIN]);
  } else {
    ledcDetachPin(SIM_PIN); pinMode(SIM_PIN, INPUT);
    pinMode(pin, INPUT_PULLDOWN);
  }
  gpio_set_intr_type((gpio_num_t)pin, GPIO_INTR_ANYEDGE);
  attachInterrupt(pin, on_edge, CHANGE);
  if (pin == SIM_PIN) PIN_INPUT_ENABLE(GPIO_PIN_MUX_REG[SIM_PIN]);
}

static void status() {
  int64_t now = esp_timer_get_time();
  Serial.printf("%s | %s, period %.3f us, jitter %.1f us, edges %d, relocks %d, steps %d | clock +-%.0f us, conflicts %d | "
                "sync high %.0f us, %s, left opens at %.0f for %.0f us, grids %d | beacons %u, errors %u | "
                "follow %d shift %d, fixed shift %d width %d, swap %d | wifi %d, heap %u\n",
                bt_ok ? "BT ok" : "BT FAILED", lock_.locked(now) ? "LOCKED" : "no lock", lock_.period(), lock_.rms(),
                lock_.count(), lock_.restarts, lock_.steps, btclk.spread() / 2, btclk.conflicts, high_.value(now),
                use_.room ? "following it" : "fixed", shutter.at, shutter.open, shutter.grids,
                beacons, hci_errors, set_.follow, (int)set_.follow_shift, (int)set_.shift, (int)set_.width, set_.swap, WiFi.getMode() != WIFI_OFF, ESP.getFreeHeap());
}

// ---------------------------------------------------------------- tuning page
static const uint32_t WIFI_MS = 10 * 60 * 1000;
static WebServer web(80);
static bool wifi_on = false;
static uint32_t wifi_used = 0, wifi_off_at = 0;

static void handle_api() {
  wifi_used = millis();
  if (web.method() == HTTP_POST) {                       // changes only by POST from our own page
    if (web.hasArg("shift")) tuned_shift() = web.arg("shift").toInt();
    if (web.hasArg("follow")) set_.follow = !set_.follow;
    if (web.hasArg("width")) set_.width = web.arg("width").toInt();
    if (web.hasArg("swap")) set_.swap = !set_.swap;
    if (web.hasArg("off")) wifi_off_at = millis() + 500;
    else changed();
  }
  char b[320];
  snprintf(b, sizeof(b), "{\"bt\":%s,\"locked\":%s,\"period\":%.3f,\"jitter\":%.1f,\"errors\":%u,\"shift\":%d,\"width\":%d,\"swap\":%s,"
           "\"follow\":%s,\"following\":%s}",
           bt_ok ? "true" : "false", lock_.locked(esp_timer_get_time()) ? "true" : "false", lock_.period(), lock_.rms(),
           hci_errors, (int)tuned_shift(), (int)(use_.room ? use_.width : set_.width), set_.swap ? "true" : "false",
           set_.follow ? "true" : "false", use_.room ? "true" : "false");
  web.send(200, "application/json", b);
}

static void wifi(bool on) {
  if (on == wifi_on) return;
  wifi_on = on; wifi_off_at = 0; wifi_used = millis();
  if (on) {
    WiFi.persistent(false);
    WiFi.mode(WIFI_AP);
    bool ok = WiFi.softAP("HW40ES-3D", "3dglasses", 1, 0, 2);
    web.begin();
    Serial.printf("Wi-Fi %s: HW40ES-3D, http://%s\n", ok ? "on" : "FAILED", WiFi.softAPIP().toString().c_str());
  } else {
    web.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_OFF);
    Serial.println("Wi-Fi off");
  }
}

static void command(String s) {
  s.trim();
  if (s.startsWith("shift ")) { tuned_shift() = s.substring(6).toInt(); changed(); }
  else if (s == "follow on" || s == "follow off") { set_.follow = s == "follow on"; changed(); }
  else if (s.startsWith("width ")) { set_.width = s.substring(6).toInt(); changed(); }
  else if (s == "swap") { set_.swap = !set_.swap; changed(); }
  else if (s == "wifi on") wifi(true);
  else if (s == "wifi off") wifi(false);
  else if (s == "lamp" || s == "lamp48") {
    sim_hz = s == "lamp" ? 60 : 48; lamp_at = 0; lamp = true;
    use_pin(SIM_PIN); lamp_set(); Serial.printf("lamp test at %d Hz\n", sim_hz);
  }
  else if (s.startsWith("lamp ") && lamp) { lamp_at = s.substring(5).toInt(); lamp_set(); Serial.printf("lamp moved %d us\n", lamp_at); }
  else if (s == "fresh") { set_.fresh = !set_.fresh; Serial.printf("fresh %d\n", set_.fresh); }
  else if (s == "gap" && lamp) { ledc_timer_pause(LEDC_HIGH_SPEED_MODE, LEDC_TIMER_0); gap_end = millis() + 3007; Serial.println("signal gap"); }
  else if (s == "sim") { use_pin(SIM_PIN); Serial.println("using the built-in 60 Hz test signal"); }
  else if (s == "real") { lamp = false; sim_hz = 60; gap_end = 0; ledc_timer_resume(LEDC_HIGH_SPEED_MODE, LEDC_TIMER_0); ledcDetachPin(LED_PIN); pinMode(LED_PIN, OUTPUT); use_pin(SYNC_PIN); Serial.println("using the projector's signal"); }
  else if (s == "status") status();
  else Serial.println("commands: follow on|off, shift <us>, width <us>, swap, wifi on|off, sim, real, status, lamp, lamp48, lamp <us>, gap");
}

static void jumpers() {
  static const int pins[3] = {LATER_PIN, EARLIER_PIN, SWAP_PIN};
  static uint32_t since[3], next[3];
  uint32_t ms = millis();
  for (int i = 0; i < 3; i++) {
    if (digitalRead(pins[i])) { since[i] = 0; continue; }
    if (!since[i]) { since[i] = ms ? ms : 1; next[i] = ms + 40; }
    if (!next[i] || (int32_t)(ms - next[i]) < 0) continue;
    if (i == 2) { set_.swap = !set_.swap; next[i] = 0; }
    else { tuned_shift() += i == 0 ? 250 : -250; next[i] = ms + 500; }
    changed();
  }
}

void setup() {
  Serial.begin(115200);
  events = xQueueCreate(16, sizeof(Event));
  pinMode(LED_PIN, OUTPUT);
  for (int p : {LATER_PIN, EARLIER_PIN, SWAP_PIN}) pinMode(p, INPUT_PULLUP);
  prefs.begin("bridge");
  set_.shift = prefs.getInt("shift", set_.shift);
  set_.width = prefs.getInt("width", set_.width);
  set_.swap = prefs.getBool("swap", set_.swap);
  set_.follow = prefs.getBool("follow", set_.follow);
  set_.follow_shift = prefs.getInt("fshift", set_.follow_shift);
  seen_period = prefs.getDouble("period", 0);
  Serial.println("\nHW40ES 3D bridge");
  if (seen_period > 0) Serial.printf("last projector signal: %.3f us = %.4f Hz\n", seen_period, 1e6 / seen_period);
  bt_ok = bt_start();
  use_pin(SYNC_PIN);
  web.on("/", HTTP_GET, []() { wifi_used = millis(); web.send_P(200, "text/html", PAGE); });
  web.on("/api", handle_api);
  web.onNotFound([]() { web.send(404, "text/plain", "not found"); });
  status();
  enableLoopWDT();                                         // restarts the board if loop() hangs for 5 seconds
}

void loop() {
  static uint32_t next_clock = 0, next_beacon = 0, next_status = 0;
  static String line;
  int64_t now = esp_timer_get_time();
  uint32_t ms = millis();

  if (edge_head - edge_tail > 60) edge_tail = edge_head - 60;
  while (edge_tail != edge_head) {
    int64_t e = edges[edge_tail % 64]; edge_tail++;
    if (e & 1) lock_.rising(e >> 1);
    high_.edge(e >> 1, e & 1);
  }

  if (bt_ok && (int32_t)(ms - next_clock) >= 0) {        // uneven spacing, so the readings fall on all phases
    next_clock = ms + 60 + random(20);
    delayMicroseconds(random(1000));
    uint8_t p[3] = {0, 0, 0};
    Event e;
    int64_t t0 = esp_timer_get_time();
    if (hci(5, 0x07, p, 3, &e) == 0 && e.len >= 12) {
      int64_t t1 = esp_timer_get_time();
      uint32_t clk; memcpy(&clk, e.data + 8, 4);
      btclk.add(t0, t1, clk & 0x0FFFFFFF);
    }
  }

  if (bt_ok && (int32_t)(ms - next_beacon) >= 0) {
    next_beacon = ms + 80;
    now = esp_timer_get_time();
    Beacon b = Beacon::clear();
    update_use();
    if (lock_.locked(now) && btclk.ready()) b = shutter.make(now, lock_, btclk, use_);
    else { shutter.stop(); if (btclk.ready()) b = shutter.clear(now, btclk); }
    if (send_beacon(b)) beacons++;
  }

  Event e;
  while (xQueueReceive(events, &e, 0) == pdTRUE) other_event(e);
  if (train_ended) { train_ended = false; start_train(); }
  if (hci_errors > 5) { Serial.println("Bluetooth controller stopped answering, restarting"); delay(100); ESP.restart(); }

  if (wifi_on) {
    web.handleClient();
    if (millis() - wifi_used > WIFI_MS || (wifi_off_at && (int32_t)(millis() - wifi_off_at) >= 0)) wifi(false);
  }
  if (gap_end && (int32_t)(millis() - gap_end) >= 0) { gap_end = 0; ledc_timer_resume(LEDC_HIGH_SPEED_MODE, LEDC_TIMER_0); }
  jumpers();
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { if (line.length()) command(line); line = ""; }
    else if (line.length() < 40) line += c;
  }
  if (save_at && (int32_t)(ms - save_at) >= 0) {
    save_at = 0;
    prefs.putInt("shift", set_.shift); prefs.putInt("width", set_.width); prefs.putBool("swap", set_.swap);
    prefs.putBool("follow", set_.follow); prefs.putInt("fshift", set_.follow_shift);
    Serial.println("saved");
  }
  if (sync_pin == SYNC_PIN && lock_.locked(now) && lock_.count() == SyncLock::N && fabs(lock_.period() - seen_period) > 5) {
    seen_period = lock_.period();
    prefs.putDouble("period", seen_period);
  }
  if ((int32_t)(ms - next_status) >= 0) { next_status = ms + 5000; status(); }
  if (!lamp) digitalWrite(LED_PIN, lock_.locked(now) ? HIGH : (ms / 700) & 1);
  delay(1);
}
