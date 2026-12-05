// Bench test for the R2-D2 foot drive: ESP32 + TTL/RS485 module + ZLAC8015D + two ZLTECH hub motors.
// Wheels OFF THE FLOOR. Open the Serial Monitor at 115200, line ending "Newline".
//
// Wiring: ESP32 GPIO22 (TX) -> module TXD/DI, GPIO21 (RX) <- module RXD/RO, 3V3, GND.
//         Module A/B -> driver RS485 A/B (twisted pair). For a MAX485 module, set DE_PIN to the DE+RE pin.
//
// Commands:
//   v <left> <right>   wheel speeds in rpm, forward-positive (clamped to the limit)
//   d <speed> <turn>   arcade mix, -127..127 each
//   s                  ramped stop          q   quick stop (e-stop)
//   e                  enable               c   clear faults, then enable
//   m <rpm>            speed limit (starts at 60 for the bench; rated is 270)
//   i <0|1> <0|1>      invert left / right channel
//   r                  read status once     w   toggle status every second
//   p                  print driver/motor parameters (check against the motor)
#include <ZlacDrive.h>

constexpr int RX_PIN = 21, TX_PIN = 22, DE_PIN = -1;   // the old Sabertooth pins in SHADOW
constexpr uint8_t NODE = 1;

ZlacDrive zlac(Serial2, NODE, DE_PIN);
bool watch = false;
uint32_t lastSend = 0, lastWatch = 0;

void printStatus() {
  ZlacDrive::Status s;
  if (!zlac.readStatus(s)) {
    Serial.printf("no reply (comm errors %u, exception %u)\n", zlac.commErrors(), zlac.lastException());
    return;
  }
  Serial.printf("bus %.2f V | L %6.1f rpm %s %u C hall %u fault 0x%04X %s | R %6.1f rpm %s %u C hall %u fault 0x%04X %s\n",
                s.busV, s.rpmL, s.runningL ? "run " : "stop", s.tempL, s.hallL, s.faultL, ZlacDrive::faultText(s.faultL),
                s.rpmR, s.runningR ? "run " : "stop", s.tempR, s.hallR, s.faultR, ZlacDrive::faultText(s.faultR));
}

void printParams() {
  struct { const char* name; uint16_t reg; } regs[] = {
      {"software version", ZlacDrive::REG_VERSION},  {"node id", ZlacDrive::REG_NODE_ID},
      {"baud code", ZlacDrive::REG_BAUD},            {"comm timeout ms", ZlacDrive::REG_COMM_TIMEOUT},
      {"max rpm", ZlacDrive::REG_MAX_RPM},           {"control mode", ZlacDrive::REG_MODE},
      {"L encoder lines", ZlacDrive::REG_ENC_LINES_L}, {"L poles", ZlacDrive::REG_POLES_L},
      {"R encoder lines", ZlacDrive::REG_ENC_LINES_R}, {"R poles", ZlacDrive::REG_POLES_R},
  };
  for (auto& r : regs) {
    uint16_t v;
    if (zlac.readRegs(r.reg, &v, 1)) Serial.printf("  0x%04X %-18s %u\n", r.reg, r.name, v);
    else Serial.printf("  0x%04X %-18s (no reply)\n", r.reg, r.name);
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  zlac.begin(RX_PIN, TX_PIN, 115200);
  zlac.setMaxRpm(60);
  Serial.println("\nZLAC8015D bench test. Wheels off the floor.");
  bool ok = zlac.start(400, 400, 300);
  Serial.println(ok ? "driver answered: velocity mode, enabled, limit 60 rpm" : "driver did NOT answer: check wiring, node id, baud");
  printParams();
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    char cmd = line.length() ? line[0] : 0;
    int a = 0, b = 0;
    sscanf(line.c_str() + (line.length() ? 1 : 0), "%d %d", &a, &b);
    bool ok = true;
    switch (cmd) {
      case 'v': ok = zlac.setRpm(a, b); break;
      case 'd': ok = zlac.drive(a, b); break;
      case 's': ok = zlac.stop(); break;
      case 'q': ok = zlac.quickStop(); break;
      case 'e': ok = zlac.enable(); break;
      case 'c': ok = zlac.clearFaults() && zlac.enable(); break;
      case 'm': zlac.setMaxRpm(a); Serial.printf("limit %d rpm\n", zlac.maxRpm()); break;
      case 'i': zlac.setInvert(a, b); break;
      case 'r': printStatus(); break;
      case 'w': watch = !watch; break;
      case 'p': printParams(); break;
      default: if (cmd) Serial.println("? v d s q e c m i r w p"); break;
    }
    if (!ok) Serial.printf("command failed (comm errors %u, exception %u)\n", zlac.commErrors(), zlac.lastException());
  }
  // feed the driver's watchdog: re-send the target every 100 ms
  if (millis() - lastSend > 100) {
    lastSend = millis();
    zlac.refresh();
  }
  if (watch && millis() - lastWatch > 1000) {
    lastWatch = millis();
    printStatus();
  }
}
