# AGENTS.md

Guidance for agents working in this repository.

## Repo Priority

This repository is currently hardware-first.

- Primary review targets are the KiCad files under `hardware/`.
- `firmware/` and `software/` are still demo-stage and should not be treated as final
  product architecture unless the user explicitly asks.
- `suitekits/` is mechanical / 3D content and can usually be ignored for electrical reviews.

## Current Design Revision: 0.3.2

The board is a **single unified 4-layer PCB** driven by an **ESP32-S31-WROOM-3**
(rev 0.3.0 was ESP32-C6-WROOM-1-N8 — anything referencing the C6 is stale).

`docs/architecture.md` is the verified factual reference for this revision: sheet by sheet
contents, the power tree, the verified register-level configuration of every IC, the scan
architecture and the mux→key map. Read it before making claims about the design.

### Project files

| File | Contents |
|------|----------|
| `hardware/keysdock.kicad_pro` | project |
| `hardware/keysdock.kicad_sch` | root sheet (page 1): USB-C, ESD, TLA2518 ADC, VBAT divider |
| `hardware/power.kicad_sch` | page 2: BQ24074, TPS62142, TPS22910A, TUSB320LAI, S3, D1, NT1 |
| `hardware/mcu.kicad_sch` | page 3: ESP32-S31-WROOM-3, EN RC, BOOT button, strapping |
| `hardware/keysgroup.kicad_sch` | pages 4–7: 1 × XL4067TS + 16 × SC4823S6 each |
| `hardware/keysgroup-last.kicad_sch` | page 8: 1 × XL4067TS + 14 × SC4823S6 |
| `hardware/leds.kicad_sch` | page 9: 82 × XL-6028RGBW-WS2812B |
| `hardware/keysdock.kicad_pcb` | PCB layout, 4 layers, 1.2 mm FR4 |
| `hardware/components.kicad_sym`, `hardware/components.pretty/` | project symbol and footprint libraries |
| `hardware/docs/` | datasheets (mixed EN/CN, one scanned part) |
| `hardware/spice/` | ngspice simulation framework (see below) |

PCB stackup: signal (`F.Cu`) / `In1.Cu` (PV) / `In2.Cu` (PE) / signal (`B.Cu`).

### Component counts (measured, not estimated)

118 capacitors, 29 resistors, 82 LEDs, 78 hall sensors, 5 analog muxes, 7 ICs, 3 switches,
2 connectors, 2 diodes, 1 inductor, 1 net-tie, 1 USB-C receptacle — 329 total.

Capacitor mix: 91 × 100 nF, 9 × 10 µF, 7 × 4.7 µF, 7 × 1 µF, 2 × 100 µF (1206), 1 × 22 µF,
1 × 3.3 nF. Everything is 0402 except the two 100 µF 1206 parts.

## Key Components

### Main controller (root + power + mcu sheets)

| Component | Role |
|-----------|------|
| ESP32-S31-WROOM-3 | MCU (Wi-Fi 6, BLE 5.4, 802.15.4, USB 2.0 HS OTG) |
| BQ24074RGTR | Battery charger / power path |
| TPS62142RGTR | 3.3 V buck (fixed-output variant, FB tied to GND, FSW tied to GND → 2.5 MHz) |
| TLA2518IRTER | 8-channel 12-bit SPI ADC |
| TPS22910AYZVR | LED rail load switch (**ON is active high**) |
| TUSB320LAIRWBR | USB-C CC / attach controller (**I2C 7-bit address 0x47**, UFP-only) |
| TPD4E05U06DQAR | 4-channel ESD array (protects CC1, CC2, DP, DM) |
| TPD1E10B06DPYR | Bidirectional ESD diode on `/VUSB` |
| TS24CA | TVS on the ESP32 **EN** net (not on VBUS) — see P0-5 |
| SM4007PL | **Silicon** 1000 V / 1 A rectifier in the S3 "OFF" path (not a Schottky) |
| SSSS811101 | Slide switch (S3): common = charger BAT pin; pos1 = direct battery, pos3 = via D1 |

