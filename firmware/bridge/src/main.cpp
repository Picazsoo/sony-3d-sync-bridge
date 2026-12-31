// SPDX-License-Identifier: GPL-2.0-or-later
// HW40ES 3D bridge: reads the projector's 3D SYNC and drives Bluetooth 3D glasses, all on one ESP32.
//
//   RJ-45 pin 4 (EMIT_SYNC) -> 1 kOhm -> GPIO27      RJ-45 pin 7/8 -> GND
//   RJ-45 pin 3 (EMIT_DET)  -> ~200 Ohm -> GND       RJ-45 pins 1/2 carry 12.9 V: never connect them here
//                              or -> ~200 Ohm -> GPIO18 instead of GND: then the button can change between the cable and the projector's
//                              own infrared while the cable stays in. GPIO18 only pulls down or lets go, it is never driven high.
//
// Tuning page (off by default, not tried with glasses yet): send "wifi on" over serial, join "HW40ES-3D" (password
// "3dglasses") and open http://192.168.4.1. Wi-Fi shares the radio with the glasses' broadcast, so it turns itself
// off 10 minutes after the last use.
// Without a PC: touch one of these pins to GND with a jumper wire (hold to repeat):
//   GPIO25 = lenses open later, GPIO32 = earlier (250 us steps), GPIO4 = swap the eyes when let go, held for 2 s: 2D and back,
//   touched twice: cable or the projector's own infrared (needs the resistor on GPIO18)
// 2D mode ("2d on", "2d off"): both lenses open for the same eye's picture. "swap" then takes the other eye's. Starts off. Only for
// Bluetooth: our own infrared output stays 3D.
// Serial (115200): follow on|off, shift <us>, width <us>, swap, wifi on|off, sim, real, status. Settings are kept in flash.
// follow on (default): each lens is open as long as the projector's 3D Glasses Bri'ness menu says, read from the sync's high
// time. follow off, or no plausible high time: fixed, open for <width>. Each mode has its own shift; pins and commands change
// the one in use.
// Desk test without a projector: "lamp" (60 Hz) or "lamp48" flashes the LED only while the left lens should be open, so
// through the glasses the left eye sees it and the right eye does not. "lamp <us>" moves the flash, "gap" interrupts the
// signal for 3 s. "real" ends it. Not kept in flash.
// LED (GPIO2): on = locked to the projector, slow blink = no 3D signal (lenses stay open), fast flicker = signal lost, going on
// without it for a moment, one short flash every 5 s = asleep.
// After 5 minutes without a signal, test, command or button the bridge stops all Bluetooth, so that the glasses can switch themselves
// off. A signal, a button or any command but "status" starts it again. "sleep <minutes>" sets the time, 0 = never; "sleep now" tries it.
// Without the cable the projector sends its own infrared, and a photodiode can take the timing from that: BPW34 cathode -> 3V3,
// anode -> GPIO33 and 10 kOhm to GND. It is optional, as is the cable: "source auto" (default) uses the cable while it carries a sync, else the photodiode;
// "source cable" or "source ir" fixes it. Our own infrared output is silent while the photodiode is in use. "ir loop" feeds our codes
// back in through the chip, a test without any wiring; "real" ends it.
// "emitter cable" (default) pulls DET down, so the projector sends its sync to the cable and stops its infrared. "emitter projector" lets go
// of it, as if the cable were unplugged. The source then follows by itself. Kept in flash. With the resistor on GND it changes nothing.
// GPIO26 sends Sony's infrared codes at the same time, for infrared glasses: high = LEDs on, through a transistor (never an LED
// straight on the pin). Commands: ir on|off, ir shift <us> (own shift from the sync's rising edge, 13 = as measured on the
// projector's own infrared), ir test (codes at 59.94 Hz without a projector, until "ir on", "ir off" or restart).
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
#include "soc/gpio_sig_map.h"
#include "driver/ledc.h"
#include "driver/rmt.h"
#include "driver/timer.h"
#include "soc/rmt_struct.h"
#include "ir_in.h"
#include "ir_out.h"
#include "page.h"
#include "sleep.h"
#include "sync_lock.h"
#include "touch.h"

extern "C" bool btInUse() { return true; }      // keep the controller's memory

