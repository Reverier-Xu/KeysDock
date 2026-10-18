# KeysDock Hardware Architecture — rev 0.3.2

**Verified**: 2026-10-18, against the working tree.
**Basis**: `kicad-cli sch export netlist` of `hardware/keysdock.kicad_sch` (271 nets,
329 components), `kicad-cli sch erc`, `kicad-cli pcb drc`, and a pad-by-pad comparison of
the schematic netlist against `hardware/keysdock.kicad_pcb` (329 footprints, **0** net
mismatches, 0 unconnected pads).

This document is the factual reference. Findings and open issues live in
`docs/improvement-plan.md`; simulation evidence lives in
`hardware/spice/reports/findings.md`.

---

## 1. Board identity

| | |
|---|---|
| Project | `hardware/keysdock.kicad_pro` |
| Revision | 0.3.2 |
| MCU | **ESP32-S31-WROOM-3** (was ESP32-C6-WROOM-1-N8 in rev 0.3.0) |
| PCB | single unified board, 4 layers, 1.2 mm FR4 |
| Stackup | `F.Cu` signal / `In1.Cu` (PV) / `In2.Cu` (PE) / `B.Cu` signal |
| Components | 329 (118 capacitors, 29 resistors, 82 LEDs, 78 hall sensors, 5 muxes, 7 ICs, 3 switches, 2 connectors, 2 diodes, 1 inductor, 1 net-tie, 1 USB-C receptacle) |

### Sheet hierarchy

| Page | Sheet name | File | Contents |
|------|-----------|------|----------|
| 1 | `/` (root) | `keysdock.kicad_sch` | USB-C receptacle + VBUS/CC/data ESD, TLA2518 ADC, VBAT divider, LED data series resistor (14 parts) |
| 2 | `power` | `power.kicad_sch` | BQ24074, TPS62142, TPS22910A, TUSB320LAI, S3, D1, NT1, all charger/buck passives |
| 3 | `mcu` | `mcu.kicad_sch` | ESP32-S31-WROOM-3, EN RC, BOOT_0 button, strapping, module decoupling |
| 4–7 | `keysgroup-1 … -4` | `keysgroup.kicad_sch` | 1 × XL4067TS + 16 × SC4823S6 each |
| 8 | `keysgroup-5` | `keysgroup-last.kicad_sch` | 1 × XL4067TS + 14 × SC4823S6 (Y8/Y9 used as a sentinel) |
| 9 | `leds` | `leds.kicad_sch` | 82 × XL-6028RGBW-WS2812B with 82 × 100 nF |

> The power section was extracted from the root sheet into `power.kicad_sch` on 2026-09-27.
> That refactor was verified to be **netlist-identical** to the previous revision (same 271
> nets, same pin membership) apart from the removal of a dangling R1.

Sheets are individually flat: all eight sub-sheet hierarchical pins match their child
labels exactly (checked programmatically).

---

## 2. Power tree

```
USB-C VBUS ──┬── C12 1µF ──┬── BQ24074 IN  (R15 1.10k ILIM, R18 750R ISET,
             │              │                 R17 3k ITERM, R16 47k TMR,
             └── D2 (TPD1E10B06DPYR, VBUS ESD) R14 10k TS→GND = NTC disabled,
             │                                 ~CE tied low = always enabled)
             └── PC1.4 (debug connector pin 4) ⚠ see improvement-plan P0-4

BQ24074 BAT pin  == S3 common (pin 2)
  S3 pos1 (pin 1)  ──────────────────────── battery connector PC2.2   (charge + discharge)
  S3 pos3 (pin 3)  ── D1 (SM4007PL) ─────── battery connector PC2.2   (charge only, blocking)

BQ24074 OUT (pins 10,11) ≈ 4.4 V ── P,+4V  (C10 10µF, C13 4.7µF, C16 10µF = 24.7µF)
  P,+4V ── EN tied high ── TPS62142 (FB→GND = fixed 3.3V, FSW→GND = 2.5MHz,
            │                       DEF→GND = nominal, C11 3.3nF SS, L1 2.2µH/0.1Ω)
            └── P,+3.3V  (97.5 µF total: C6 22µF + 5×(10µF + 4.7µF) + 2×1µF)
  P,+4V ── TPS22910A (ON = IO18, active HIGH) ── VCC (LED rail)
            VCC bank = C15 1µF + C32 1µF + C33/C34 10µF + C35/C36 100µF
                     + 82 × 100nF = 230.2 µF total   ⚠ see improvement-plan P0-2
```

