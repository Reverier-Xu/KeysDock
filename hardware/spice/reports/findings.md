# KeysDock SPICE Simulation Findings

**Baseline**: rev 0.3.2 schematic (ESP32-S31-WROOM-3 + TUSB320LAI), netlist re-verified 2026-10-18.
**Toolchain**: ngspice-47, batch mode, run with `python3 scripts/run_all.py`.
**Companion audit**: `docs/improvement-plan.md`.
**Architecture reference**: `docs/architecture.md`.

`run_all.py` now parses every `.meas` value out of the run log, checks it against an
explicit requirement table, and flags known-open schematic issues separately from new
regressions. `results/summary.json` is the machine-readable record; this file is the
narrative.

> Batch-mode note: `-r rawfile` suppresses all `.print`/`.meas` output, so the runner
> deliberately does not pass it. `.raw`/`.log` files are scratch output and are not
> tracked in git.

---

## 0. What changed in this revision of the simulation suite

The earlier suite passed 17/17 but several "results" were artefacts of the models
rather than of the board. Fixed here:

| # | Problem | Consequence |
|---|---------|-------------|
| 1 | All three TVS models had the junction the wrong way round (`D IO GND` = forward diode) | SP09/SP10 reported 0.7–1.9 V "clamps"; a real TVS breaks down at its BV |
| 2 | `SM4007PL` was modelled as a 40 V Schottky; it is a 1000 V **silicon** rectifier | SP13 made OFF-position charging look ~0.4 V better than reality |
| 3 | `XL4067TS` had a fixed 200 Ω from IN to OUT in parallel with the switch | a channel could never turn off; SP04's "settling" was measuring nothing |
| 4 | That same channel used `V(IN,OUT)` in a G source → negative resistance | the model was latently unstable; SP04 diverged as soon as it was actually used |
| 5 | `TLA2518_AFE` used RSW = 500 Ω **and** put a fixed 500 Ω in parallel, never holding the sample cap | real RSW is 150 Ω; acquisition error was meaningless |
| 6 | `SC4823S6` ignored the AWAKE input, detected \|dB\| instead of a VOUT drop, and had no 12.5 ms poll | SP08 reported t_wake = 0.3 µs; the real worst case is 12.5–15 ms |
| 7 | `TPS62142` used ISS/TR = 1 µA (datasheet 2.5 µA) and UVLO 2.0 V (datasheet 2.7 V) | soft-start was modelled 2.4× too slow; the reported 2.98 V "dip" was a model artefact |
| 8 | `TUSB320` used Iq = 37 µA (datasheet 70 µA) and modelled CC as a leakage instead of the 5.1 kΩ Rd | CC loading unrepresented; SP17 supply current wrong |
| 9 | `BQ24074` hard-coded ITERM = 40 mA | datasheet eq. 4/5 gives 40 mA (USB100) / 120 mA (other modes); now derived from R17 |
| 10 | SP02 instantiated two battery models in parallel per case | fast-charge current read 0.538 A instead of 1.076 A |
| 11 | SP09 put TS24CA on VBUS | the board protects VBUS with D2 (TPD1E10B06); TS24CA is on the ESP32 EN net |
| 12 | `run_all.py` flagged any occurrence of the word "error"; SP11's own title contains it | permanent false positive |
| 13 | `scripts/parse_results.py` regenerated `findings.md` from ESP32-C6-era variable names | deleted; it would have destroyed this document |
| 14 | `keysdock.net` in this directory was a stale June netlist referencing deleted parts | deleted |

Parameter values are now traced to the datasheets in `hardware/docs/`; anything that
could not be traced is marked **UNVERIFIED** below and in the model headers.

---

## SP01 — VBAT divider / ADC input range (P0) — PASS

- AIN7 = **2.100 V @ VBAT = 4.2 V** (0.500 ratio), 2.250 V @ 4.5 V, 1.500 V @ 3.0 V.
- R8/R9 = 100 kΩ/100 kΩ into GNDA, C3 = 100 nF filter.
- The old over-range fault (R9 to +3.3 V) stays fixed; AIN7 ≤ 2.25 V ≪ AVDD 3.3 V over the
  whole cell range. ✅