static const int SYNC_PIN = 27, SIM_PIN = 14, LED_PIN = 2;
static const int LATER_PIN = 25, EARLIER_PIN = 32, SWAP_PIN = 4, IR_PIN = 26;
static const int DET_PIN = 18;                          // open drain. Not a pin that the chip reads at reset
#ifndef LIGHT_GPIO
#define LIGHT_GPIO 33                                   // photodiode, optional
#endif
static const int LIGHT_PIN = LIGHT_GPIO;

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

// ---------------------------------------------------------------- infrared output
static const rmt_channel_t IR_CH = RMT_CHANNEL_0;
static IrSender ir;
static bool ir_on = true, ir_test = false, ir_ok = false;
static int32_t ir_shift = 13;                          // measured on the HW40ES: 12 us at 60 Hz, 15 us at 24p
static int64_t ir_test_from = 0;

// Runs on the main loop's core, so the Bluetooth controller on the other one is not held up. Takes a few us per cycle.
static bool IRAM_ATTR on_ir_timer(void *) {
  IrSender::Todo d = ir.due(esp_timer_get_time());
  if (d.send) {
    for (int i = 1; i <= IrFrame::PULSES; i++) RMTMEM.chan[IR_CH].data32[i].val = d.send->item[i];
    RMT.conf_ch[IR_CH].conf1.mem_rd_rst = 1;
    RMT.conf_ch[IR_CH].conf1.mem_rd_rst = 0;
    int64_t wait = d.start - esp_timer_get_time();
    if (wait < 1) wait = 1;
    RMTMEM.chan[IR_CH].data32[0].val = (uint32_t)wait | (uint32_t)IrFrame::PULSE << 16 | 1u << 31;
    RMT.conf_ch[IR_CH].conf1.tx_start = 1;
  }
  int64_t in = d.wake - esp_timer_get_time();
  if (in < 20) in = 20;
  timer_group_set_alarm_value_in_isr(TIMER_GROUP_0, TIMER_0, timer_group_get_counter_value_in_isr(TIMER_GROUP_0, TIMER_0) + in);
  return false;
}

static bool ir_start() {
  rmt_config_t c = RMT_DEFAULT_CONFIG_TX((gpio_num_t)IR_PIN, IR_CH);       // 80 MHz / 80 = 1 us, low when idle
  timer_config_t t = {};
  t.divider = 80; t.counter_dir = TIMER_COUNT_UP; t.alarm_en = TIMER_ALARM_EN; t.auto_reload = TIMER_AUTORELOAD_DIS;
  return rmt_config(&c) == ESP_OK && timer_init(TIMER_GROUP_0, TIMER_0, &t) == ESP_OK &&
         timer_set_counter_value(TIMER_GROUP_0, TIMER_0, 0) == ESP_OK &&
         timer_set_alarm_value(TIMER_GROUP_0, TIMER_0, IrSender::IDLE) == ESP_OK &&
         timer_isr_callback_add(TIMER_GROUP_0, TIMER_0, on_ir_timer, nullptr, ESP_INTR_FLAG_IRAM) == ESP_OK &&
         timer_start(TIMER_GROUP_0, TIMER_0) == ESP_OK;
}

// ---------------------------------------------------------------- infrared input (photodiode)
// The RMT unit times every pulse by itself and reports after 450 us of silence, so a late interrupt moves the whole code by a few
// us but never garbles it.
static const rmt_channel_t RX_CH = RMT_CHANNEL_4;       // with the memory of channel 5: 128 pulses
static const uint32_t RX_END = 1u << 13, RX_ERR = 1u << 14;
struct Burst { int64_t t; uint32_t item[IrLight::MAX]; uint8_t n; bool over; };
static volatile Burst bursts[24];
static volatile uint32_t burst_head = 0, rx_errors = 0;
static volatile bool rx_rest = false;                   // too many pulses at once: the receiver rests until the main loop starts it again
static uint32_t burst_tail = 0;
static bool rx_ok = false, rx_loop = false;

static void IRAM_ATTR rx_again() {
  RMT.conf_ch[RX_CH].conf1.mem_wr_rst = 1;
  RMT.conf_ch[RX_CH].conf1.mem_wr_rst = 0;
  RMT.conf_ch[RX_CH].conf1.mem_owner = 1;
  RMT.conf_ch[RX_CH].conf1.rx_en = 1;
}