| Rail | Source | Value | Notes |
|------|--------|-------|-------|
| `/VUSB` | USB-C VBUS (J1 A4B9/A9B4) | 5 V | C12 = 1 µF only; D2 to GND |
| `/VBAT` | S3 common + BQ24074 BAT pins | 3.7–4.2 V | C14 = 4.7 µF |
| `+4V` | BQ24074 OUT | ≈4.4 V with USB, VBAT−50 mV on battery | **not a 5 V rail**; 24.7 µF |
| `+3.3V` | TPS62142 | 3.3 V | 97.5 µF; supplies MCU, ADC, all 5 muxes, 78 sensors, TUSB320 |
| `VCC` | TPS22910A output | +4V − 0.21 Ω·I | LED rail only; 230.2 µF |
| `GNDA` | analog ground | — | ADC, muxes, hall sensors, VBAT divider return |
| `GNDD` | digital/power ground | — | MCU, LEDs, charger, buck PGND/EP, USB |
| ~~`P,GND`~~ | — | — | the rev 0.3.0 name; no such net exists in 0.3.2 |

### Grounding

- Exactly two components touch both `GNDA` and `GNDD`: **NT1** (NetTie_2, the intended
  single-point bridge at PCB (66, 102.5) mm) and **U3** (TPS62142, whose pin 6 AGND is on
  GNDA while pins 7/8/15/16/17 are on GNDD) — the latter is a datasheet violation, see
  improvement-plan **P0-1**.
- The TLA2518's GND pins (9, 15–17) are on GNDA; the VBAT divider R8/R9 returns to GNDA so
  the ADC and its reference divider share a domain.

---

## 3. Key ICs and their verified configuration

### BQ24074RGTR (charger / power path) — `power.kicad_sch`

| Pin | Function | Board connection | Programmed value |
|-----|----------|------------------|------------------|
| 1 | TS | R14 10 kΩ → GNDD | datasheet NTC-disabled connection, V(TS) = 0.75 V |
| 2, 3 | BAT | `/VBAT` (S3 common) | — |
| 4 | ~CE | GNDD | charging always enabled |
| 5, 6 | EN2, EN1 | IO3 (pin 7), IO2 (pin 6) of the module | 00 = 100 mA, 10 = 500 mA, 01 = ILIM, 11 = standby |
| 7 | ~PGOOD | MCU IO5, R13 1.5 kΩ pull-up | open-drain |
| 8 | VSS | GNDD | — |
| 9 | ~CHG | MCU IO4, R12 1.5 kΩ pull-up | open-drain |
| 10, 11 | OUT | `+4V` | ~4.4 V |
| 12 | ILIM | R15 1.10 kΩ → GNDD | IIN_MAX = 1610/1100 = **1.464 A** |
| 13 | IN | `/VUSB` | — |
| 14 | TMR | R16 47 kΩ → GNDD | ≈6.3 h safety timer |
| 15 | ITERM | R17 3 kΩ → GNDD | **40 mA** USB100 / **120 mA** other modes |
| 16 | ISET | R18 750 Ω → GNDD | ICHG = 890/750 = **1.187 A** |
| 17 | pad | GNDD | — |

### TPS62142RGTR (3.3 V buck) — `power.kicad_sch`