### Periphery

| Component | Count | Role |
|-----------|-------|------|
| SC4823S6-TR | 78 | Linear hall sensor with SLEEP and AWAKE |
| XL4067TS | 5 | 16:1 analog multiplexer |
| XL-6028RGBW-WS2812B | 82 | Addressable RGBW LED |

## Power Rails

| Rail | Source | Typical | Notes |
|------|--------|---------|-------|
| `/VUSB` | USB-C VBUS | 5 V | C12 = 1 µF only |
| `/VBAT` | Battery / BQ24074 BAT pins | 3.7–4.2 V | C14 = 4.7 µF |
| `+4V` | BQ24074 OUT | ≈4.4 V with USB, VBAT−50 mV on battery | **Not a 5 V rail, and not regulated when on battery.** 24.7 µF |
| `+3.3V` | TPS62142 | 3.3 V | 97.5 µF; MCU, ADC, muxes, sensors, TUSB320 |
| `VCC` | TPS22910A output | `+4V` − 0.21 Ω·I | LED rail only; **230.2 µF** |

There is no `P,+4V` or `P,GND` net in 0.3.2 — those names are from rev 0.3.0.

## Ground Scheme

- `GNDD` — digital/power ground: MCU, LEDs, charger, buck PGND/EP, USB, debug connector.
- `GNDA` — analog ground: ADC, all five muxes, all 78 hall sensors, VBAT divider return.
- **NT1** is the only intended single-point bridge between them, at PCB (66, 102.5) mm.
- ⚠ U3 (TPS62142) is a **second, unintended** GNDA↔GNDD connection because its AGND pin is on
  GNDA while PGND/EP are on GNDD. This violates the datasheet's mandatory
  AGND = PGND = pad tie. See `docs/improvement-plan.md` P0-1.

## Scan Architecture

```
SC4823S6 (78)                XL4067TS (5)                 TLA2518
H1 VCC   ← +3.3V             Z  → KEYS_ADC_1..5  ────────→ AIN2..AIN6
H2/H5 GND ← GNDA             A  ← KEYS_CH_A (IO46, LSB)
H3 VOUT  → Yn of its group   B  ← KEYS_CH_B (IO47)
H4 SLEEP ← RANA (IO16)       C  ← KEYS_CH_C (IO48)
H6 AWAKE → SAKI_MOVE (IO1)   D  ← KEYS_CH_D (IO49, MSB)
                             E# ← KEYS_CH_CE (IO51, active low, ONE net)
```

- **All five muxes are enabled simultaneously** by the single `KEYS_CH_CE` net and share the
  same address bus. One address step selects the same Y index in all five groups, and the
  firmware reads the five ADC channels to get five keys. 16 steps × 5 channels = 80 slots for
  78 keys + 2 sentinel channels. (An earlier revision of this file incorrectly said the five
  groups were "selected individually".)
- Sanity check for scan timings: a channel switch settles to ½ LSB in ~31 ns against a 400 ns
  acquisition window (SP04), so the settle time is not the budget limiter.
- **Mux channel → key map is not linear**: within each group Y0–Y7 map to eight consecutive
  keys, then Y8–Y15 map to the next eight **in reverse** (Y8 → key 16, Y15 → key 9).
- Group 5 omits Y8/Y9 (no keys 79/80 there) and pulls them to +3.3 V through R23 10 kΩ as a
  sentinel; firmware should treat that reading as "no key".
- `KEYS_CH_CE` has no pull-down, so during reset all five muxes float enabled on an undefined
  address (improvement-plan P2-1).

## Hall Sensor Pinout (SC4823S6-TR, SOT23-6)

| Pin | Name | Board connection |
|-----|------|------------------|
| 1 | VCC | `+3.3V` |
| 2 | VSS | GNDA |
| 3 | VOUT | its group mux Y input |
| 4 | SLEEP | `/RANA` (high = sleep, low = work) |
| 5 | VSS | GNDA |
| 6 | AWAKE | `/SAKI_MOVE` (all 78 wired-OR) |