static void IRAM_ATTR on_light(void *) {
  int64_t t = esp_timer_get_time();
  uint32_t st = RMT.int_st.val;
  if (!(st & RX_END)) { RMT.int_clr.val = st; return; }
  RMT.conf_ch[RX_CH].conf1.rx_en = 0;
  RMT.int_clr.val = st;
  {
    volatile Burst &b = bursts[burst_head % 24];
    int n = 0; bool over = true;
    for (; n < IrLight::MAX; n++) {
      uint32_t v = RMTMEM.chan[RX_CH].data32[n].val;
      b.item[n] = v;
      if (!(v & 0x7FFF) || !(v >> 16 & 0x7FFF)) { n++; over = false; break; }
    }
    b.t = t; b.n = n; b.over = over;
    burst_head = burst_head + 1;
  }
  rx_again();
}

static void rx_from(int pin) { PIN_INPUT_ENABLE(GPIO_PIN_MUX_REG[pin]); gpio_matrix_in(pin, RMT_SIG_IN0_IDX + RX_CH, false); }

static bool rx_start() {
  rmt_config_t c = RMT_DEFAULT_CONFIG_RX((gpio_num_t)LIGHT_PIN, RX_CH);     // 1 us per count; shorter than 1.25 us is ignored
  c.mem_block_num = 2;
  c.rx_config.idle_threshold = IrLight::QUIET;
  static rmt_isr_handle_t handle;
  if (rmt_config(&c) != ESP_OK) return false;
  if (LIGHT_PIN < 34) gpio_pulldown_en((gpio_num_t)LIGHT_PIN);              // quiet with nothing connected. 34 to 39 have no such resistor
  return rmt_isr_register(on_light, nullptr, ESP_INTR_FLAG_IRAM, &handle) == ESP_OK &&
         rmt_set_rx_intr_en(RX_CH, true) == ESP_OK && rmt_rx_start(RX_CH, true) == ESP_OK;
}

// The last change was 450 us before the report; the pulses are counted back from there.
static void unpack(const volatile Burst &b, IrLight &l) {
  l.clear();
  int64_t t = b.t - IrLight::QUIET;
  for (int i = 0; i < b.n; i++) t -= (b.item[i] & 0x7FFF) + (b.item[i] >> 16 & 0x7FFF);
  for (int i = 0; i < b.n; i++) for (int h = 0; h < 2; h++) {
    uint32_t v = b.item[i] >> 16 * h; int32_t d = v & 0x7FFF;
    if (!d) break;
    if (v & 0x8000) l.add(t, d);
    t += d;
  }
  l.over = l.over || b.over;
}

// ---------------------------------------------------------------- checks of the wiring
// "light": for 20 minutes the LED shows every flash that reaches the photodiode, such as a remote control's. Then back to normal.
static bool light_test = false, light_self = false;
static uint32_t light_from, light_last, light_pulses, light_bursts, light_long, light_errors;

static void light_begin() { light_test = true; light_from = millis(); light_last = light_from - 1000; light_errors = rx_errors; light_pulses = light_bursts = light_long = 0; }

static void light_loop(uint32_t ms) {
  static uint32_t printed = 0; static bool news = false; static int high = 0;
  if ((int32_t)(ms - light_from) < 0) return;
  if (rx_errors != light_errors) { light_long += rx_errors - light_errors; light_errors = rx_errors; light_last = ms; }
  bool on = digitalRead(LIGHT_PIN);
  high = on ? high + 1 : 0;
  if (on) light_last = ms;
  if (ms - light_last < 5) news = true;
  digitalWrite(LED_PIN, ms - light_last < 80);
  if (news && ms - printed >= 250) {
    Serial.printf("light: after %.1f s, so far %u flashes with %u pulses, %u long ones%s\n", (ms - light_from) / 1e3, light_bursts, light_pulses, light_long,
                  high > 100 ? ", ALWAYS ON: photodiode reversed, shorted or in bright light" : "");
    printed = ms; news = false;
  }
  if (light_self) {                                        // like a remote control: 9 ms, then 0.6 ms with pauses, every 110 ms
    static int64_t next = 0; static int step = 0; int64_t now = esp_timer_get_time();
    if (now >= next) { bool lit = step % 2 == 0; ledcWrite(4, lit ? 85 : 0); next = now + (step == 0 ? 9000 : step == 1 ? 4500 : lit ? 600 : step >= 65 ? 40000 : 1000); step = step >= 65 ? 0 : step + 1; }
    if ((int32_t)(ms - light_from) > 10000) { light_self = false; ledcDetachPin(SIM_PIN); pinMode(SIM_PIN, INPUT); rx_from(LIGHT_PIN); light_test = false; Serial.println("light self-test over"); }
  }
  if ((int32_t)(ms - light_from) > 20 * 60000) { light_test = false; Serial.println("light test over, back to normal"); }
}