Pins 1–3 SW → L1 2.2 µH (0.1 Ω DCR) → `+3.3V`; pin 4 PG (R10 100 kΩ pull-up, not routed to
the MCU); pin 5 FB → GNDD (fixed 3.3 V version); **pin 6 AGND → GNDA ⚠**; pin 7 FSW → GNDD
(≈2.5 MHz); pin 8 DEF → GNDD (nominal, power-save enabled); pin 9 SS/TR → C11 3.3 nF
(⚠ C11 returns to GNDA); pins 10–12 AVIN/PVIN → `+4V`; pin 13 EN → `+4V` (always enabled);
pin 14 VOS → `+3.3V`; pins 15, 16, 17 PGND/PGND/pad → GNDD.

Output bank: 22 µF + 5×10 µF + 5×4.7 µF + 2×1 µF = **97.5 µF**.

### TPS22910AYZVR (LED load switch) — `power.kicad_sch`

A2 VIN = `+4V`; A1 VOUT = `VCC`; B1 GND = GNDD; B2 ON = net labelled `~ANON` driven by
module pin 24 (IO18). **ON is active-high on this part** — the net name `~{ANON}` is
misleading and firmware must drive it high to turn the LED rail on.

### TUSB320LAIRWBR (USB-C controller) — `power.kicad_sch`

| Pin | Board connection | Meaning |
|-----|------------------|---------|
| 1, 2 | CC1, CC2 straight from the receptacle (also protected by U5 channels) | internal 5.1 kΩ Rd → **no external CC resistors needed** |
| 3 | PORT → R21 4.7 kΩ → GNDD | **L = UFP (device only)** |
| 4 | VBUS_DET ← R31 100 kΩ + R27–R30 4×200 kΩ = 900 kΩ from `/VUSB` | internal 95 kΩ pulldown; threshold VBUS = **3.299 V** |
| 5 | ADDR → GNDD | **L = I2C enabled, 7-bit address 0x47** |
| 6 | ~INT → R24 200 kΩ pull-up, MCU IO0 | open-drain |
| 7, 8 | SDA, SCL ← R26/R25 4.7 kΩ pull-ups, MCU IO7/IO6 | I2C |
| 9 | ID → R22 200 kΩ pull-up | open-drain, unused as an output in UFP mode |
| 10 | GND | GNDD |
| 11 | ~EN → GNDD | **always enabled** (datasheet wants ≥50 ms low after VDD valid) |
| 12 | VDD = `+3.3V` | ⚠ no local 100 nF, see improvement-plan P1-1 |

Datasheet points worth keeping in firmware: VDD must ramp within 25 ms; VBUS_DET debounce is
2 ms; the device is non-failsafe on VBUS_DET/ADDR/PORT/OUT[3:1] when VDD is off.

### TLA2518IRTER (8-channel 12-bit SPI ADC) — root sheet

| ADC channel | Pin | Net | Use |
|-------------|-----|-----|-----|
| AIN0, AIN1 | 15, 16 | GNDA | unused, tied to analog ground |
| AIN2 … AIN6 | 1 … 5 | `KEYS_ADC_1` … `KEYS_ADC_5` | the five mux commons |
| AIN7 | 6 | R8/R9 divider from `/VBAT`, C3 100 nF | battery monitoring (AIN7 = VBAT/2) |
| AVDD / DVDD | 7, 10 | `+3.3V` | — |
| DECAP | 8 | C5 1 µF → GNDA | — |
| GND | 9, 17 | GNDA | — |
| SCLK / SDI / SDO / ~CS | 13 / 14 / 12 / 11 | `SPI_CLK` / `SPI_MOSI` / `SPI_MISO` / `SPI_CS_ADC` | SPI to the module's SPI2 |

### ESP32-S31-WROOM-3 — `mcu.kicad_sch`