## SP02 — BQ24074 power path, input-limit modes, charging (P0) — PASS

Programmed from the netlist: ILIM R15 = 1.10 kΩ → 1.464 A; ISET R18 = 750 Ω → 1.187 A;
ITERM R17 = 3 kΩ → **40 mA in USB100 / 120 mA in ILIM mode**; TMR R16 = 47 kΩ ≈ 6.3 h;
TS R14 = 10 kΩ to GND (verified separately in SP16); ~CE tied low = always enabled.

| Case | EN2/EN1 | SYS | ICHG |
|------|---------|-----|------|
| A power-on default | 0/0 (USB100) | **3.437 V** | **0 A** (system 330 mA > 100 mA limit → battery supplement) |
| B ILIM mode | 1/0 | **4.383 V** | **1.076 A** (= min(KISET/750 Ω, 1.464 A − I_SYS)) |
| C standby | 1/1 | 3.437 V | 0 A ✅ (charging disabled) |
| A with USB removed | — | 3.487 V | — (battery follows) |

- Confirms audit **P1-2**: the default 100 mA limit plus a ~330 mA system load forces
  battery-supplement mode and a **3.44 V P,+4V rail**, which is only 60 mV above the
  TPS62142's UVLO. Firmware must move EN2/EN1 early. ✅
- Note: earlier audit text quoted ITERM = 25 mA. Datasheet eq. 4/5 give 40/120 mA.

## SP03 — TPS62142 buck (P0) — PASS

- Output bank = 97.5 µF (C6 22 µF + 5×(10 µF + 4.7 µF) + 2×1 µF).
- `vout_reg` = **3.260 V** at a 0.8 A burst; with VIN at 3.45 V the output holds
  **3.295 V**; worst transient dip in the window = 3.260 V (no collapse).
- Soft-start with C11 = 3.3 nF and the corrected ISS/TR = 2.5 µA is ≈ **1.06 ms**, not the
  ~10 ms the old model implied. The previously reported "2.978 V dip during soft-start"
  was the model's own slow ramp, not a board behaviour.
- The model cannot represent the AGND/PGND split (audit P0-1); that is a netlist issue.

## SP04 — Hall → XL4067TS → TLA2518 signal chain (P0) — PASS

- Hall output steps to 100 Gs → 1.980 V; the interesting event is a **channel switch**
  (Y0 → Y1, a 330 mV step on the mux common node).
- Settling to ½ LSB (0.4 mV) after the address edge = **30.7 ns** against a 400 ns
  acquisition window → **13× margin**. Total held-sample error −0.07 µV.
- Settling network is (Ron 200 Ω + RSW 150 Ω) × (Cout 20 pF + CSH 12 pF); the mux Ron of
  200 Ω is a deliberately conservative value because the datasheet only tabulates Ron at
  VCC ≥ 4.5 V while the board runs the muxes at 3.3 V.
- **UNVERIFIED**: the XL4067 datasheet has no capacitance, charge-injection or timing
  table at all, so the 5 pF / 20 pF / off-capacitance numbers are engineering estimates.
  Charge injection is not modelled, so the reported error is a lower bound.

## SP05 — Mux crosstalk (P1) — PASS (parameter study)

- Selected channel sits at 1.650 V; a neighbour channel is driven with 1 V amplitude at
  1 MHz (worst-case probe; real hall bandwidth is ≤300 kHz).
- Off-channel feedthrough onto the common node = **0.50 mV peak-to-peak ≈ 0.62 LSB** with
  the assumed off-capacitance COFF = 0.2 pF.
- **This is a parameter study, not a datasheet result.** Off-isolation is not specified for
  the XL4067, and the earlier revision simply hard-coded a 0.1 % leakage factor, which
  asserted the answer. Measure the real part before relying on the number.

## SP06 — GNDA / GNDD star ground (P1) — PASS

Two independent injections were simulated:

| Scenario | GNDA bounce (pp) | ADC reference error (pp) |
|----------|------------------|--------------------------|
| A: 1 A LED step returning in GNDD | 1.005 mV | **1.00 mV ≈ 1.2 LSB** |
| B: buck power-stage current forced through the single NT1 bridge | 0.300 mV | 0.221 mV ≈ 0.27 LSB |