// "pins": looks for shorts with nothing but the chip's weak pull resistors, then restarts. Network cable unplugged.
static void check_pins() {
  static const int pins[] = {SYNC_PIN, LIGHT_PIN, SWAP_PIN, LATER_PIN, EARLIER_PIN, IR_PIN, SIM_PIN, DET_PIN};
  static const int N = sizeof(pins) / sizeof(*pins);
  int bad = 0; bool stuck[N] = {};
  auto low = [](int p) { return p == LIGHT_PIN; };                          // the photodiode's 10 kOhm holds it low
  for (int i = 0; i < N; i++) pinMode(pins[i], INPUT_PULLDOWN);
  delay(5);
  for (int i = 0; i < N; i++) if (digitalRead(pins[i])) { stuck[i] = true; bad++; Serial.printf("pins: GPIO%d is held high\n", pins[i]); }
  for (int i = 0; i < N; i++) {                                             // one up, the others down: a short makes two read alike
    pinMode(pins[i], INPUT_PULLUP); delay(5);
    bool up = digitalRead(pins[i]);
    if (low(pins[i])) Serial.printf("pins: GPIO%d %s\n", pins[i], up ? "is not held low: no 10 kOhm to GND" : "is held low, as by its 10 kOhm");
    else if (!up) { bad++; Serial.printf("pins: GPIO%d is held low\n", pins[i]); }
    for (int j = 0; j < N; j++) if (j != i && !stuck[j] && digitalRead(pins[j])) { bad++; Serial.printf("pins: GPIO%d and GPIO%d are joined\n", pins[i], pins[j]); }
    pinMode(pins[i], INPUT_PULLDOWN); delay(2);
  }
  Serial.printf("pins: %d problems, restarting\n", bad); Serial.flush();
  ESP.restart();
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
  // Without a name the controller crashes as soon as any phone or PC nearby asks for it
  uint8_t name[248] = "HW40ES 3D";
  ok &= step("Write_Local_Name", hci(3, 0x13, name, sizeof(name)));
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
static Inputs inputs;                                   // cable (GPIO27 or the test signal) and photodiode
static Input &cable_ = inputs.cable;
static IrInput &light_ = inputs.light;
static Source &source_ = inputs.source;
static Input &in() { return inputs.in(); }              // the one in use
static BtClock btclk;
static Shutter shutter;
static Settings set_, use_;                             // what was set, and what is in use now
static Preferences prefs;
static uint32_t answer_from = 0; static bool answering = false;      // the LED shows what was changed
static Answer answer_ = TO_3D;
static uint32_t save_at = 0, beacons = 0;
static double seen_period = 0;                          // last projector signal, kept in flash for reading later
static bool bt_ok = false;
static Sleeper sleeper;
// Turning the broadcast off makes the controller crash, so the bridge restarts and leaves Bluetooth off. This word survives a restart.
static const uint32_t STAY_ASLEEP = 0x51EE9A5E;
RTC_NOINIT_ATTR static uint32_t after_restart;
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
  Settings u = lens_times(set_, inputs.locked(now) ? in().high.value(now) : 0, inputs.locked(now) ? in().lock.period() : 16683.5);
  bool moved = u.shift != use_.shift || u.width != use_.width || u.swap != use_.swap;
  use_ = u;
  if (moved && lamp) lamp_set();
}

// Hands the present timing to the infrared output. Without a lock, or if this is not called for half a second, it falls silent.
static void update_ir() {
  int64_t now = esp_timer_get_time();
  IrFrame f;
  while (ir_test && now - ir_test_from > 200000) ir_test_from += 33367;       // two cycles; IrSender only looks 200 cycles ahead
  int64_t until = inputs.send_until(now, sync_pin == SIM_PIN);
  if (ir_test) f.make((double)ir_test_from, 16683.5, 7283, 0, set_.swap && !rx_loop, now + 500000);
  else if (ir_on && now < until) f.make(cable_.lock.edge(), cable_.lock.period(), use_.width, ir_shift, use_.swap, until);
  if (f.on || ir.on()) ir.put(f);
}

// The shift that pins, page and commands change: the one in use. Without a signal, that of the mode that was set.
static int32_t &tuned_shift() {
  bool fixed = !set_.follow || (inputs.locked(esp_timer_get_time()) && !use_.room);
  return fixed ? set_.shift : set_.follow_shift;
}