Behaviour that matters for firmware and for simulations:

- **SLEEP = 0 (work):** ICC ≈ 0.6 mA; **AWAKE is an INPUT** — VOUT is active only while AWAKE
  is high (the MCU must drive SAKI_MOVE high while scanning).
- **SLEEP = 1 (sleep):** ICC ≤ 1.5 µA, VOUT high-Z. An internal detector polls the settled
  VOUT every **12.5 ms typ / 15 ms max** and pulls AWAKE low when VOUT has **decreased by more
  than 0.4 V** (≈121 Gs at 3.3 mV/Gs). Wake latency is therefore up to ~15 ms, not microseconds.
- AWAKE has an internal 1 MΩ pull-up; 78 in parallel ≈ 12.8 kΩ, so `SAKI_MOVE` needs no
  external pull-up.

## LED Chain

82 × XL-6028RGBW-WS2812B in one daisy chain:
`TOMO0 (IO35) → R7 499 Ω → LED1 DIN`, `LEDn DO → LED(n+1) DIN`, `LED82 DO → GNDD`.
Each LED has its own 100 nF decoupling capacitor on `VCC`. At full white the chain draws
≈3.94 A, far beyond the TPS22910A's 2 A rating and the USB-C default advertisement — firmware
**must** enforce a brightness/current budget (improvement-plan P0-2 / P1-3).

## Known Hardware Facts / Traps

Beyond the graded list in `docs/improvement-plan.md`:

- The net named `~{ANON}` drives the TPS22910A ON pin, which is **active high**. The name is a
  misnomer; do not invert it in firmware.
- `SM4007PL` is a **silicon** rectifier, not a Schottky. With the real part fitted there is
  effectively no charging through D1 in the S3 "OFF" position.
- `TS24CA` is on the ESP32 EN net, not on VBUS. VBUS is protected by `D2` (TPD1E10B06DPYR).
- TUSB320LAI: ADDR tied low → I2C address **0x47**; PORT tied low → UFP only; ~EN tied low →
  permanently enabled; the CC pull-downs are internal (5.1 kΩ typ), so there are no external
  CC resistors.
- `ITERM` for the BQ24074 is **40 mA in USB100 mode / 120 mA in the other modes** at the
  board's R17 = 3 kΩ / R18 = 750 Ω. Older documents quote 25 mA, which is wrong.
- The XL4067TS datasheet is **static-parameters only** — no capacitance, charge-injection,
  off-isolation or timing data exists. Any such number in a document is an estimate.
- The TLA2518's unused inputs AIN0/AIN1 are tied to GNDA; the five mux results are on
  AIN2–AIN6 and the battery divider is on AIN7.

## SPICE Simulation Framework

`hardware/spice/` holds an ngspice-based framework for the analog/power/reliability checks.

```bash
cd hardware/spice
python3 scripts/run_all.py            # all 17 simulations
python3 scripts/run_all.py -k SP12    # one
```

- `plan.md` — objective, model sourcing strategy, the full simulation matrix and status.
- `models/model-inventory.md` — every model, its datasheet anchor, its gaps, and the ngspice
  quirks encountered.
- `reports/findings.md` — per-simulation results; section 0 lists the modelling bugs fixed in
  the 2026-10-18 re-baseline.
- `reports/simulation-summary.md` — **generated**; do not edit by hand.
- `results/summary.json` — the durable machine-readable record (every `.meas` value plus the
  requirement checks). `results/*.raw` and `*.log` are scratch output and are gitignored.

Rules when touching the simulation suite:

1. Every datasheet-derived value in a circuit must quote its source in the circuit header.
   Anything not traceable must be marked **UNVERIFIED** — both in the circuit and in
   `model-inventory.md`.