Scenario B is the **audit P0-1 consequence**: with U3 AGND tied to GNDA while PGND/EP are
tied to GNDD, the switching return current has to cross the one 1 mΩ bridge. Even so the
injected error stays below ~1.2 LSB, so P0-1 is a *ground-domain cleanliness* defect rather
than an immediate measurement failure — but it is the only current path that couples the
power stage into the analog reference, and it violates the datasheet's mandatory
AGND = PGND = pad connection. Re-run this scenario after the layout fix with the excitation
moved to the buck PGND.

## SP07 — +3.3 V PDN impedance (P1) — PASS

| Frequency |  \|Z\| |
|-----------|---|
| 10 kHz | 45.3 mΩ |
| 100 kHz | 8.75 mΩ |
| 1 MHz | 4.13 mΩ |
| 10 MHz | 3.64 mΩ |
| peak over 10 Hz…100 MHz | 50 mΩ (regulator DC output impedance) |

## SP08 — Sleep / wake timing (P1) — PASS, headline number corrected

- Sleep asserted at 100 µs; magnet moves −200 Gs at 2 ms.
- The SC482X only evaluates the field every **tinterval = 12.5 ms (typ) / 15 ms (max)** in
  sleep mode, and it wakes on a **VOUT decrease > 0.4 V** (≈121 Gs at 3.3 mV/Gs) — not on
  |ΔB| and not instantaneously.
- AWAKE falls at the first poll after the step: **t_wake = 12.55 ms** → latency **10.55 ms**
  from the magnet movement; the true worst case is one full interval (12.5 ms typ, **15 ms
  max**).
- The earlier "t_wake ≈ 0.3 µs" was wrong by more than four orders of magnitude. Firmware
  latency budgets must allow ~15 ms for the wake path.
- VOUT is 0 V (high-Z) while asleep ✅; the 78 internal 1 MΩ pull-ups in parallel
  (~12.8 kΩ) hold SAKI_MOVE high ✅.

## SP09 — VBUS protection and the EN-net TVS (P0-4 / P0-5) — P0-5 KNOWN-OPEN

| Case | Result |
|------|--------|
| VBUS + D2 (TPD1E10B06), rated 6 A 8/20 µs surge | clamp **10.96 V** ✅ |
| VBUS + C12, fast 30 A / <1 ns ESD strike | VBUS only reaches **1.212 V** — the 1 µF cap absorbs the whole charge and the TVS never conducts |
| EN net + S1 (TS24CA) + R5 100 Ω, slow 30 V overdrive | EN pin reaches **28.57 V** while the TVS side is only 14.27 V ✗ |

- The last row is **audit P0-5 quantified**: R5's 100 Ω sits in the ESD return path and adds
  ~14 V; and even without R5 the 24 V-class TS24CA clamps far above the ESP32 EN pin's
  absolute maximum (≈3.6 V). The part provides no useful EN protection either way.
- The TS24CA parameter set is **UNVERIFIED** (the supplied datasheet is a scan without a
  parameter table) — audit P2-5.

## SP10 — USB data-line protection and R19/R20 (P0-3) — PASS with a corrected rationale

- DP clamp into a 30 A strike = 38.8 V. This is the model extrapolated far past the
  datasheet's 5 A TLP point (10 V @1 A, 14 V @5 A) and should not be quoted as a device
  rating — a real TPD4E05U06 compresses at high current.
- 45 Ω line, 10–90 % edge: **0.32 ns with 22 Ω vs 0.32 ns with 0 Ω** — the 0.5 pF array
  capacitance (11 ps of RC) does not degrade the edge at all.
- What the 22 Ω *does* do is attenuate the swing into a 45 Ω load: settled level
  **0.269 V with 22 Ω vs 0.400 V with 0 Ω (−33 %)**.