static void changed() {
  set_.width = constrain(set_.width, 500, 15000);
  int32_t p = in().lock.count() > 8 ? (int32_t)lround(in().lock.period()) : 16683;       // keep the shift within one cycle
  int32_t &shift = tuned_shift();
  while (shift < 0) shift += p;
  while (shift >= p) shift -= p;
  update_use();
  save_at = millis() + 3000;
  Serial.printf("follow %d with shift %d us | fixed: shift %d us, width %d us | swap %d\n", set_.follow, (int)set_.follow_shift,
                (int)set_.shift, (int)set_.width, set_.swap);
}

static void flat(bool on) {
  if (on == set_.flat) return;
  set_.flat = on; update_use();
  answering = true; answer_from = millis(); answer_ = on ? TO_2D : TO_3D;
  Serial.println(on ? "2D: both eyes see the same picture" : "3D");
}

// Pull DET down: the projector takes the bridge for an emitter and sends its sync to the cable. Let go: it uses its own infrared.
static void det(bool projector) {
  inputs.released = projector;
  digitalWrite(DET_PIN, projector ? HIGH : LOW);         // open drain: HIGH = let go
}

static void emitter(bool projector) {
  if (projector != inputs.released) { det(projector); save_at = millis() + 3000; }
  answering = true; answer_from = millis(); answer_ = projector ? TO_INFRARED : TO_CABLE;
  Serial.println(projector ? "emitter projector: its own infrared, as without the cable" : "emitter cable: the projector sends its sync to the bridge");
}

// In 2D this chooses the picture and leaves the 3D order alone
static void swap() {
  if (!set_.flat) { set_.swap = !set_.swap; changed(); return; }
  set_.other = !set_.other; update_use();
  Serial.printf("2D with the %s eye's picture\n", set_.other ? "other" : "first");
}

