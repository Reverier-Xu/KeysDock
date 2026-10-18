# KeysDock SPICE Simulation Summary

17 simulations, 0 simulation error(s), 0 simulation(s) with unmet requirements.

| Sim | Status | Measured | Requirements |
|-----|--------|----------|--------------|
| SP01 | OK | 3 | 2/2 |
| SP02 | OK | 7 | 6/6 |
| SP03 | OK | 3 | 3/3 |
| SP04 | OK | 5 | 2/2 |
| SP05 | OK | 3 | 2/2 |
| SP06 | OK | 4 | 4/4 |
| SP07 | OK | 5 | 3/3 |
| SP08 | OK | 3 | 2/2 |
| SP09 | OK | 5 | 2/3 |
| SP10 | OK | 5 | 2/2 |
| SP11 | OK | 3 | 2/2 |
| SP12 | OK | 5 | 0/3 |
| SP13 | OK | 8 | 3/3 |
| SP14 | OK | 6 | 5/5 |
| SP15 | OK | 6 | 3/3 |
| SP16 | OK | 4 | 4/4 |
| SP17 | OK | 3 | 3/3 |

## Requirement detail

### SP01 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `ain7_at42` | 2.1 V | 2.05 .. 2.15 V | PASS |
| `ain7_at45` | 2.25 V | < 2.4 V | PASS |

### SP02 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `sysb_avg` | 4.38314 V | 4.3 .. 4.45 V | PASS |
| `ichgb_avg` | 1.07649 A | 0.9 .. 1.25 A | PASS |
| `ichga_avg` | 0 A | < 0.01 A | PASS |
| `ichgc_avg` | 0 A | < 0.01 A | PASS |
| `sysa_avg` | 3.43678 V | 3.35 .. 3.55 V | PASS |
| `sysa_nousb` | 3.48659 V | 3.3 .. 3.6 V | PASS |

### SP03 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `vout_reg` | 3.25987 V | 3.2 .. 3.35 V | PASS |
| `vout_drop` | 3.29498 V | > 3.15 V | PASS |
| `vout_min` | 3.25987 V | > 2.9 V | PASS |

### SP04 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `t_settle_after_edge` | 3.069e-08 s | < 4e-07 s | PASS |
| `err_chain` | -6.6852e-05 mV | -0.4 .. 0.4 mV | PASS |

### SP05 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `com_dc` | 1.65 V | 1.64 .. 1.66 V | PASS |
| `ripple_pp_mv` | 0.502452 mV | < 5 mV | PASS |

### SP06 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `gnda_a_pp` | 0.00100506 V | < 0.005 V | PASS |
| `gnda_b_pp` | 0.000300002 V | < 0.005 V | PASS |
| `adc_a_err` | 0.99999 mV | < 2 mV | PASS |
| `adc_b_err` | 0.221339 mV | < 2 mV | PASS |

### SP07 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `z_1meg` | 0.00413218 ohm | < 0.05 ohm | PASS |
| `z_10meg` | 0.00364271 ohm | < 0.1 ohm | PASS |
| `z_peak` | 0.05 ohm | < 0.1 ohm | PASS |

### SP08 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `t_wake_latency` | 0.0105505 s | < 0.0151 s | PASS |
| `vout_asleep` | 0 V | < 0.1 V | PASS |

### SP09 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `vbus_surge_clamp` | 10.9642 V | < 20 V | PASS |
| `vbus_fast_max` | 1.21198 V | < 5 V | PASS |
| `en_clamp` | 28.5735 V | < 3.6 V | KNOWN-OPEN |

- known open (not a new regression): P0-5 TS24CA on EN is a 24V-class part behind R5 100 ohm

### SP10 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `dp_clamp` | 38.8242 V | < 45 V | PASS |
| `tr_22ohm` | 3.20112e-10 s | < 1e-09 s | PASS |

### SP11 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `err_350_400ns` | -1.58325e-08 uV | -403 .. 403 uV | PASS |
| `err_2k_400ns` | -344.798 uV | -403 .. 403 uV | PASS |

### SP12 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `ipeak` | 20.3969 A | < 2 A | KNOWN-OPEN |
| `iload` | 3.936 A | < 2 A | KNOWN-OPEN |
| `vcc_min` | 1.37149 V | > 2.5 V | KNOWN-OPEN |

- known open (not a new regression): P0-2 TPS22910A drives 230uF, inrush far beyond the 2A rating

- known open (not a new regression): P0-2 82 LED full-white chain draws ~3.9A

- known open (not a new regression): P0-2 VCC collapses during switch-on

### SP13 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `vbat_on_a` | 3.69981 V | 3.55 .. 3.8 V | PASS |
| `vbat_off_a` | -0.000179931 V | < 1 V | PASS |
| `ichg_off_a` | 0.00245785 A | -0.01 .. 0.01 A | PASS |

### SP14 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `t_en_vih` | 0.0158797 s | 0.005 .. 0.025 s | PASS |
| `io61a_en` | 3.3 V | > 3 V | PASS |
| `io61b_en` | 0.0326733 V | < 0.5 V | PASS |
| `io60_en` | 3.3 V | > 3 V | PASS |
| `en1_rst` | 0 V | < 0.1 V | PASS |

### SP15 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `il_max_1a` | 1.14827 A | < 2 A | PASS |
| `il_max_2a` | 2.06234 A | < 2.45 A | PASS |
| `vout_1a` | 3.24218 V | 3.2 .. 3.35 V | PASS |

### SP16 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `ts_good_v` | 0.75 V | 0.3 .. 2.1 V | PASS |
| `chg_good_v` | 0 V | < 0.5 V | PASS |
| `ts_bad_v` | 4.52971 V | > 2.1 V | PASS |
| `chg_bad_v` | 3.3 V | > 2.5 V | PASS |

### SP17 — OK

| Metric | Value | Requirement | Result |
|--------|-------|-------------|--------|
| `vdet_at5` | 0.477387 V | 0.45 .. 0.5 V | PASS |
| `vbus_th` | 3.29921 V | 2.95 .. 3.8 V | PASS |
| `iload5` | -5.02513e-06 A | < 1e-05 A | PASS |

