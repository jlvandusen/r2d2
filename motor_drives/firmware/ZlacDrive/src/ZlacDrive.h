// ZlacDrive: ZLTECH ZLAC8015D dual hub-motor servo driver over RS485 Modbus RTU, velocity mode.
//
// Register map: ZLTECH "ZLAC8015D Servo Driver (Special for Hub Servo Motor) RS485 Communication Instruction"
// V1.04. Defaults: node 1, 115200 8N1, function codes 0x03 / 0x06 / 0x10.
//
// One driver runs both outer feet: channel L = left foot, channel R = right foot. The two hub motors face
// opposite ways, so one channel is inverted (setInvert) to make "forward" positive on both.
//
// Safety: the driver's own "communication offline time" (0x2000) stops the motors if the host goes quiet.
// Call setRpm() (or refresh()) at least every watchdog/3 ms.
#pragma once
#include <Arduino.h>

class ZlacDrive {
public:
  // Registers (subset used here)
  enum : uint16_t {
    REG_COMM_TIMEOUT = 0x2000,  // ms, 0..32767, driver stops when host is silent this long
    REG_NODE_ID = 0x2001,
    REG_BAUD = 0x2002,          // 0:256000 1:128000 2:115200 3:57600 4:38400 5:19200 6:9600
    REG_MAX_RPM = 0x2008,
    REG_MODE = 0x200D,          // 3 = velocity
    REG_CONTROL = 0x200E,       // 5 quick stop, 6 clear faults, 7 stop, 8 enable
    REG_SAVE_EEPROM = 0x2010,   // 1 = store RW registers
    REG_ENC_LINES_L = 0x2030,
    REG_POLES_L = 0x2045,
    REG_ENC_LINES_R = 0x2060,
    REG_POLES_R = 0x2075,
    REG_ACCEL_L = 0x2080,       // ms, 0x2080..0x2083 = accel L, accel R, decel L, decel R
    REG_TARGET_RPM_L = 0x2088,  // I16 rpm, 0x2089 = right
    REG_VERSION = 0x20A0,
    REG_BUS_V = 0x20A1,         // 0.01 V; 0x20A1..0x20A6 = V, state, hall, temp, fault L, fault R
    REG_ACTUAL_RPM_L = 0x20AB,  // I16 0.1 rpm, 0x20AC = right
  };
  enum : uint16_t { CTRL_QUICK_STOP = 5, CTRL_CLEAR = 6, CTRL_STOP = 7, CTRL_ENABLE = 8 };
  enum : uint16_t { MODE_VELOCITY = 3 };

  struct Status {
    float busV = 0;
    float rpmL = 0, rpmR = 0;       // forward-positive (inversion applied)
    uint8_t tempL = 0, tempR = 0;   // deg C
    uint8_t hallL = 0, hallR = 0;
    bool runningL = false, runningR = false;
    uint16_t faultL = 0, faultR = 0;
  };

  // dePin: RS485 driver-enable pin for MAX485-style modules; -1 for auto-direction modules.
  explicit ZlacDrive(HardwareSerial& port, uint8_t node = 1, int dePin = -1);

  void begin(int rxPin, int txPin, uint32_t baud = 115200);

  // Velocity mode, ramps, watchdog, zero target, enable. Returns false if the driver did not answer.
  bool start(uint16_t accelMs = 400, uint16_t decelMs = 400, uint16_t watchdogMs = 300);

  void setInvert(bool left, bool right) { invL_ = left; invR_ = right; }
  void setMaxRpm(int16_t rpm) { maxRpm_ = rpm < 0 ? -rpm : rpm; }
  int16_t maxRpm() const { return maxRpm_; }

  // Both wheels in one Modbus write, forward-positive rpm, clamped to maxRpm.
  bool setRpm(int16_t left, int16_t right);
  bool refresh() { return setRpm(lastL_, lastR_); }   // re-send the last target (feeds the watchdog)

  // Arcade mix: speed and turn in -inMax..inMax (e.g. -127..127 from the SHADOW sticks).
  bool drive(int speed, int turn, int inMax = 127);

  bool enable() { return writeReg(REG_CONTROL, CTRL_ENABLE); }
  bool stop();                                        // ramped stop, target zeroed
  bool quickStop();                                   // e-stop: quick-stop decel
  bool clearFaults() { return writeReg(REG_CONTROL, CTRL_CLEAR); }

  bool readStatus(Status& s);
  static const char* faultText(uint16_t fault);      // first fault bit as text

  // Raw Modbus access
  bool writeReg(uint16_t reg, uint16_t value);
  bool writeRegs(uint16_t reg, const uint16_t* values, uint8_t count);
  bool readRegs(uint16_t reg, uint16_t* out, uint8_t count);

  uint32_t commErrors() const { return errors_; }
  uint8_t lastException() const { return lastEx_; }

  static uint16_t crc16(const uint8_t* buf, size_t len);

private:
  bool transact(const uint8_t* req, size_t reqLen, uint8_t* resp, size_t respLen);
  HardwareSerial& port_;
  uint8_t node_;
  int dePin_;
  uint32_t baud_ = 115200;
  bool invL_ = false, invR_ = true;   // default: right channel mirrored
  int16_t maxRpm_ = 270;              // ZLLG50ASM200 V2.0 rated speed
  int16_t lastL_ = 0, lastR_ = 0;
  uint32_t errors_ = 0;
  uint8_t lastEx_ = 0;
  uint16_t timeoutMs_ = 40;
};