static void use_pin(int pin) {
  detachInterrupt(sync_pin);
  sync_pin = pin;
  cable_.reset(); shutter.stop();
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
                "follow %d shift %d, fixed shift %d width %d, swap %d, %s | wifi %d, heap %u\n",
                sleeper.asleep ? "BT asleep" : bt_ok ? "BT ok" : "BT FAILED", inputs.locked(now) ? "LOCKED" : "no lock", in().lock.period(), in().lock.rms(),
                in().lock.count(), in().lock.restarts, in().lock.steps, btclk.spread() / 2, btclk.conflicts, in().high.value(now),
                use_.room ? "following it" : "fixed", shutter.at, shutter.open, shutter.grids,
                beacons, hci_errors, set_.follow, (int)set_.follow_shift, (int)set_.shift, (int)set_.width, set_.swap, set_.flat ? "2D" : "3D", WiFi.getMode() != WIFI_OFF, ESP.getFreeHeap());
  Serial.printf("infrared %s, %s, shift %d us, frames %u, skipped %u\n", !ir_ok ? "FAILED" : ir_test ? "TEST" : ir_on ? "on" : "off",
                ir.on() ? "sending" : "silent", (int)ir_shift, ir.frames, ir.skipped);
  static const char *const names[] = {"auto", "cable", "ir"};
  char share[24] = "no lock";
  if (light_.share() >= 0) snprintf(share, sizeof(share), "%d %% received", light_.share());
  Serial.printf("up %.0f s, last restart: %d (1 power, 3 or 4 software, 9 low voltage) | GPIO%d %d\n", esp_timer_get_time() / 1e6, (int)esp_reset_reason(), LIGHT_PIN, digitalRead(LIGHT_PIN));
  Serial.printf("source %s, using %s%s | photodiode %s: %s, %d codes/s, unread pulses %u, overflows %u\n", names[source_.mode],
                sync_pin == SIM_PIN ? "the test signal" : source_.ir ? "infrared" : "the cable", inputs.carrying(now) ? ", carrying on without it" : "",
                !rx_ok ? "FAILED" : inputs.fitted ? "ok" : "never heard", share, light_.rate(), light_.bad, rx_errors);
  Serial.printf("emitter %s, GPIO%d reads %d\n", inputs.released ? "projector" : "cable", DET_PIN, digitalRead(DET_PIN));
  if (rx_loop && light_.lock.locked(now)) {              // the codes start at ir_test_from; the virtual edge belongs 13 us before
    double x = light_.lock.edge() + IrInput::OPEN - (double)ir_test_from; x -= floor(x / 16683.5 + 0.5) * 16683.5;
    Serial.printf("ir loop: received %.0f us late, open for %.0f us\n", x, light_.high.value(now) + IrInput::CLOSE - IrInput::OPEN);
  }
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
    if (web.hasArg("swap")) swap();
    if (web.hasArg("flat")) flat(!set_.flat);
    if (web.hasArg("off")) wifi_off_at = millis() + 500;
    else changed();
  }
  char b[360];
  snprintf(b, sizeof(b), "{\"bt\":%s,\"locked\":%s,\"period\":%.3f,\"jitter\":%.1f,\"errors\":%u,\"shift\":%d,\"width\":%d,\"swap\":%s,"
           "\"follow\":%s,\"following\":%s,\"flat\":%s}",
           bt_ok ? "true" : "false", inputs.locked(esp_timer_get_time()) ? "true" : "false", in().lock.period(), in().lock.rms(),
           hci_errors, (int)tuned_shift(), (int)(use_.room ? use_.width : set_.width), set_.swap ? "true" : "false",
           set_.follow ? "true" : "false", use_.room ? "true" : "false", set_.flat ? "true" : "false");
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
  if (s != "status") sleeper.touch();
  if (s == "sleep now") { sleeper.now(); Serial.println("sleep now, unless there is a signal, a test or Wi-Fi"); }
  else if (s.startsWith("sleep ") && isdigit(s[6])) {
    sleeper.minutes = constrain((int)s.substring(6).toInt(), 0, Sleeper::MOST); save_at = millis() + 3000;
    Serial.printf(sleeper.minutes ? "sleep after %d minutes without a signal\n" : "never sleep\n", sleeper.minutes);
  }
  else if (s.startsWith("shift ")) { tuned_shift() = s.substring(6).toInt(); changed(); }
  else if (s == "follow on" || s == "follow off") { set_.follow = s == "follow on"; changed(); }
  else if (s.startsWith("width ")) { set_.width = s.substring(6).toInt(); changed(); }
  else if (s == "swap") swap();
  else if (s == "2d on" || s == "2d off") flat(s == "2d on");
  else if (s == "ir on" || s == "ir off") { ir_on = s == "ir on"; if (rx_loop) command("real"); ir_test = false; update_ir(); save_at = millis() + 3000; Serial.printf("infrared %s\n", ir_on ? "on" : "off"); }
  else if (s.startsWith("ir shift ")) { ir_shift = constrain((int)s.substring(9).toInt(), -8000, 8000); update_ir(); save_at = millis() + 3000; Serial.printf("infrared shift %d us\n", (int)ir_shift); }
  else if (s == "ir test") { ir_test = true; ir_test_from = esp_timer_get_time(); update_ir(); Serial.println("infrared test at 59.94 Hz, end it with ir on or ir off"); }
  else if (s == "source auto" || s == "source cable" || s == "source ir") {
    if (rx_loop) command("real");
    source_.mode = s.endsWith("auto") ? Source::AUTO : s.endsWith("cable") ? Source::CABLE : Source::IR;
    save_at = millis() + 3000; Serial.println(s);
  }
  else if (s == "emitter cable" || s == "emitter projector") emitter(s.endsWith("projector"));
  else if (s == "ir loop") {                             // our own codes back in through the chip, no wire needed. Not kept in flash
    if (sync_pin != SYNC_PIN) command("real");
    rx_loop = true; rx_from(IR_PIN); light_.reset(); command("ir test");
  }
  else if (s == "light") { command("real"); light_begin(); Serial.println("light test: the LED shows every flash on the photodiode, for 20 minutes"); }
  else if (s == "light self") {                           // the same without a remote: a 38 kHz signal through the chip, for 10 seconds
    command("real"); ledcSetup(4, 38000, 8); ledcAttachPin(SIM_PIN, 4); rx_from(SIM_PIN); light_begin(); light_self = true; Serial.println("light self-test");
  }
  else if (s == "pins") check_pins();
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
  else if (s == "real") { light_test = false; if (light_self) { light_self = false; rx_from(LIGHT_PIN); } if (rx_loop) { rx_loop = source_.ir = false; ir_test = false; update_ir(); rx_from(LIGHT_PIN); light_.reset(); inputs.sending(esp_timer_get_time()); } lamp = false; sim_hz = 60; gap_end = 0; ledc_timer_resume(LEDC_HIGH_SPEED_MODE, LEDC_TIMER_0); ledcDetachPin(LED_PIN); pinMode(LED_PIN, OUTPUT); use_pin(SYNC_PIN); Serial.println("using the projector's signal"); }
  else if (s == "status") status();
  else Serial.println("commands: follow on|off, shift <us>, width <us>, swap, 2d on|off, ir on|off, ir shift <us>, ir test, ir loop, source auto|cable|ir, emitter cable|projector, light, pins, sleep <minutes>|now, wifi on|off, sim, real, status, lamp, lamp48, lamp <us>, gap");
}