- **Corrected rationale for P0-3**: the earlier claim that "22 Ω plus the ESD capacitance
  together degrade the 480 Mbps eye" is not supported — the capacitance term is negligible.
  The real objections are (a) the USB 2.0 HS source-termination/impedance requirement for
  the S31 HS PHY and (b) the swing loss above. A proper HS eye diagram on hardware (or
  module IBIS, which Espressif does not publish) is the right closure, not SPICE.

## SP11 — ADC acquisition vs source impedance (P1) — PASS

Settling network (Rsrc + RSW 150 Ω) × (Cout 20 pF + CSH 12 pF); 1 LSB = 806 µV.

| Source | Acquisition window | Residual error |
|--------|--------------------|----------------|
| 350 Ω (real scan path) | 400 ns | ≈0 µV ✅ |
| 2 kΩ | 400 ns | 345 µV = 0.43 LSB ✅ |
| 2 kΩ | 200 ns | 7.59 mV = **9.4 LSB** ✗ |

- Acquisition is not the limiting factor at the design's 400 ns window; it becomes one if
  the SPI clock is run fast enough to shrink the window below ~250 ns with a high-impedance
  source. No quantiser, no charge injection and no ESD clamp diodes are modelled, so these
  are lower bounds.

## SP12 — TPS22910A LED load switch (P0-2) — KNOWN-OPEN

- VCC bank = C15 1 µF + C32 1 µF + C33/C34 10 µF + C35/C36 100 µF + 82×100 nF = **230.2 µF**.
  (The audit previously said 239.2 µF — that double-counted the per-LED decoupling, which
  is already lumped inside the LED chain model. C32 is 1 µF, not 10 µF.)
- Switch-on inrush **peak 20.40 A**; VCC collapses to **1.371 V**; the +4 V rail dips to
  1.340 V. Steady state at full white = **3.936 A**, VCC 3.573 V (0.21 Ω total source
  impedance = 0.15 Ω + 60 mΩ Ron).
- TPS22910A is a 2 A device with **no current limit**; the model's ±30 A clamp is a numeric
  guard, not a rating.
- Confirms **P0-2**: a slow-slew switch (TPS22913B-class) or a controlled pre-charge is
  required, and firmware must cap LED current regardless (USB-default ≈300 mA, battery
  ≤2 A). The three failing checks are listed as known-open in `run_all.py`.

## SP13 — S3 slide switch + D1 (P1) — PASS, conclusion changed

Both diode options were simulated against the real topology (charger BAT pin = S3 common;
pos1 = direct; pos3 = through D1; 13 Ω system-load equivalent applied only while the OFF
position is checked).

| Case | vnet | Battery current (pos/neg = discharge/charge) |
|------|------|----------------------------------------------|
| pos1, no USB, load | 3.700 V | battery carries the load ✅ |
| pos3, no USB, load | ≈0 V | discharge blocked ✅ |
| pos3 + USB, **SM4007PL silicon (as built)** | 4.197 V | **+2.5 mA — no charging** |
| pos3 + USB, SS14 Schottky (what-if) | 4.058 V | **−67.4 mA — charges** |

- **This changes audit P1-5.** With the part actually fitted there is no meaningful
  OFF-position charging: a silicon rectifier drops ~0.71 V at these currents, which is more
  than the 4.2 V − 3.7 V headroom, so the cell only ever reaches ≈3.49 V. The old "71 mA
  still charges the battery" result came from the Schottky stand-in.
- If OFF-position charging is intended, either fit a Schottky (SS14-class, SOD-123FL) or
  accept that pos3 means "storage / no discharge" only. If it is *not* intended, D1 is doing
  nothing useful and could be a 0 Ω link (losing the reverse-blocking behaviour).

## SP14 — ESP32-S31 power-up and strapping (P1) — PASS

- 3V3 rail stable at 4 ms; EN (R2 10 k / C1 1 µF) crosses VIH at **15.88 ms** → tSU satisfied.
- No button: IO61 = 3.30 V, IO60 = 3.30 V → **SPI boot** ✅.
- BOOT_0 pressed (S2 → R6 100 Ω): IO61 = 0.033 V, IO60 = 3.30 V → **joint download boot** ✅.
- BQ24074 EN1/EN2 = 0 V while the MCU is in reset (285 kΩ internal pulldowns) → default
  USB100, consistent with SP02 case A.