| Module pin | Signal | Function |
|-----------|--------|----------|
| 5 | EN | R2 10 kΩ pull-up + C1 1 µF (RC ≈ 10 ms), plus S1 (TS24CA) ‖ R5 100 Ω to GNDD ⚠ |
| 6 | IO2 | BQ24074 EN1 |
| 7 | IO3 | BQ24074 EN2 |
| 8 | IO0 (LP) | ~USB_PWR_INT, 200 kΩ pull-up — deep-sleep wake source |
| 9 | IO1 (LP) | SAKI_MOVE (wired-OR hall wake) — deep-sleep wake source |
| 10, 11 | IO4, IO5 | ~BAT_CHG, ~BAT_PGOOD |
| 12, 13 | IO6, IO7 | USB_PWR_SCL / SDA (TUSB320) |
| 22 | IO16 | RANA (hall sleep) — **not an LP GPIO**, needs GPIO hold in deep sleep |
| 24 | IO18 | TPS22910A ON (active high; net named `~{ANON}`) |
| 27–30 | GPIO20–23 / SPI2 | SCLK, MOSI(D), MISO(Q), ~CS to the TLA2518 |
| 40, 41 | USB_DP / USB_DM | USB 2.0 **HS** OTG, via R19/R20 22 Ω ⚠ |
| 44 | IO35 | TOMO0 → R7 499 Ω → LED chain DIN |
| 56–59 | IO46–IO49 | KEYS_CH_A..D (mux address A/B/C/D, shared by all five muxes) |
| 61 | IO51 | KEYS_CH_CE (all mux E# inputs, active low) |
| 68, 69 | GPIO58/59 | UART0 TX/RX → debug connector PC1 |
| 70, 71 | IO60 / IO61 | BOOT_1 / BOOT_0 (R3/R4 10 kΩ pull-ups; S2 closes BOOT_0 to GND via R6 100 Ω) |

Unused module pins: IO8–IO15, IO17, IO19, SDIO/GPIO24–25, NC pins, IO33/34, IO36–IO45,
IO50, IO52–IO57 — all left open, which is the documented default strapping state for the
bare GPIO36/37 pins.

Module decoupling on the `mcu` sheet: **C7/C8/C9 = 3 × 100 nF only**. The 1 µF parts
(C2/C4) and the 22 µF (C6) are on other sheets — see improvement-plan P1-1.

---

## 4. Key scanning architecture

```
78 × SC4823S6 hall sensor         5 × XL4067TS 16:1 mux                TLA2518
  H1 VCC  ── +3.3V                Z  → KEYS_ADC_1..5  ──────────────→  AIN2..AIN6
  H2/H5 GND ── GNDA               A  ← KEYS_CH_A (IO46, LSB)
  H3 VOUT ── Yn of its group      B  ← KEYS_CH_B (IO47)
  H4 SLEEP ← RANA (IO16)          C  ← KEYS_CH_C (IO48)
  H6 AWAKE ── SAKI_MOVE (IO1)     D  ← KEYS_CH_D (IO49, MSB)
                                  E# ← KEYS_CH_CE (IO51, active low, common to all 5)
```

- **All five muxes are enabled simultaneously.** `KEYS_CH_CE` is a single net from IO51 to
  every mux's E# pin, and all five share the same 4-bit address bus. One address step
  therefore selects the same Y index in all five groups at once, and the firmware reads the
  five `KEYS_ADC_1..5` inputs to obtain five keys per step.
  - 16 address steps × 5 ADC channels = **80 slots** for the 78 real keys; the two spare
    slots are the group-5 sentinel channels.
  - Consequence for scan planning: the per-step cost is one mux settling time plus five ADC
    acquisitions, not one. This is why the address bus is shared rather than multiplexed.
  - ⚠ `KEYS_CH_CE` has **no pull-down** (P2-1). During MCU reset IO51 floats and all five
    muxes stay enabled on an undefined address; a 10 kΩ pull-down would force a defined
    off state.
- Per-group decoupling: C 100 nF + 4.7 µF + 10 µF on `+3.3V`/GNDA.

### Mux channel ↔ key mapping (identical in groups 1–4)

| Mux Y | Key | Mux Y | Key |
|-------|-----|-------|-----|
| Y0–Y7 | SW(n)…SW(n+7) sequential | Y8–Y15 | SW(n+15)…SW(n+8) **reversed** |

so for group 1: Y0→SW1 … Y7→SW8, Y8→SW16, Y9→SW15 … Y15→SW9. Group 5 (last) omits Y8/Y9
(SW79/SW80 do not exist) and instead pulls **Y8 and Y9 to +3.3V through R23 10 kΩ** as a
sentinel; firmware should map that reading to "no key".

Firmware-relevant consequences:
- The channel-to-key mapping is **not** linear across the 16 channels; channels 8–15 run
  backwards.
- `KEYS_CH_A` is the LSB (XL4067 pin 10 = A) and `KEYS_CH_D` the MSB (pin 13 = D).
- The ADC channel order (AIN2…AIN6) corresponds to groups 1…5, not to TLA2518 "channels 1–5".

---

## 5. LED chain

82 × XL-6028RGBW-WS2812B in one daisy chain:
`TOMO0 (IO35) → R7 499 Ω → LED1 DIN`, `LEDn DO → LED(n+1) DIN`, `LED82 DO → GNDD`.
Each LED has a 100 nF decoupling capacitor on `VCC`; the rail is switched by the TPS22910A
and is the only load on `VCC`. Constant current 12 mA/channel × 4 channels = 48 mA per LED
at full white → 3.94 A total, which exceeds the switch rating (P0-2).

## 6. Ground / decoupling summary as built

| Rail | Capacitance | Where |
|------|-------------|-------|
| `/VUSB` | 1 µF (C12) | root |
| `/VBAT` | 4.7 µF (C14) | power |
| `+4V` | 24.7 µF (C10, C13, C16) | power |
| `+3.3V` | 97.5 µF — 22 µF (C6) + 5×(10 µF + 4.7 µF) + 2 × 1 µF | power + keysgroups + root |
| `+3.3V` 100 nF | 4 (C3, C7, C8, C9) + 5 × 100 nF (per keysgroup) | root/mcu/keysgroups — **none on the power sheet** |
| `VCC` | 230.2 µF including 82 × 100 nF | leds |

---

## 7. Design-data consistency status (2026-10-18)

| Check | Result |
|-------|--------|
| `kicad-cli sch erc` | 108 items: 81 `pin_to_pin` errors (77 of them the intentional wired-OR `HE_AWAKE` outputs), 18 warnings, 4 `power_pin_not_driven` (no `PWR_FLAG` anywhere in the project), 3 `duplicate_pins` (unconnected `PAD` pins on PC1/PC2/S1), 1 `multiple_net_names` (`GND` vs `GNDD` on U5's hidden pin 8), and 1 real error: a stray `hierarchical_label "VUSB"` on the root sheet, which has no parent |
| `kicad-cli pcb drc` | 3 items, all B.Silkscreen warnings (L1/U3 overlap, U8 silkscreen clipped by the board edge); **0 unconnected pads**, 0 clearance violations |
| Schematic ↔ PCB | 329 footprints, 329 reference designators, **0** pad/net mismatches |
| Sub-sheet pins ↔ labels | all 8 sheets match |
| SPICE suite | 17/17 simulations run; 0 simulation errors; 4 requirement checks open and attributed to P0-2/P0-5 |

## 8. Documentation map

| Document | Contents |
|----------|----------|
| `AGENTS.md` | repo layout, priority, review workflow |
| `docs/architecture.md` | this file — verified facts about the current design |
| `docs/improvement-plan.md` | audit findings, graded P0/P1/P2, with re-verification status |
| `hardware/spice/plan.md` | simulation plan and matrix |
| `hardware/spice/models/model-inventory.md` | every model, its datasheet anchor and its gaps |
| `hardware/spice/reports/findings.md` | per-simulation results and interpretation |
| `hardware/spice/reports/simulation-summary.md` | generated pass/fail table (do not edit) |
