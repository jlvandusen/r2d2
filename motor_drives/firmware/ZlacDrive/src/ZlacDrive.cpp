#include "ZlacDrive.h"

ZlacDrive::ZlacDrive(HardwareSerial& port, uint8_t node, int dePin) : port_(port), node_(node), dePin_(dePin) {}

void ZlacDrive::begin(int rxPin, int txPin, uint32_t baud) {
  baud_ = baud;
  if (dePin_ >= 0) {
    pinMode(dePin_, OUTPUT);
    digitalWrite(dePin_, LOW);
  }
  port_.begin(baud, SERIAL_8N1, rxPin, txPin);
}

bool ZlacDrive::start(uint16_t accelMs, uint16_t decelMs, uint16_t watchdogMs) {
  bool ok = clearFaults();
  ok = writeReg(REG_COMM_TIMEOUT, watchdogMs) && ok;
  ok = writeReg(REG_MODE, MODE_VELOCITY) && ok;
  const uint16_t ramps[4] = {accelMs, accelMs, decelMs, decelMs};
  ok = writeRegs(REG_ACCEL_L, ramps, 4) && ok;
  ok = setRpm(0, 0) && ok;
  ok = enable() && ok;
  return ok;
}

bool ZlacDrive::setRpm(int16_t left, int16_t right) {
  left = constrain(left, -maxRpm_, maxRpm_);
  right = constrain(right, -maxRpm_, maxRpm_);
  lastL_ = left;
  lastR_ = right;
  const uint16_t v[2] = {(uint16_t)(invL_ ? -left : left), (uint16_t)(invR_ ? -right : right)};
  return writeRegs(REG_TARGET_RPM_L, v, 2);
}

bool ZlacDrive::drive(int speed, int turn, int inMax) {
  long l = (long)(speed + turn) * maxRpm_ / inMax;
  long r = (long)(speed - turn) * maxRpm_ / inMax;
  return setRpm((int16_t)constrain(l, -maxRpm_, maxRpm_), (int16_t)constrain(r, -maxRpm_, maxRpm_));
}

bool ZlacDrive::stop() {
  bool ok = setRpm(0, 0);
  return writeReg(REG_CONTROL, CTRL_STOP) && ok;
}

bool ZlacDrive::quickStop() {
  lastL_ = lastR_ = 0;
  return writeReg(REG_CONTROL, CTRL_QUICK_STOP);
}

bool ZlacDrive::readStatus(Status& s) {
  uint16_t a[6], v[2];
  if (!readRegs(REG_BUS_V, a, 6) || !readRegs(REG_ACTUAL_RPM_L, v, 2)) return false;
  s.busV = a[0] / 100.0f;
  s.runningL = (a[1] >> 8) != 0;
  s.runningR = (a[1] & 0xFF) != 0;
  s.hallL = a[2] >> 8;
  s.hallR = a[2] & 0xFF;
  s.tempL = a[3] >> 8;
  s.tempR = a[3] & 0xFF;
  s.faultL = a[4];
  s.faultR = a[5];
  float l = (int16_t)v[0] / 10.0f, r = (int16_t)v[1] / 10.0f;
  s.rpmL = invL_ ? -l : l;
  s.rpmR = invR_ ? -r : r;
  return true;
}

const char* ZlacDrive::faultText(uint16_t f) {
  static const char* names[] = {"over voltage", "under voltage", "over current", "overload",
                                "current following error", "position following error",
                                "velocity following error", "reference voltage error", "EEPROM error",
                                "Hall error", "motor over temperature"};
  if (f == 0) return "none";
  for (uint8_t i = 0; i < 11; i++)
    if (f & (1u << i)) return names[i];
  return "unknown";
}

// ---------------- Modbus RTU ----------------

uint16_t ZlacDrive::crc16(const uint8_t* buf, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= buf[i];
    for (uint8_t b = 0; b < 8; b++) crc = (crc & 1) ? (crc >> 1) ^ 0xA001 : crc >> 1;
  }
  return crc;   // sent low byte first
}

bool ZlacDrive::transact(const uint8_t* req, size_t reqLen, uint8_t* resp, size_t respLen) {
  while (port_.available()) port_.read();            // drop stale bytes
  if (dePin_ >= 0) digitalWrite(dePin_, HIGH);
  port_.write(req, reqLen);
  port_.flush();                                     // wait until the last bit is out
  if (dePin_ >= 0) digitalWrite(dePin_, LOW);

  size_t n = 0;
  uint32_t t0 = millis();
  while (n < respLen && millis() - t0 < timeoutMs_) {
    if (port_.available()) {
      resp[n++] = port_.read();
      // exception reply is 5 bytes: node, func|0x80, code, crc
      if (n == 5 && (resp[1] & 0x80)) break;
    }
  }
  lastEx_ = 0;
  if (n >= 5 && resp[0] == node_ && (resp[1] & 0x80)) {
    lastEx_ = resp[2];
    errors_++;
    return false;
  }
  if (n != respLen || resp[0] != node_ || resp[1] != req[1]) {
    errors_++;
    return false;
  }
  uint16_t crc = crc16(resp, respLen - 2);
  if (resp[respLen - 2] != (crc & 0xFF) || resp[respLen - 1] != (crc >> 8)) {
    errors_++;
    return false;
  }
  // Modbus RTU needs 3.5 character times of silence between frames
  delayMicroseconds((uint32_t)(3.5 * 11 * 1e6 / baud_) + 1);
  return true;
}

bool ZlacDrive::writeReg(uint16_t reg, uint16_t value) {
  uint8_t q[8] = {node_, 0x06, (uint8_t)(reg >> 8), (uint8_t)reg, (uint8_t)(value >> 8), (uint8_t)value};
  uint16_t c = crc16(q, 6);
  q[6] = c & 0xFF;
  q[7] = c >> 8;
  uint8_t r[8];
  return transact(q, 8, r, 8);   // reply echoes the request
}

bool ZlacDrive::writeRegs(uint16_t reg, const uint16_t* values, uint8_t count) {
  if (count == 0 || count > 16) return false;
  uint8_t q[9 + 32];
  q[0] = node_;
  q[1] = 0x10;
  q[2] = reg >> 8;
  q[3] = reg & 0xFF;
  q[4] = 0;
  q[5] = count;
  q[6] = count * 2;
  for (uint8_t i = 0; i < count; i++) {
    q[7 + 2 * i] = values[i] >> 8;
    q[8 + 2 * i] = values[i] & 0xFF;
  }
  size_t len = 7 + 2 * count;
  uint16_t c = crc16(q, len);
  q[len] = c & 0xFF;
  q[len + 1] = c >> 8;
  uint8_t r[8];
  return transact(q, len + 2, r, 8);
}

bool ZlacDrive::readRegs(uint16_t reg, uint16_t* out, uint8_t count) {
  if (count == 0 || count > 16) return false;
  uint8_t q[8] = {node_, 0x03, (uint8_t)(reg >> 8), (uint8_t)reg, 0, count};
  uint16_t c = crc16(q, 6);
  q[6] = c & 0xFF;
  q[7] = c >> 8;
  uint8_t r[5 + 32];
  size_t len = 5 + 2 * count;
  if (!transact(q, 8, r, len) || r[2] != count * 2) return false;
  for (uint8_t i = 0; i < count; i++) out[i] = (uint16_t)r[3 + 2 * i] << 8 | r[4 + 2 * i];
  return true;
}
