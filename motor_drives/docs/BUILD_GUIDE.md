# Build guide: R2-D2 outer foot hub-motor drive

This guide covers one droid, with a right foot and a left foot. Each foot gets a self-contained brushless hub
motor (ZLTECH 5 in) near the middle of the foot, just behind the leg, and a fixed 80 mm roller at the front. Both
are held between two printed plates that slide into a Michael Baddley MK3 outer-foot shell, or a Frank Pirz shell
(see [Fitting a Frank Pirz shell](#fitting-a-frank-pirz-shell)).

![Side and end views](img/views.png)

| | |
|---|---|
| ![Inboard side](img/iso_inboard.png) | ![Exploded](img/exploded.png) |

## Key numbers

| | |
|---|---|
| Floor to shell bottom | 15.4 mm (limit 25.4 mm) |
| Drive wheel | 131 mm, centred 11.5 mm behind the shell's middle. The axle is 65.5 mm above the floor. |
| Front roller | 80 mm, centred 100 mm ahead of the middle. It is 3.5 mm off the floor, so the drive wheel carries the load. |
| Top speed | 1.85 m/s at the rated 270 rpm. You can limit it in the driver. |
| Push per wheel | 46 N rated, 137 N peak |

## Start here: print and test-fit before the motor arrives

You can print the whole cartridge and fit it into the shell before you have the motor or the torque arm. The
fit-test kit in `print/fit_test/` stands in for the parts you don't have yet.

**Which files.** Use the folder for your shell: `print/` for the Baddley MK3, `print/pirz/` for Frank Pirz. Each
has an `R` (right foot) and an `L` (left foot) set.

**Print in this order:**

1. **Fit-test kit** (`print/fit_test/`):
   - `hub_dummy.stl`: the motor's outside shape. It has the 131 mm tyre, the side covers, and the shaft with its
     flats. Print one in PLA standing on its side cover with the shaft up: 2 walls, 5% infill, and tree supports under the
     tyre's lower edge (its only overhang). It is about 131 mm across and 103 mm tall. The dummy is the real motor's size, so
     it shows every clearance the real motor will have.
   - `axle_coupon_<shell>_<option>_R.stl`: just the axle area of the inboard plate, a 1–2 hour print. Print the one
     for your shell and option, for example `axle_coupon_baddley_arm_R.stl`. Use it to check that the dummy's shaft
     slides up the slot and the flats are snug. Once you have the parts, also check that the torque arm drops into
     its channel (option A) or that the aluminium plate's holes line up (option B).
2. **The parts that don't depend on the axle option:** `plate_outboard`, the braces and the two roller spacers,
   right and left.
3. **The inboard plate for your option** (see [Axle anchor](#axle-anchor-choose-one-of-three)). For option A, wait
   until you have the torque arm and have measured it, because the channel is built to the arm's size. To test-fit
   the shell sooner, print the option B or C plate; it is the same plate apart from the axle area.

**Test-fit without the motor:**

1. Press the heat-set inserts in ([section 3](#3-heat-set-inserts)). Screw the braces to the inboard plate.
2. Slide the dummy's shaft up the slot. It is not threaded, so it just sits there; a cable tie round the shaft
   holds it.
3. Fit the outboard plate. Its arch should clear the dummy's tyre by about 3 mm all round.
4. Slide the shell over the cartridge. Check that:
   - the leg-pin slots line up;
   - on Baddley, the two M4 shell screws line up with their bosses; on Pirz, the four tab bolts line up with the
     nut traps and the ankle bolt goes through;
   - with the foot standing on the dummy wheel, the shell bottom is the right height off the floor: 15.4 mm on
     Baddley, 22 mm on Pirz;
   - the dummy turns by hand without rubbing.
5. What you can't check yet: the real motor's side cover diameter (100 mm is an estimate), its cable exit, and the
   axle nut on the thread. Measure those when the motor arrives ([section 0](#0-before-you-print)).

## 0. Before you print

Measure the motor when it arrives and compare it with `params/foot_drive.json` → `hub`. The values that matter:

- `tyre_od` (131)
- `body_w` (64)
- `cover_d`, the side cover diameter (100, estimated)
- `shaft_flats` (9.9)
- `shaft_len` (38.75)
- `shoulder_len` (3.75)
- `nut_af` and `nut_h` for the nut supplied with the motor

If anything differs, edit the JSON and rebuild (see [Changing the design](#changing-the-design)). The build
re-solves the layout, re-checks every clearance, and rewrites `print/`, `step/`, `cut/` and these images.

## 1. Order the parts

See [BOM.md](../BOM.md). First choose how the motor axle is held ([below](#axle-anchor-choose-one-of-three)): that
decides whether you order torque arms, an aluminium plate, or nothing.

## Axle anchor: choose one of three

The motor shaft has two flats, 10 mm apart. Something must grip those flats, or the motor body turns on its shaft
instead of driving the wheel. Each motor pushes back with 3 N·m rated and 9 N·m peak. All three options start from
the same printed slot in the inboard plate. They differ in what grips the flats over the long term. **Only
`plate_inboard` changes between the options**; every other printed part is the same.

| | A. Steel torque arm (recommended) | B. Aluminium axle plate | C. Printed only |
|---|---|---|---|
| What grips the flats | A bought steel e-bike torque arm | A 3/16 in 6061 plate under the axle nut | The 14 mm printed boss |
| Cost (both feet) | $10–20 | $15–25 cut for you, about $10 of bar to make yourself | $0 |
| Tools | None | None if a service cuts it; hacksaw, drill and file to make it | None |
| Inboard plate to print | `print/axle_arm/` (Pirz: `print/pirz/axle_arm/`) | `print/` (Pirz: `print/pirz/`) | `print/axle_printed/` (Pirz: `print/pirz/axle_printed/`) |
| Inserts and screws per foot | 2 M5 inserts, 2 M5 × 12 screws, 2 M5 fender washers (20 mm OD) | 4 M5 inserts, 4 M5 × 12 screws | None |
| Strength | Best: steel on the flats, and the arm spreads the load over a long lever | Good | Weakest: plastic on the flats can wear or creep |

### A. Steel torque arm (recommended)

**Buy** one straight, flat steel torque arm per foot, made for a **14 mm axle with 10 mm flats**. Search for
"ebike torque arm 14mm 10mm flats". Grin Technologies ([ebikes.ca](https://ebikes.ca/product-info/torque-arms.html))
makes good stainless ones, and generic steel ones are on Amazon and eBay. It must be:

- **Straight and flat**, with the axle slot at one end. Bent or L-shaped arms do not fit. Kits that come with a hose
  clamp are fine; leave the clamp out.
- **3 to 6.5 mm thick.**
- **About 22 mm wide** along its straight part, with a round end no more than 32 mm across.
- **65 to 120 mm** from the axle centre to its far end (Pirz: 65 to 110 mm). Cut a longer one down with a hacksaw.

The committed inboard plate is built for an arm **22 mm wide, 5 mm thick, 32 mm across the round end and 100 mm
long**. **Measure yours.** If any size differs, set `frame.torque_arm` `w`, `t`, `head_r` and `len` in
`params/foot_drive.json` and run `cad\build.py --axle arm`. The channel is only 0.2 mm wider than the arm on each
side. A loose arm lets the wheel clunk each time it reverses.

The arm lies in a channel in the inboard face of the inboard plate, angled toward the roller. The build checks the
arm against every screw head, pin and shell part:

- **Baddley:** **55° from vertical**, clear of the leg pins and the brace screw heads, for arms up to 120 mm.
- **Pirz:** **30° from vertical**, between the ankle bolt and the shell's own inboard brace, for arms up to
  **110 mm**.

Two M5 inserts beside the channel take M5 × 12 screws with 20 mm fender washers. The washers overlap the arm's
edges and hold it down in the channel. The channel walls stop it turning. At peak torque they carry about 165 N at
the washers, which is easy for the printed plate.

![Torque arm on the inboard plate](img/axle_arm/views.png)

### B. Aluminium axle plate

**Have it cut.** Send `cut/axle_plate.dxf` as 3/16 in (0.190 in, 4.76 mm) 6061-T6 aluminium, quantity 2, with the
edges deburred. Mild steel (3/16 or 1/8 in) also works from the same file and is stronger. Any of these cuts from a DXF:

| Service | Notes |
|---|---|
| [SendCutSend](https://sendcutsend.com/) | US. Upload the DXF for an instant price; ships in a few days. |
| [OSHCut](https://www.oshcut.com/) | US. Instant price from the DXF. |
| [Xometry](https://www.xometry.com/sheet-metal-fabrication/) | US. Sheet cutting by laser or waterjet. |
| [Ponoko](https://www.ponoko.com/) | US. Laser cutting, metals included. |
| [JLCCNC](https://jlccnc.com/) | From JLCPCB. Usually the cheapest, but it ships from China, so it takes longer. |
| [Big Blue Saw](https://www.bigbluesaw.com/) | US. Waterjet. |
| Local | A makerspace with a fibre laser or waterjet, a machine shop, or a sign shop that cuts aluminium. Bring the DXF on a USB stick. |

**Or make it yourself** from flat bar, with
[`cut/axle_plate_template.pdf`](../cut/axle_plate_template.pdf), a 1:1 drilling template for two plates:

- **Stock:** 3/16 in × 2-1/4 in (57 mm) 6061 aluminium flat bar, from OnlineMetals, McMaster-Carr, Metals Depot or a
  local metal supplier. 2 in bar is too narrow, because the holes would be 2.6 mm from the edge.
- **Tools:** hacksaw, centre punch, drill (a drill press is best), 5.5 mm (7/32 in) and 14 mm (9/16 in) bits or a
  step drill, and a flat file.
- **Steps:**
  1. Print the template at 100 % ("Actual size") and check its 50 mm bar with a ruler.
  2. Cut two pieces to length and glue a template on each.
  3. Centre-punch the crosses. Drill the four M5 holes at 5.5 mm. At the axle centre drill 6 mm first, then 14 mm.
  4. Make two hacksaw cuts from the bottom edge to the axle hole along the grey strip. File the sides flat until
     the shaft flats slide in snugly.
  5. Round the corners, deburr every edge, and try the plate on the motor shaft.

### C. Printed only

Print the inboard plate from `print/axle_printed/`. Its 14 mm boss grips the flats by itself, and it has no M5
inserts. You need no metal part, but this is the weakest option:

- Print the inboard plate in **PETG-CF or PA-CF**, with 6 walls and the 100 % infill modifier around the axle slot
  (section 2).
- Fit the M14 washer under the nut.
- **Check the axle nut after the first hour of driving.** If the wheel clunks when it reverses, the slot is wearing.
  Move to option A or B; both use a different inboard plate, so you reprint that one part.

## 2. Print the parts

| Part | Per foot | Orientation (as exported) | Settings |
|---|---|---|---|
| `plate_inboard_R/L` | 1 | Flat | PETG-CF or PA-CF (PETG is fine). 5 walls, 40% gyroid. Add a **100% infill modifier** (a 70 mm cylinder) around the axle slot. |
| `plate_outboard_R/L` | 1 | Flat, bosses up | 4 walls, 40% gyroid |
| `brace_*` (4) | 1 each | Lying on the 24 × 57 face | 4 walls, 60% infill |
| `roller_spacer_in/out` | 1 each | Standing up | 100% |

- Use `print/R/` for the right foot and `print/L/` for the left (mirror) foot (Pirz: `print/pirz/R` and `L`).
- `plate_inboard` comes from your axle option's folder: `print/` (B), `print/axle_arm/` (A) or `print/axle_printed/` (C).
- Layer height 0.2 mm. No supports are needed.
- The plates are 310 mm long. They fit the Ender-5 Max (400 mm), but not the AD5X or Creator 5.

## 3. Heat-set inserts

| Where | Insert | Qty per foot |
|---|---|---|
| Brace ends: both ends of each brace, 2 per end | M4 | 16 |
| Shell screw bosses on the outboard plate, outer face | M4 | 2 |
| Inboard plate, inboard face: axle plate holes (option B) **or** arm keeper holes beside the channel (option A). None for option C. | M5 | 4 (B) / 2 (A) / 0 (C) |

Press each insert square with a soldering iron at about 220–240 °C for PETG, so it ends flush.

## 4. Assemble

All directions are for the right foot. The left foot is the mirror image.

1. **Front roller.** Check that the two 608 bearings are seated in the roller. Slide the M8 × 90 bolt, with a
   washer, through the inboard plate, then `roller_spacer_in`, the roller, and `roller_spacer_out`. Leave the end
   loose for now.
2. **Braces to the inboard plate.** Screw the four braces to the inboard plate with M4 × 16 screws from the
   inboard face. The braces stand up toward the outboard side.
3. **Hub motor.**
   - Turn the motor so the **axle flats are vertical**.
   - Feed the cable and connectors past the plate, then **slide the axle up the open slot** in the inboard plate
     until the round of the shaft sits in the top of the slot. The shaft shoulder sits against the plate's wheel
     side with a washer between.
   - Fit the axle anchor on the inboard face:
     - **A, torque arm:** slide the arm over the shaft flats and down into its channel. File the arm's slot if it
       is tight; arms vary. Add the M14 washer and nut. Then fit the two M5 × 12 screws with 20 mm fender washers,
       so the washers overlap the arm's edges.
     - **B, aluminium plate:** fit the plate over the shaft, slot downward, and screw it on with 4 M5 × 12 screws
       and blue threadlocker. Add the M14 washer and nut.
     - **C, printed:** add the M14 washer and nut directly.
   - Use threadlocker on the nut and torque it firmly. The flats stop the axle turning.
4. **Outboard plate.** Lower the outboard plate over the wheel; its arch clears the hub. Line it up on the braces
   and the roller bolt, then fit 8 M4 × 12 screws into the brace inserts. Fit the M8 washer and nyloc nut on the
   roller bolt and tighten until the roller spins freely with no side play.
5. **Cable.** The cable leaves the end of the axle on the inboard side. Bend it **upward** within 20 mm and run it
   up beside the leg. The inboard trim of the shell sits below the axle line here, which is why the drive wheel is
   at this exact position.
6. **Fit into the shell.** Line the leg-pin slots up with the leg, slide the shell over the cartridge, and fit the
   two M4 × 12 screws through the shell's outboard wall into the bosses at about 119 mm up.

![Outboard side](img/iso_outboard.png)

## 5. Wiring

```mermaid
flowchart LR
  BAT["24 V battery<br/>(8S LiFePO4 / 7S Li-ion, BMS)"] --> FUSE["30 A fuse"] --> SW["Main switch / e-stop"] --> DRV["ZLTECH ZLAC8015D<br/>dual servo driver"]
  DRV -- "phase U V W + encoder<br/>(left channel)" --> ML["Left foot hub motor"]
  DRV -- "phase U V W + encoder<br/>(right channel)" --> MR["Right foot hub motor"]
  CTRL["Droid controller (ESP32)"] -- "UART -> TTL/RS485 module<br/>A/B twisted pair" --> DRV
  PC["PC setup tool"] -. "USB/RS485 adapter<br/>(first-time setup)" .-> DRV
```

- Keep the battery-to-driver leads short, in 14 AWG, with XT60 connectors. The fuse goes as close to the battery as
  you can put it.
- The motor leads are 600 mm long, which is not enough to reach the body. Extend them with 16 AWG for the phases and
  the signal cable. Ask ZLTECH for the connector types and pinout before you cut anything.
- Set up the driver first with ZLTECH's PC tool over USB/RS485: node address, speed mode, accel/decel ramps, current
  limit. Then run the [bench-test sketch](../firmware/README.md#bench-test) from an ESP32. It checks the encoder and
  pole settings, wheel direction and the watchdog stop.
- **Control:** the droid controller sends left and right wheel speeds to the driver over RS485 Modbus. If you use the
  SHADOW controller (`jlvandusen/SHADOW-R2-ESP32-Conversion`), the [`ZlacDrive` library](../firmware/README.md)
  replaces the Sabertooth calls. The README there explains the UART change it needs.

## 6. Bench test

1. With the droid on blocks, run the [bench-test sketch](../firmware/README.md#bench-test). Check each wheel spins
   forward at low speed, then run each one up to full speed. Pull the RS485 lead while a wheel is spinning: it must
   stop within about 0.3 s.
2. Lower the droid. With the motors off, push it by hand: it should roll freely on the drive wheels and rollers.
3. Drive slowly on a hard floor. Each outer foot should rest on its drive wheel, with the roller only touching when
   the droid tips forward.

## Fitting a Frank Pirz shell

The same motor, roller and aluminium axle plate also fit Frank Pirz's (Media Conversions) outer-foot shell. The
plates and braces are a separate set, in `print/pirz/R`, `print/pirz/L` and `step/pirz/`. The numbers below come
from Pirz's 1:1 AutoCAD drawings, read by our extractor. **Nobody has fitted this to a real Pirz shell yet.**

**How it mounts.** Pirz's shell has a styrene bottom plate with four corner 1/4-20 nut traps, and an ankle pivot
(a 3/8 in shoulder bolt) through the inboard wall. The cartridge uses both. The shell slides down over the
cartridge, then:

- Four 1/4-20 bolts go up through printed tabs on the plates into Pirz's own corner nut traps.
- The ankle shoulder bolt goes through the inboard wall, the inboard plate, the leg's ankle in the channel, and the
  outboard plate, into a square nut in a pocket in the outboard plate's outer face.

The cartridge has no shell screw bosses. The motor's axle nut and cable come out through the inboard-wall window.

### Build the Pirz files

Pirz's files are not in this repo. Point the extractor at your own copy of his `mc.foot.drive.and.shell.zip`. It
writes the local, gitignored `params/pirz_frame.json`. Then build the variant:

```powershell
.venv\Scripts\python.exe -I tools\extract_pirz.py "<path to>\mc.foot.drive.and.shell.zip"
.venv\Scripts\python.exe cad\build.py --shell pirz
```

The build writes only the parts that differ from the Baddley set to `print/pirz/` and `step/pirz/`. The assembly
STEP, the check report and the fit renders go to the gitignored `artifacts/foot_drive_pirz/`, because they contain
Pirz's shell. The shell-specific sizes are in `params/foot_drive.json` → `shell_options.pirz`.

### Parts for a Pirz foot

| Part | Per foot | Notes |
|---|---|---|
| `print/pirz/R/plate_inboard_R` (L for the left foot) | 1 | 318 × 149 mm, 10 mm plate. Two bolt tabs stand out under the shell's bottom plate. |
| `plate_outboard_R/L` | 1 | 10 mm thick (not 7) so the ankle nut pocket has 3 mm behind it. Two bolt tabs. |
| `brace_top_roller`, `brace_end_drive`, `brace_top_mid` | 1 each | 42 mm long (the plates are closer together). There are **3 braces**: the ankle channel leaves no room for `brace_top_drive`, and the ankle bolt ties the plate tops together there instead. |
| `roller_spacer_in/out` | 1 each | 9 mm long |
| Axle anchor | 1 | Option B uses the same `cut/axle_plate.dxf` as the Baddley build. For option A or C, print the inboard plate from `print/pirz/axle_arm/` or `print/pirz/axle_printed/` instead. |

All seven printed parts differ from the Baddley set, so print only from `print/pirz/`. The plates are 318 mm long:
Ender-5 Max only. Print settings are the same as in [section 2](#2-print-the-parts). Lay the plates flat as
exported, with the tabs and boss up.

**Hardware changes** (per foot, against the Baddley build): 12 M4 inserts (no shell bosses), 6 M4 × 16 and 6 M4 × 12
screws, 4 × 1/4-20 button-head bolts about 3/4 in long, one 5/16-18 square nut (9/16 in) for the ankle bolt, and an
M8 × 75 roller bolt instead of M8 × 90 (a 90 mm bolt reaches the shell's apron).

### Modify the shell's bottom plate

The drive opening in Pirz's bottom plate is sized for his own drive. For the hub motor it must be widened. The build
works this out and prints it in the report:

| Edge | Cut to | Over | Rim left |
|---|---|---|---|
| Inboard | 43 mm further inboard (y = −27.2 from the inboard wall's inner face) | x −30 to +30 mm (60 mm long, centred on the shell) | 26.6 mm |
| Outboard | 18.3 mm further outboard (y = 99.5) | x −68 to +68 mm (136 mm long) | 21.8 mm, about 1.7 mm clear of the outboard brace slots |

x is measured along the foot from the middle of the shell's length, forward positive. The nut traps are not touched.

### Assemble into the shell

1. Build the cartridge as in [section 4](#4-assemble), with three braces and the Pirz plates.
2. Lower the shell over the cartridge. The ankle channel sits between the two plate tops.
3. Fit the four 1/4-20 bolts up through the tabs into the shell's corner nut traps. Snug them; the tabs are 6 mm thick.
4. Drop the square nut into the pocket in the outboard plate. Slide the ankle shoulder bolt in from the inboard side,
   through the leg's ankle, and tighten.
5. Stand the foot on the floor and check the wheel and roller as in [section 6](#6-bench-test).

### Measured clearances (from the build checks)

| | |
|---|---|
| Apron bottom (the shell's lowest point) to floor | 22.0 mm (limit 25.4). The styrene bottom plate is 52.1 mm up. |
| Drive wheel | 131 mm, axle at x = 0, 65.5 mm up. The braces allow x −18.5 to +18.5. |
| Front roller | 80 mm at x = 111.5, 3.5 mm off the floor. A roller up to 88 mm would fit. |
| Wheel top to ankle channel floor | 9.0 mm |
| Hub cover to outboard wall | 4.6 mm |
| Tyre to outboard wall | 12.1 mm |
| Outboard plate to outboard wall, at the top | 4.6 mm |
| Plates to the shell's vertical braces | 2.0 mm inboard, 1.0 mm outboard (the cartridge sits 1.6 mm inboard of centre for this) |
| Axle nut and cable to the ends of the inboard window | 20.8 mm |
| Axle nut bottom above the window bottom | 0.7 mm (tight) |
| Ankle bolt hole to plate top | 6.9 mm of plastic above it |
| Parts below the bottom plate to the apron's inner wall | 4.9 mm |
| 1/4-20 bolt heads above the floor | about 41 mm |
| Part-to-part interference | none |

### Measure your shell first (VERIFY)

These come from Pirz's drawings or are our assumptions. Check them with calipers on your own shell before printing,
and edit `shell_options.pirz` or rerun the extractor if they differ.

- **Floor height.** Pirz's drawings set the shell height from his own drive's wheel. We assumed it is a 5 in
  (127 mm) wheel, which puts his apron bottom 38 mm off the floor. Ours is set to 22 mm. Check that 22 mm suits
  your droid's stance, and change `shell_options.pirz.floor_clear` if not.
- **Apron height**, bottom of the apron to the underside of the bottom plate: 30.1 mm (1.19 in).
- **Bottom plate:** thickness 5.6 mm (0.220 in), and the drive opening 2.742 to 5.317 in from the inboard edge.
- **Corner nut traps:** at ±144.8 mm (5.7 in) from the middle, 5.0 mm and 92.0 mm outboard of the inboard wall's inner
  face. Confirm the thread is 1/4-20 and the bolt length that reaches the nut.
- **Vertical braces:** four, at ±72.5 mm (2.856 in). Their inner edges must be at least 15.8 mm and at most 81.2 mm
  from the inboard wall's inner face. Only 1–2 mm is spare here.
- **Ankle hole:** 0.75 in diameter, 0.75 in below the top, centred on the shell's length.
- **Ankle bolt:** shoulder diameter (3/8 in), thread (we assumed 5/16-18; a different nut needs
  `pirz_mount.ankle.nut_w`) and length. The nut clamps against the pocket floor 73.2 mm outboard of the inboard
  wall's inner face.
- **Ankle channel:** 1 in wide and 1.49 in (38 mm) deep from the top of the shell. Its floor is 140 mm above the
  floor on our setting, 9 mm above the tyre.
- **Inboard window:** 4.0 in long, open from the bottom plate up to 3.45 in (87.6 mm) above the shell bottom.
- **Shell size:** 13.99 in long at the bottom, 7.08 in at the top, 7.10 in wide, 4.95 in tall.

## Changing the design

Everything comes from `params/foot_drive.json`. Edit it, then run:

```powershell
cd motor_drives
uv venv -p 3.13 .venv
uv pip install -p .venv\Scripts\python.exe cadquery trimesh shapely networkx rtree manifold3d matplotlib
.venv\Scripts\python.exe cad\build.py
```

The build prints a check list and stops with an error if anything fails. It covers shell walls, shell top, leg
pins, the outboard wall, the inboard trim, the shell screw bosses, axle thread engagement, the 1 in floor limit and
part-to-part interference.

| Setting | Effect |
|---|---|
| `layout.floor_clear` | Shell bottom above the floor, up to 25.4. More clearance gives more room inside. |
| `hub.*` | The motor. Any single-shaft hub motor with flats works. |
| `hub.x` | `auto` places the wheel as close under the leg as the shell allows. A number forces a position. |
| `roller.od`, `roller.lift`, `roller.side` | Roller size, lift, and `auto`/`front`/`rear`. |
| `frame.*` | Plate and brace thicknesses, insert sizes, lightening holes. `frame.axle_plate.mode` (or `--axle`) picks the axle anchor: `plate`, `arm` or `printed`. `frame.torque_arm` holds the arm's size and angle. |

To check against Baddley's own shell geometry (the inboard trim), run `tools/extract_baddley.py` against your own
copy of his `DriveA` files first. It writes the local, gitignored `params/baddley_frame.json`. Without that file the
trim check is skipped.

STEP files in `step/` open in Fusion 360. `foot_drive_R_assembly.step` is the whole right foot in foot
coordinates.

## Still to verify

- **Motor:** cover diameter, shoulder diameter, and whether the nut comes with it. Check against the motor in hand.
- **Shell screw holes:** the two holes in Baddley's `AShell1` measure 4–5 mm. Confirm M4 suits them.
- **Frank Pirz shells:** supported from his drawings, but not checked against a real shell. See the VERIFY list in
  [Fitting a Frank Pirz shell](#fitting-a-frank-pirz-shell).
- **Not yet printed or test-fitted.**
