# Foot-drive firmware: ZLAC8015D over RS485

`ZlacDrive/` is an Arduino library for the ESP32. It drives the ZLTECH ZLAC8015D dual hub-motor driver in velocity
mode over RS485 Modbus RTU and has no other dependencies.

- `setRpm(left, right)`: both wheels in one write, forward-positive, clamped to a speed limit.
- `drive(speed, turn)`: arcade mix from stick values (−127..127, as SHADOW uses).
- `stop()` (ramped), `quickStop()` (e-stop), `clearFaults()`, `enable()`.
- `readStatus()`: bus voltage, actual rpm, motor temperatures, Hall state, fault codes as text.
- Watchdog: `start()` sets the driver's own "communication offline time" (300 ms by default). If the controller
  stops talking, for example because it crashed or a wire came off, the driver stops both motors by itself. Keep
  sending a target, or call `refresh()`, at least every 100 ms.
- Mirrored feet: the two hub motors face opposite ways, so the right channel is inverted by default. Use
  `setInvert(left, right)` if a wheel runs backwards.

The register map comes from ZLTECH's *ZLAC8015D RS485 Communication Instruction* V1.04. The CRC was checked
against five example frames in that manual, and the bench sketch compiles for `esp32:esp32:esp32` (core 3.3.7).
It has **not yet been run against a driver**.

## Bench test

`ZlacDrive/examples/BenchTest` is a serial-console test. **Keep the wheels off the floor.**

```powershell
arduino-cli compile --fqbn esp32:esp32:esp32 --library firmware\ZlacDrive firmware\ZlacDrive\examples\BenchTest
arduino-cli upload  --fqbn esp32:esp32:esp32 -p COM5 firmware\ZlacDrive\examples\BenchTest
```

Change `COM5` to your board's port. Open the serial monitor at 115200 with line ending "Newline".

| Connection | |
|---|---|
| ESP32 GPIO22 (TX) | TTL-RS485 module TXD (DI) |
| ESP32 GPIO21 (RX) | module RXD (RO) |
| ESP32 3V3, GND | module VCC, GND |
| module A, B | driver RS485 A, B (twisted pair) |

The sketch starts with a **60 rpm limit**. Steps:

1. `p`: prints the driver's settings. Check `L/R encoder lines` and `L/R poles` against the motor data from
   ZLTECH. The ZLLG50ASM200 V2.0 has a 4096-count encoder. If they differ, set them with ZLTECH's PC tool and
   save to EEPROM.
2. `v 20 20`: both wheels should turn **forward** slowly. If one runs backwards, `i 0 0` or `i 1 1` swaps the
   inversion. Note the result for the droid config.
3. `w`: watch speed, temperature and faults once a second. `m 270` raises the limit to the rated speed.
4. `q`: quick stop. Then unplug the RS485 lead while a wheel is spinning: the wheel should stop within about
   0.3 s. That is the watchdog working.

## Putting it into SHADOW (`jlvandusen/SHADOW-R2-ESP32-Conversion`)

The ESP32 has three hardware UARTs, and the driver needs one of them to itself: 115200 baud, with replies checked by
CRC. Today's SHADOW uses them like this:

| UART | Now | With the hub motors |
|---|---|---|
| 0 | USB console | USB console |
| 1 | Dome MarcDuino (GPIO16/17) | Dome MarcDuino (unchanged) |
| 2 | Body MarcDuino (GPIO18/19) **and** Sabertooth + SyRen (GPIO21/22). Both call `begin()` on UART2, so whichever runs last wins. | **ZLAC8015D** (GPIO21/22) |

The Sabertooth goes away with the hub motors. The **SyRen** (dome) and the **body MarcDuino** only transmit, at
9600 baud, so they can move to TX-only `EspSoftwareSerial` ports on two free pins. That library is already installed
here, and the Sabertooth library takes any `Stream`. A second way for the SyRen is to run it in R/C mode from one PWM
pin.

In `DriveController`, foot drive becomes:

```cpp
ZlacDrive feet(Serial2, 1);          // UART2, node 1
// init():   feet.begin(21, 22); feet.setMaxRpm(maxFootRpm); feet.start(400, 400, 300);
// update(): feet.drive(currentFootSpeed, currentFootTurn);   // every loop pass, about 50 Hz or faster
// stopAll(): feet.quickStop();
```

The existing ramp in `update()` can stay, or be replaced by the driver's own ramps (`start(accelMs, decelMs)`).
The driver's ramps are smoother and also apply if the controller drops out. This change is not made yet. It needs
the UART move above and a test on the droid.