- The S1/R5 EN-net ESD branch is not modelled here; see SP09.

## SP15 — Buck inductor ripple (P2) — PASS

FSW is tied to GND on the board → **2.5 MHz** (datasheet: "low ≈ 2.5 MHz"). D ≈ 0.75.

| Load | IL min | IL max | ΔIL | Vout |
|------|--------|--------|-----|------|
| 1.0 A | 0.969 A | 1.148 A | 0.179 A | 3.242 V |
| 2.0 A | 1.899 A | 2.062 A | 0.164 A | 3.147 V |

- At the board's realistic peak (~0.9 A: module 0.8 A burst + 47 mA sensors + housekeeping)
  the inductor peak is ~1.05 A — ample margin.
- At a 2 A *continuous* load the peak reaches 2.06 A, still under the TPS62142's minimum
  current limit (2.45 A), but that is at the IC's continuous rating and not an operating
  point. (The earlier report quoted a 2.08 A *extrapolation*; both load points are now
  simulated.)

## SP16 — BQ24074 TS bias compliance (P0) — PASS

- Board network (R14 = 10 kΩ to GND, datasheet NTC-disabled): **V(TS) = 0.750 V** inside the
  0.30–2.10 V window, CHG asserted low (charging allowed) ✅.
- Control case (22 kΩ/47 kΩ divider referenced to VIN): V(TS) = 4.530 V > VCOLD → TS fault,
  CHG stays high ✅.

## SP17 — TUSB320LAI VBUS_DET and periphery (P1) — PASS

- Divider: R31 100 kΩ + R27–R30 4×200 kΩ = **900 kΩ** (datasheet RVBUS 855/887/920 kΩ),
  internal RVBUS_PD = 95 kΩ.
- VBUS_DET = **0.4774 V @ VBUS = 5 V**; attach threshold **VBUS = 3.299 V**, inside the
  datasheet 2.95–3.8 V window ✅; DC load on VBUS = 5.03 µA.
- Model/periphery now match the board: PORT = L (UFP), ADDR = L (**I2C 7-bit address
  0x47**), EN_N tied low (permanently enabled; datasheet requires ≥50 ms low after VDD),
  ID/INT_N 200 kΩ pull-ups, CC1/CC2 internal 5.1 kΩ Rd (which is why no external 5.1 kΩ CC
  resistors are needed).
- Not modelled: the 2 ms VBUS debounce, the CC role/current-mode state machine, the I2C
  register file.

---

## Requirement checks that are deliberately reported as KNOWN-OPEN

`run_all.py` keeps these visible without failing the run, so that a red suite always means
"something new". Each maps to an open item in `docs/improvement-plan.md`.

| Metric | Value | Requirement | Issue |
|--------|-------|-------------|-------|
| SP12 `ipeak` | 20.40 A | < 2 A | P0-2 inrush into 230 µF |
| SP12 `iload` | 3.936 A | < 2 A | P0-2 LED chain exceeds the switch rating |
| SP12 `vcc_min` | 1.371 V | > 2.5 V | P0-2 VCC collapses during switch-on |
| SP09 `en_clamp` | 28.57 V | < 3.6 V | P0-5 TS24CA behind R5 100 Ω on EN |

If one of these starts passing, the runner prints a `NOTE ... now passes` line so the audit
trail gets updated.

## Residual limitations of this suite

1. No charge injection, no ADC quantiser/INL, no ESD clamp diodes in the TLA2518 model.
2. No IBIS-level USB 2.0 HS eye analysis is possible (Espressif publishes no module IBIS).
3. The XL4067 behaviour is static-parameter-only in the datasheet; capacitance and
   crosstalk numbers are assumptions (SP05) and the Ron used is a 3.3 V extrapolation.
4. The TS24CA parameter set is unverified (scanned datasheet).
5. TPS62142 is an ideal-source + Ron model: no current-mode loop, no slope compensation, no
   PFM at light load, so ripple and loop stability still need bench verification.
6. ESP32-S31 has no SPICE model; it is modelled as a current-step load (SP03) and an RC
   strapping network (SP14).
