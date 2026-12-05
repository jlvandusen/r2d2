# Bill of materials: R2-D2 outer foot hub-motor drive (both feet)

Quantities are for **one droid**: two outer feet, a right one and a left one. Prices are rough US figures from
listings checked in December 2026. Check each listing before you order.

Link types:

- **Product page:** the maker's or seller's page for that exact item.
- **Search:** a store search for a generic part. Any brand that meets the spec will do.

## Drive

| # | Item | Spec | Qty | Approx. | Where |
|---|---|---|---|---|---|
| 1 | Hub motor | ZLTECH **ZLLG50ASM200 V2.0**, 5 in, 24 V, 150 W, **single shaft**, 4096 magnetic encoder. 131 mm wheel, 64 mm body, M14 × 1.5 shaft with 9.9 mm flats. | 2 | $102 each | [ZLTECH product page](https://www.robotmotor.com/zltech-5inch-24v-bldc-hub-motor-with-encoder-for-wheelchair-product/) |
| 2 | Servo driver | ZLTECH **ZLAC8015D**, dual channel, 24–48 V, RS485 Modbus / CANopen. One driver runs both feet. | 1 | $85–115 | [ZLTECH product page](https://zltech-hubmotor.en.made-in-china.com/product/GFTAuCzSbKVf/China-Zltech-Zlac8015D-24V-36V-48V-15A-30A-500W-3-Phase-Canopen-RS485-AC-DC-Hub-Servo-Motor-Driver-for-Automatic-Delivery-Robot.html) |
| 3 | Front roller | 80 × 24 mm polyurethane scooter wheel with **608** bearings (8 mm bore) | 2 | $10–15 a pair | [Search](https://www.amazon.com/s?k=80mm+scooter+wheel+608+bearings) |
| 4 | Axle plate | `cut/axle_plate.dxf`, 3/16 in (4.76 mm) 6061 aluminium, deburred | 2 | $15–25 for both | [SendCutSend](https://sendcutsend.com/): upload the DXF |

When you order the motors, ask ZLTECH for:

- The **V2.0 single-shaft** version.
- Confirmation that the **M14 × 1.5 axle nut and washer** come with the motor.
- The **connector pinout** for the power and signal leads.

## Hardware (both feet)

| # | Item | Qty | Used for | Where |
|---|---|---|---|---|
| 5 | M8 × 90 hex bolt, 2 M8 washers, M8 nyloc nut | 2 sets | Front roller axle | [Search](https://www.amazon.com/s?k=M8+x+90mm+hex+bolt+nyloc) |
| 6 | M14 × 1.5 fine-pitch nut and M14 washer (28 mm OD) | 2 nuts, 4 washers | Hub axle. Skip if supplied with the motor. | [Search](https://www.amazon.com/s?k=M14+x+1.5+fine+thread+nut) |
| 7 | M4 brass heat-set inserts, 5.6–5.7 mm hole, about 8 mm long | 36 | Braces (32), shell screw bosses (4) | [Search](https://www.amazon.com/s?k=M4+heat+set+insert+brass+8mm) |
| 8 | M5 brass heat-set inserts, 6.4 mm hole, about 10 mm long | 8 | Axle plate | [Search](https://www.amazon.com/s?k=M5+heat+set+insert+brass+10mm) |
| 9 | M4 × 16 socket or button head screws | 16 | Inboard plate to braces | [Search](https://www.amazon.com/s?k=M4+x+16+button+head+screw) |
| 10 | M4 × 12 socket or button head screws | 20 | Outboard plate to braces (16), shell to frame (4) | [Search](https://www.amazon.com/s?k=M4+x+12+button+head+screw) |
| 11 | M5 × 12 socket head screws | 8 | Axle plate | [Search](https://www.amazon.com/s?k=M5+x+12+socket+head+screw) |
| 12 | Medium-strength threadlocker (blue) | 1 | Axle nuts, M5 screws | Any hardware store |

The M4 screws that hold the shell are a guess at M4 × 12. Confirm the length against your shell's wall thickness.

## Printed parts

You need one set per foot: right parts in `print/R/` and left parts in `print/L/`. Print settings are in
[docs/BUILD_GUIDE.md](docs/BUILD_GUIDE.md#2-print-the-parts).

| Part | Per foot | Size (mm) |
|---|---|---|
| `plate_inboard` | 1 | 310 × 140 × 10 |
| `plate_outboard` | 1 | 310 × 140 × 15 (including the bosses) |
| `brace_top_drive`, `brace_top_roller`, `brace_end_drive`, `brace_top_mid` | 1 each | 57 × 24 × 12 |
| `roller_spacer_in`, `roller_spacer_out` | 1 each | 14 dia × 16 |

Filament: about 0.8 kg of PETG, PETG-CF or PA-CF for both feet at the recommended settings. The plates need a
bed at least 310 mm long (Ender-5 Max: yes; AD5X and Creator 5: no).

## Electrical (one droid)

| # | Item | Spec | Qty | Where |
|---|---|---|---|---|
| 13 | Drive battery | 24 V nominal, 10 Ah or more, with BMS: 8S LiFePO4 (25.6 V) or 7S Li-ion (25.9 V). Must deliver 30 A. | 1 | [Search](https://www.amazon.com/s?k=24V+10Ah+LiFePO4+battery) |
| 14 | Inline fuse holder and 30 A fuse | ATC/ATO blade | 1 | [Search](https://www.amazon.com/s?k=inline+ATC+fuse+holder+12+AWG) |
| 15 | Main power switch or e-stop | 30 A DC rated | 1 | [Search](https://www.amazon.com/s?k=emergency+stop+switch+DC+30A) |
| 16 | XT60 connectors | Pairs | 4 | [Search](https://www.amazon.com/s?k=XT60+connector+pairs) |
| 17 | Silicone wire, 14 AWG, red and black | Battery to driver | 2 m | [Search](https://www.amazon.com/s?k=14+AWG+silicone+wire) |
| 18 | Motor lead extensions | 3 × 16 AWG phase wires plus the signal cable, foot to driver | 2 | Make to length; ask ZLTECH for the connector types |
| 19 | USB to RS485 adapter | For setting up the driver from a PC | 1 | [Search](https://www.amazon.com/s?k=USB+to+RS485+adapter) |
| 20 | TTL to RS485 module, auto direction, 3.3 V | Connects the droid controller (ESP32) to the driver | 1 | [Search](https://www.amazon.com/s?k=TTL+to+RS485+module+3.3V+auto+direction) |

## Rough total

| Group | Approx. |
|---|---|
| Motors and driver | $290–320 plus shipping |
| Rollers, aluminium plates, hardware | $60–90 |
| Battery and electrical | $120–200 |
| Filament | about $20 |
| **Total** | **about $500–630** |

To spend less, use a used hoverboard main board reflashed with the open-source FOC firmware (about $20–40) instead
of the ZLAC8015D. The motor must then have **Hall sensors** (a 5-wire sensor cable). Ask ZLTECH before you choose
this route, because their published sheet lists only the encoder.