static void jumpers() {
  static Stepper later, earlier; static Touch wire;
  uint32_t ms = millis();
  bool asleep = sleeper.asleep;
  Stepper::Act l = later.step(ms, !digitalRead(LATER_PIN), asleep), e = earlier.step(ms, !digitalRead(EARLIER_PIN), asleep);
  Touch::Act a = wire.step(ms, !digitalRead(SWAP_PIN), asleep);
  if (l != Stepper::NONE || e != Stepper::NONE || a != Touch::NONE) sleeper.touch();
  if (l == Stepper::STEP) { tuned_shift() += 250; changed(); }
  if (e == Stepper::STEP) { tuned_shift() -= 250; changed(); }
  if (a == Touch::SHORT) swap();
  if (a == Touch::HOLD) flat(!set_.flat);
  if (a == Touch::DOUBLE) emitter(!inputs.released);
}

static void save() {
  save_at = 0;
  prefs.putInt("shift", set_.shift); prefs.putInt("width", set_.width); prefs.putBool("swap", set_.swap);
  prefs.putBool("follow", set_.follow); prefs.putInt("fshift", set_.follow_shift);
  prefs.putBool("ir", ir_on); prefs.putInt("irshift", ir_shift);
  prefs.putInt("source", source_.mode);
  prefs.putBool("diode", inputs.fitted);
  prefs.putBool("release", inputs.released);
  prefs.putInt("sleep", sleeper.minutes);
  Serial.println("saved");
}

static void sleep_or_wake(uint32_t ms) {
  bool busy = wifi_on || light_test || lamp || rx_loop || ir_test || sync_pin == SIM_PIN;
  Sleeper::Act a = sleeper.step(ms, inputs.locked(esp_timer_get_time()), busy);
  if (a == Sleeper::SLEEP) {
    if (save_at) save();
    Serial.println("no 3D signal: Bluetooth off until it returns"); Serial.flush();
    after_restart = STAY_ASLEEP;
    ESP.restart();
  }
  if (a == Sleeper::WAKE) {
    int64_t t = esp_timer_get_time();
    hci_errors = 0; train_ended = false;
    bt_ok = bt_start();
    Serial.printf("awake, Bluetooth %s after %d ms\n", bt_ok ? "on" : "FAILED", (int)((esp_timer_get_time() - t) / 1000));
    if (!bt_ok) { Serial.flush(); ESP.restart(); }        // starts awake
  }
}

void setup() {
  sleeper.asleep = esp_reset_reason() == ESP_RST_SW && after_restart == STAY_ASLEEP;
  after_restart = 0;
  digitalWrite(IR_PIN, LOW); pinMode(IR_PIN, OUTPUT); digitalWrite(IR_PIN, LOW);     // infrared LEDs off before anything else
  prefs.begin("bridge");
  digitalWrite(DET_PIN, HIGH); pinMode(DET_PIN, OUTPUT_OPEN_DRAIN); det(prefs.getBool("release", false));     // early, also when asleep: the sync must be able to wake us
  Serial.begin(115200);
  events = xQueueCreate(16, sizeof(Event));
  pinMode(LED_PIN, OUTPUT);
  for (int p : {LATER_PIN, EARLIER_PIN, SWAP_PIN}) pinMode(p, INPUT_PULLUP);
  set_.shift = prefs.getInt("shift", set_.shift);
  set_.width = prefs.getInt("width", set_.width);
  set_.swap = prefs.getBool("swap", set_.swap);
  set_.follow = prefs.getBool("follow", set_.follow);
  set_.follow_shift = prefs.getInt("fshift", set_.follow_shift);
  seen_period = prefs.getDouble("period", 0);
  Serial.println("\nHW40ES 3D bridge");
  if (seen_period > 0) Serial.printf("last projector signal: %.3f us = %.4f Hz\n", seen_period, 1e6 / seen_period);
  ir_on = prefs.getBool("ir", ir_on);
  ir_shift = prefs.getInt("irshift", ir_shift);
  inputs.fitted = prefs.getBool("diode", false);
  source_.mode = (Source::Mode)constrain(prefs.getInt("source", Source::AUTO), 0, 2);
  sleeper.minutes = constrain(prefs.getInt("sleep", sleeper.minutes), 0, Sleeper::MOST);
  ir_ok = ir_start();
  rx_ok = rx_start();
  if (!sleeper.asleep) bt_ok = bt_start();
  use_pin(SYNC_PIN);
  web.on("/", HTTP_GET, []() { wifi_used = millis(); web.send_P(200, "text/html", PAGE); });
  web.on("/api", handle_api);
  web.onNotFound([]() { web.send(404, "text/plain", "not found"); });
  status();
  enableLoopWDT();                                         // restarts the board if loop() hangs for 5 seconds
}