2. Add an explicit `REQUIREMENTS` entry in `scripts/run_all.py` rather than only narrating a
   number in `findings.md`.
3. If a check fails because of a known, open schematic issue, add it to `KNOWN_OPEN` with the
   audit item id. Do **not** weaken the requirement. The runner prints a `NOTE ... now passes`
   line if a known-open item starts passing, which is the signal to update the documents.
4. State model limitations next to the result. In particular: no USB HS eye analysis is
   possible (Espressif publishes no module IBIS), the TPS62142 model is ideal-source + Ron,
   and the ADC model has no quantiser or charge injection, so its errors are lower bounds.

## Review Workflow

1. Start from the schematics, using `kicad-cli` rather than by eye:
   ```bash
   kicad-cli sch export netlist --format kicadsexpr -o /tmp/x.net hardware/keysdock.kicad_sch
   kicad-cli sch erc --severity-all --format report -o /tmp/erc.rpt hardware/keysdock.kicad_sch
   kicad-cli pcb drc --severity-all --format report -o /tmp/drc.rpt hardware/keysdock.kicad_pcb
   ```
2. Confirm the same conclusions on the PCB: export the schematic netlist and compare pad-by-pad
   against the pad nets in `keysdock.kicad_pcb`. Zero mismatches is the expected state.
3. Cross-check every critical claim against `hardware/docs/`. Several documents in this repo
   have been wrong precisely because a datasheet was not opened (see
   `docs/improvement-plan.md` §0.3).
4. Pay special attention to:
   - the `GNDA` / `GNDD` split and the fact that U3 is an unintended bridge between them,
   - the real meaning of the `+4V` rail (not 5 V, not regulated on battery),
   - ADC input range vs hall sensor and battery signals,
   - decoupling on the `power` sheet (there is none at 100 nF),
   - USB protection, R19/R20 and the CC network,
   - BQ24074 power-path behaviour and the EN1/EN2 default,
   - ESP32-S31 GPIO assignments and strapping pins.
5. Keep `docs/architecture.md` and `docs/improvement-plan.md` in sync with the netlist. Prefer
   updating those two over the README.

## Documentation Map

| Document | Role |
|----------|------|
| `docs/architecture.md` | verified facts about the current revision |
| `docs/improvement-plan.md` | graded findings (P0/P1/P2) with re-verification status |
| `hardware/spice/plan.md` | simulation plan and matrix |
| `hardware/spice/models/model-inventory.md` | model provenance and gaps |
| `hardware/spice/reports/findings.md` | simulation results (narrative) |
| `hardware/spice/reports/simulation-summary.md` | generated pass/fail table |

## Firmware / Software Planning Guidance

If asked for firmware or software plans, base them on the actual hardware constraints:

- Hall scanning through five simultaneously enabled muxes on a shared address bus, with five
  ADC channels read per address step, and a non-linear channel→key map.
- Wake latency budget of up to **15 ms** (SC4823 sleep-mode poll interval), with the MCU driving
  `SAKI_MOVE` high in work mode so VOUT is available.
- Power-aware RGB limiting: the LED chain can draw ~3.9 A; cap it by battery/charger state
  (USB-default ≈300 mA, battery ≤2 A).
- Early charger configuration: read the TUSB320 register (address 0x47) for the advertised
  current, then set BQ24074 EN1/EN2 — the power-on default of USB100 with a ~330 mA system load
  drags `+4V` down to ~3.44 V.
- Battery monitoring via TLA2518 AIN7 (VBAT/2, 2.100 V at 4.2 V).
- USB HID over the ESP32-S31's native USB 2.0 HS OTG or over BLE.
- Charger status on IO4/IO5 (`~BAT_CHG`, `~BAT_PGOOD`, open-drain with 1.5 kΩ pull-ups).
- Deep sleep: LP-capable wake sources are IO0 (TUSB320 INT) and IO1 (SAKI_MOVE); RANA needs
  GPIO hold; IO2/IO3 remain controllable.
