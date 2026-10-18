# KeysDock SPICE Simulation Plan

## Objective

Validate the KeysDock rev 0.3.2 hardware (ESP32-S31-WROOM-3 + TUSB320LAI) across power,
analog and reliability domains before fabrication, and keep the board's documented
assumptions honest.

**Re-baselined 2026-10-18.** The previous revision of the suite passed 17/17 but several
numbers were model artefacts (inverted TVS junctions, a Schottky stand-in for a silicon
rectifier, a mux that could never turn off, an instant wake detector). Those are fixed; see
`reports/findings.md` section 0 for the list and `models/model-inventory.md` for what each
model is now anchored to.

Netlist cross-check: every circuit value is taken from a netlist exported with
`kicad-cli sch export netlist --format kicadsexpr hardware/keysdock.kicad_sch`, and the
schematic was re-verified to be identical to the PCB pin-for-pin on the same date.

## Toolchain

ngspice 47, batch mode, **without** `-r` (a rawfile suppresses all `.print`/`.meas` output).

```bash
cd hardware/spice
python3 scripts/run_all.py            # all 17
python3 scripts/run_all.py -k SP12    # one
```

`run_all.py` parses every `.meas` value out of the log, evaluates a requirement table, and
writes `results/summary.json` plus `reports/simulation-summary.md`. Requirements that are
expected to fail while a known schematic issue is open are listed in `KNOWN_OPEN` and
reported as `KNOWN-OPEN` rather than as failures, so a red run always means something new.
`results/*.raw` and `results/*.log` are scratch output and are gitignored.

## Model sourcing strategy

1. **First-party manufacturer models** where they exist and are ngspice-compatible.
2. **Third-party open-source libraries** — checked, no matches for these parts.
3. **Custom behavioral models** built from the datasheets in `hardware/docs/`, with the
   datasheet anchor recorded in the model header and in `models/model-inventory.md`.

## Simulation matrix

| ID | Title | Circuit | Key metrics | Priority | Status |
|----|-------|---------|-------------|----------|--------|
| SP01 | VBAT monitor divider & ADC range | `sp01_vbat_divider.cir` | AIN7 vs VBAT | P0 | PASS |
| SP02 | BQ24074 power path & charge modes | `sp02_charger.cir` | SYS, ICHG, EN1/EN2 table, supplement | P0 | PASS |
| SP03 | TPS62142 regulation & load step | `sp03_buck.cir` | Vout regulation, dip, soft-start | P0 | PASS |
| SP04 | Hall → mux → ADC signal chain | `sp04_hall_mux_adc.cir` | Channel-switch settling vs 400 ns | P0 | PASS |
| SP05 | Mux off-channel crosstalk | `sp05_mux_crosstalk.cir` | Common-node ripple vs assumed COFF | P1 | PASS (parameter study) |
| SP06 | GNDA/GNDD star ground noise | `sp06_ground_noise.cir` | GNDA bounce + ADC ref error, 2 scenarios | P1 | PASS |
| SP07 | +3.3 V PDN impedance | `sp07_pdn_impedance.cir` | \|Z\| vs frequency | P1 | PASS |
| SP08 | Hall sleep / wake latency | `sp08_sleep_wake.cir` | t_wake vs the 12.5 ms poll interval | P1 | PASS |
| SP09 | VBUS + EN-net ESD/TVS | `sp09_usb_vbus_tvs.cir` | Clamp voltages, R5 series-resistor effect | P0-4/P0-5 | P0-5 KNOWN-OPEN |
| SP10 | USB data-line protection + R19/R20 | `sp10_usb_data_tvs.cir` | Clamp, edge, swing attenuation | P0-3 | PASS |
| SP11 | ADC acquisition vs source Z / window | `sp11_adc_sampling.cir` | Residual error in LSB | P1 | PASS |
| SP12 | TPS22910A LED inrush & budget | `sp12_led_load_switch.cir` | Inrush, VCC droop, steady current | P0-2 | KNOWN-OPEN |
| SP13 | S3 + D1 blocking behaviour | `sp13_vbat_ripple.cir` | pos1/pos3, silicon vs Schottky | P1 | PASS |
| SP14 | ESP32-S31 power-up / strapping | `sp14_strapping.cir` | EN RC timing, boot straps, EN1/2 default | P1 | PASS |
| SP15 | Buck inductor ripple | `sp15_inductor_ripple.cir` | ΔIL and peak at 1 A and 2 A | P2 | PASS |
| SP16 | BQ24074 TS bias compliance | `sp16_ts_bias.cir` | TS window + CHG gating, incl. control case | P0 | PASS |
| SP17 | TUSB320 VBUS_DET + periphery | `sp17_tusb320_vbus_det.cir` | Threshold vs datasheet window, DC load | P1 | PASS |

## Not covered by SPICE (needs bench or layout review)

- USB 2.0 High-Speed eye diagram / impedance — no module IBIS from Espressif (P0-3).
- TPS62142 loop stability, ripple and light-load PFM — model is ideal-source + Ron.
- ADC INL/DNL, mux charge injection, LED data-path timing.
- PCB-level items: GNDA/GNDD bridge placement, antenna keep-out, decoupling placement.
  DRC/ERC are handled by `kicad-cli`, not by SPICE.

## How to add a simulation

1. Add `circuits/spNN_name.cir` with a header quoting the **datasheet anchor** for every
   value taken from a datasheet, and a comment listing what the model does *not* cover.
2. Register it in `SIMS` and add its `REQUIREMENTS` entries in `scripts/run_all.py`.
3. Prefer an explicit assertion over a narrative number in the report. If a design issue is
   known and open, add it to `KNOWN_OPEN` with the audit item id rather than weakening the
   requirement.