void loop() {
  static uint32_t next_clock = 0, next_beacon = 0, next_status = 0, next_ir = 0;
  static String line;
  int64_t now = esp_timer_get_time();
  uint32_t ms = millis();

  if (edge_head - edge_tail > 60) edge_tail = edge_head - 60;
  while (edge_tail != edge_head) {
    int64_t e = edges[edge_tail % 64]; edge_tail++;
    inputs.edge(e >> 1, e & 1);
  }

  inputs.loop = rx_loop;
  if (ir.on()) inputs.sending(now);
  // Memory full: a remote control or noise. The error is not an interrupt, because it would come again and again until the watchdog
  // restarts the chip. The receiver rests for 5 ms and starts afresh.
  static uint32_t rest_from = 0;
  if (!rx_rest && RMT.int_raw.val & RX_ERR) { RMT.conf_ch[RX_CH].conf1.rx_en = 0; rx_errors = rx_errors + 1; rx_rest = true; rest_from = ms; }
  if (rx_rest && ms - rest_from >= 5) { rx_rest = false; RMT.conf_ch[RX_CH].conf1.rx_en = 0; RMT.int_clr.val = RX_ERR; rx_again(); }
  if (burst_head - burst_tail > 20) burst_tail = burst_head - 20;
  while (burst_tail != burst_head) {
    IrLight l; unpack(bursts[burst_tail % 24], l); burst_tail++;
    if (light_test) { light_bursts++; light_pulses += l.n; light_last = ms; }
    bool known = inputs.fitted;
    inputs.burst(l, now, sync_pin == SIM_PIN);
    if (inputs.fitted && rx_loop) inputs.fitted = known;                    // heard inside the chip, not by a photodiode
    if (inputs.fitted && !known) save_at = ms + 3000;
  }
  if (inputs.step(now, sync_pin == SIM_PIN)) Serial.printf("source: %s\n", source_.ir ? "infrared" : "cable");

  sleep_or_wake(ms);
  if (!bt_ok) next_clock = next_beacon = ms;             // they would be too old after weeks asleep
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
    if (inputs.locked(now) && btclk.ready()) b = shutter.make(now, in().lock, btclk, use_);
    else { shutter.stop(); if (btclk.ready()) b = shutter.clear(now, btclk); }
    if (send_beacon(b)) beacons++;
  }

  if (ir_ok && (int32_t)(ms - next_ir) >= 0) { next_ir = ms + 40; update_use(); update_ir(); }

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
  if (save_at && (int32_t)(ms - save_at) >= 0) save();
  if (sync_pin == SYNC_PIN && inputs.locked(now) && in().lock.count() == SyncLock::N && fabs(in().lock.period() - seen_period) > 5) {
    seen_period = in().lock.period();
    prefs.putDouble("period", seen_period);
  }
  if ((int32_t)(ms - next_status) >= 0) { next_status = ms + 5000; status(); }
  if (light_test) light_loop(ms);
  else if (answering && !lamp) { int v = answer(ms - answer_from, answer_); if (v < 0) answering = false; else digitalWrite(LED_PIN, v); }
  else if (sleeper.asleep) digitalWrite(LED_PIN, ms % 5000 < 60);
  else if (!lamp) digitalWrite(LED_PIN, !inputs.locked(now) ? (ms / 700) & 1 : inputs.carrying(now) ? (ms / 100) & 1 : HIGH);
  delay(1);
}
