#!/usr/bin/env python3
"""Run all KeysDock SPICE simulations, extract .meas results and check them
against explicit engineering requirements.

rev 0.3.2-fix changes:
  * metrics are now the actual .meas values parsed out of the ngspice log,
    not a naive "does the word error appear anywhere" grep. That grep also
    matched the AC-analysis title of SP11 ("... acquisition error vs source
    impedance") and produced a permanent false positive.
  * every simulation carries explicit REQUIREMENTS. A requirement that is not
    met is reported separately from a simulation failure, so a red run tells
    you whether the model broke or the design does not meet spec.
  * this script supersedes scripts/parse_results.py, which regenerated
    reports/findings.md from stale ESP32-C6-era variable names and would have
    destroyed the current findings document if anyone ran it.

Usage:  python3 scripts/run_all.py [-k SP12]
Exit code is non-zero if any simulation errored OR any requirement failed.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CIRCUITS = ROOT / "circuits"
RESULTS = ROOT / "results"
REPORTS = ROOT / "reports"

RESULTS.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

SIMS = {
    "SP01": "sp01_vbat_divider.cir",
    "SP02": "sp02_charger.cir",
    "SP03": "sp03_buck.cir",
    "SP04": "sp04_hall_mux_adc.cir",
    "SP05": "sp05_mux_crosstalk.cir",
    "SP06": "sp06_ground_noise.cir",
    "SP07": "sp07_pdn_impedance.cir",
    "SP08": "sp08_sleep_wake.cir",
    "SP09": "sp09_usb_vbus_tvs.cir",
    "SP10": "sp10_usb_data_tvs.cir",
    "SP11": "sp11_adc_sampling.cir",
    "SP12": "sp12_led_load_switch.cir",
    "SP13": "sp13_vbat_ripple.cir",
    "SP14": "sp14_strapping.cir",
    "SP15": "sp15_inductor_ripple.cir",
    "SP16": "sp16_ts_bias.cir",
    "SP17": "sp17_tusb320_vbus_det.cir",
}

# ---------------------------------------------------------------------------
# Derived metrics: (name, operand_a, op, operand_b).
# An operand is either another measured value or a literal like "2m".
# ---------------------------------------------------------------------------
DERIVED = {
    "SP04": [
        # settling after the channel-switch edge, vs the 400ns acquisition window
        ("t_settle_after_edge", "t_settle", "-", "t_addr50"),
    ],
    "SP05": [
        ("ripple_pp_mv", "rip_max", "-", "rip_min"),
    ],
    "SP08": [
        # the magnet moves at t = 2ms; latency = time from the step to AWAKE low
        ("t_wake_latency", "t_wake", "-", "2m"),
    ],
    "SP15": [
        ("dil_1a", "il_max_1a", "-", "il_min_1a"),
        ("dil_2a", "il_max_2a", "-", "il_min_2a"),
    ],
}

_SUFFIX = {"": 1.0, "t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3,
           "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}


def _num(x):
    if isinstance(x, (int, float)):
        return float(x)
    m = re.fullmatch(r"([-+0-9.eE]+)([A-Za-z]*)", str(x))
    if not m:
        raise ValueError(f"bad numeric literal {x!r}")
    return float(m.group(1)) * _SUFFIX[m.group(2).lower()]

# ---------------------------------------------------------------------------
# Engineering requirements.
#   (metric, op, limit, unit, note)
# ops: between(lo,hi) / lt / gt
# ---------------------------------------------------------------------------
REQUIREMENTS = {
    "SP01": [
        ("ain7_at42", "between", (2.05, 2.15), "V", "AIN7 = VBAT/2 at 4.2V (R8/R9 100k/100k)"),
        ("ain7_at45", "lt", 2.4, "V", "AIN7 must stay below AVDD 3.3V even at VBAT=4.5V"),
    ],
    "SP02": [
        ("sysb_avg", "between", (4.30, 4.45), "V", "ILIM mode: SYS regulated ~4.4V"),
        ("ichgb_avg", "between", (0.90, 1.25), "A", "fast-charge current ~1.19A (KISET/750R)"),
        ("ichga_avg", "lt", 0.01, "A", "USB100 default + 330mA system load => supplement, no charge"),
        ("ichgc_avg", "lt", 0.01, "A", "EN1=EN2=1 must disable charging (standby)"),
        ("sysa_avg", "between", (3.35, 3.55), "V", "USB100 supplement mode SYS = VBAT-50mV"),
        ("sysa_nousb", "between", (3.30, 3.60), "V", "no-USB: SYS follows the battery"),
    ],
    "SP03": [
        ("vout_reg", "between", (3.20, 3.35), "V", "+3.3V regulation at 0.8A burst"),
        ("vout_drop", "gt", 3.15, "V", "still regulated with VIN = 3.45V (battery boundary)"),
        ("vout_min", "gt", 2.90, "V", "worst-case transient dip"),
    ],
    "SP04": [
        ("t_settle_after_edge", "lt", 400e-9, "s", "must settle inside the 400ns acquisition window"),
        ("err_chain", "between", (-0.4, 0.4), "mV", "held sample within 1/2 LSB of the hall output"),
    ],
    "SP05": [
        ("com_dc", "between", (1.640, 1.660), "V", "common node tracks the selected channel"),
        ("ripple_pp_mv", "lt", 5.0, "mV", "off-channel feedthrough (ASSUMES COFF=0.2pF; unverified)"),
    ],
    "SP06": [
        ("gnda_a_pp", "lt", 5e-3, "V", "GNDA bounce from a 1A LED step in GNDD"),
        ("gnda_b_pp", "lt", 5e-3, "V", "GNDA bounce from the buck return through the single bridge"),
        ("adc_a_err", "lt", 2.0, "mV", "ADC reference error from scenario A (<2.5 LSB)"),
        ("adc_b_err", "lt", 2.0, "mV", "ADC reference error from scenario B (<2.5 LSB)"),
    ],
    "SP07": [
        ("z_1meg", "lt", 0.05, "ohm", "|Z| of +3.3V at 1MHz"),
        ("z_10meg", "lt", 0.10, "ohm", "|Z| of +3.3V at 10MHz"),
        ("z_peak", "lt", 0.10, "ohm", "peak |Z| over 10Hz..100MHz"),
    ],
    "SP08": [
        ("t_wake_latency", "lt", 15.1e-3, "s", "worst case = one poll interval (datasheet max 15ms)"),
        ("vout_asleep", "lt", 0.1, "V", "VOUT must be high-Z in sleep mode"),
    ],
    "SP09": [
        ("vbus_surge_clamp", "lt", 20.0, "V", "VBUS clamp under the rated 6A 8/20us surge"),
        ("vbus_fast_max", "lt", 5.0, "V", "C12 1uF alone absorbs a 30A fast ESD strike"),
        ("en_clamp", "lt", 3.6, "V", "EN pin must stay inside the ESP32 absolute max (P0-5)"),
    ],
    "SP10": [
        ("dp_clamp", "lt", 45.0, "V", "data-line clamp (model extrapolated past 5A)"),
        ("tr_22ohm", "lt", 1.0e-9, "s", "10-90% edge into a 45 ohm line with R19/R20 = 22 ohm"),
    ],
    "SP11": [
        ("err_350_400ns", "between", (-403.0, 403.0), "uV", "real scan path, 400ns window, < 1/2 LSB"),
        ("err_2k_400ns", "between", (-403.0, 403.0), "uV", "2k source, 400ns window, < 1/2 LSB"),
    ],
    "SP12": [
        ("ipeak", "lt", 2.0, "A", "TPS22910A is rated 2A continuous, no current limit (P0-2)"),
        ("iload", "lt", 2.0, "A", "steady full-white LED chain current (P0-2)"),
        ("vcc_min", "gt", 2.5, "V", "VCC must not collapse during switch-on"),
    ],
    "SP13": [
        ("vbat_on_a", "between", (3.55, 3.80), "V", "S3 pos1: battery can carry the 13 ohm system load"),
        ("vbat_off_a", "lt", 1.00, "V", "S3 pos3 + 13 ohm load: D1 must block discharge"),
        ("ichg_off_a", "between", (-0.01, 0.01), "A", "S3 pos3 + USB: silicon D1 cannot charge a 3.7V cell (P1-5)"),
    ],
    "SP14": [
        ("t_en_vih", "between", (5e-3, 25e-3), "s", "EN RC crosses VIH only after the rail is stable"),
        ("io61a_en", "gt", 3.0, "V", "BOOT_0 released -> SPI boot"),
        ("io61b_en", "lt", 0.5, "V", "BOOT_0 pressed -> joint download boot"),
        ("io60_en", "gt", 3.0, "V", "BOOT_1 released"),
        ("en1_rst", "lt", 0.1, "V", "BQ24074 EN1 reads low while the MCU is in reset"),
    ],
    "SP15": [
        ("il_max_1a", "lt", 2.0, "A", "inductor peak at the realistic ~1A load"),
        ("il_max_2a", "lt", 2.45, "A", "inductor peak at a 2A load vs ILIMF min 2.45A (2A is the IC rating)"),
        ("vout_1a", "between", (3.20, 3.35), "V", "regulation at 1A"),
    ],
    "SP16": [
        ("ts_good_v", "between", (0.30, 2.10), "V", "R14 = 10k to GND is inside the TS window"),
        ("chg_good_v", "lt", 0.5, "V", "charging allowed with the board TS network"),
        ("ts_bad_v", "gt", 2.10, "V", "control case: VIN-referenced divider must fault"),
        ("chg_bad_v", "gt", 2.5, "V", "control case: CHG de-asserted on TS fault"),
    ],
    "SP17": [
        ("vdet_at5", "between", (0.45, 0.50), "V", "VBUS_DET pin at VBUS = 5V"),
        ("vbus_th", "between", (2.95, 3.80), "V", "attach threshold must sit in the datasheet window"),
        ("iload5", "lt", 10e-6, "A", "DC load on VBUS from the divider"),
    ],
}


# ---------------------------------------------------------------------------
# Requirements that are EXPECTED to fail while a known schematic issue is open.
# They are reported as KNOWN-OPEN instead of FAIL so that a red run always means
# "something new", not "the two problems we already know about". If one of these
# starts passing it is reported as FIXED? so the audit trail gets updated.
# ---------------------------------------------------------------------------
KNOWN_OPEN = {
    "ipeak":    "P0-2 TPS22910A drives 230uF, inrush far beyond the 2A rating",
    "iload":    "P0-2 82 LED full-white chain draws ~3.9A",
    "vcc_min":  "P0-2 VCC collapses during switch-on",
    "en_clamp": "P0-5 TS24CA on EN is a 24V-class part behind R5 100 ohm",
}


# ---------------------------------------------------------------------------
def run_ngspice(sim_id, cir_file, timeout=400):
    log_path = RESULTS / f"{sim_id}.log"
    cmd = ["ngspice", "-b", "-o", str(log_path), str(CIRCUITS / cir_file)]
    try:
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True,
                              timeout=timeout)
        return proc.returncode, (proc.stderr or "") if proc.returncode else ""
    except subprocess.TimeoutExpired:
        return -1, f"Timeout after {timeout}s"
    except Exception as exc:  # pragma: no cover
        return -1, str(exc)


MEAS_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([-+0-9.eE]+)")
FAIL_RE = re.compile(r"^\.meas\s+\w+\s+(\w+)\s+.*failed!", re.MULTILINE)
REAL_ERROR_RE = re.compile(
    r"^(Error:|.*singular matrix|.*timestep too small|.*doAnalyses:.*)", re.MULTILINE
)


def parse_log(log_path):
    """Return (measurements, failed_measures, real_errors)."""
    if not log_path.exists():
        return {}, [], []
    text = log_path.read_text(errors="ignore")
    measurements = {}
    in_block = False
    for line in text.splitlines():
        if line.strip().startswith("Measurements for"):
            in_block = True
            continue
        if in_block:
            if line.strip().startswith("*") or line.strip().startswith("---"):
                in_block = False
                continue
            m = MEAS_RE.match(line.strip())
            if m:
                try:
                    measurements[m.group(1)] = float(m.group(2))
                except ValueError:
                    pass
    failed = sorted(set(FAIL_RE.findall(text)))
    real_errors = [l.strip() for l in REAL_ERROR_RE.findall(text) if l.strip()]
    return measurements, failed, real_errors


def eval_requirement(metric, op, limit, values):
    if metric not in values:
        return None, "metric missing"
    val = values[metric]
    if op == "lt":
        return val < limit, f"{val:.6g} < {limit:.6g}"
    if op == "gt":
        return val > limit, f"{val:.6g} > {limit:.6g}"
    if op == "between":
        lo, hi = limit
        return lo <= val <= hi, f"{lo:.6g} <= {val:.6g} <= {hi:.6g}"
    raise ValueError(op)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", "--only", action="append", default=None,
                    help="run only these sim ids (repeatable)")
    args = ap.parse_args()

    summary = []
    sim_errors = 0
    req_failures = 0

    for sim_id, cir_file in SIMS.items():
        if args.only and sim_id not in args.only:
            continue
        print(f"Running {sim_id}: {cir_file} ...", flush=True)
        rc, err = run_ngspice(sim_id, cir_file)
        measurements, failed_meas, real_errors = parse_log(RESULTS / f"{sim_id}.log")

        values = dict(measurements)
        for name, a, op, b in DERIVED.get(sim_id, []):
            if a not in values:
                continue
            try:
                rhs = values[b] if b in values else _num(b)
            except ValueError:
                continue
            if op == "-":
                values[name] = values[a] - rhs
            elif op == "+":
                values[name] = values[a] + rhs
            elif op == "*":
                values[name] = values[a] * rhs
            elif op == "/":
                values[name] = values[a] / rhs if rhs else float("nan")

        checks = []
        for metric, op, limit, unit, note in REQUIREMENTS.get(sim_id, []):
            ok, detail = eval_requirement(metric, op, limit, values)
            known = KNOWN_OPEN.get(metric)
            checks.append({
                "metric": metric, "op": op,
                "limit": limit if not isinstance(limit, tuple) else list(limit),
                "unit": unit, "note": note,
                "value": values.get(metric),
                "pass": ok, "detail": detail,
                "known_open": bool(known) and not ok,
                "known_open_reason": known,
                "unexpectedly_fixed": bool(known) and ok,
            })

        sim_ok = (rc == 0) and not real_errors and not failed_meas
        blocking = [c for c in checks if not c["pass"] and not c["known_open"]]
        req_ok = not blocking
        if not sim_ok:
            sim_errors += 1
        if not req_ok:
            req_failures += 1

        n_known = sum(1 for c in checks if c["known_open"])
        status = "OK" if (sim_ok and req_ok) else (
            "SIM-ERROR" if not sim_ok else "REQ-FAIL")
        suffix = f", known-open={n_known}" if n_known else ""
        print(f"  -> {status} (rc={rc}, metrics={len(measurements)}, "
              f"checks={sum(1 for c in checks if c['pass'])}/{len(checks)}{suffix})")
        for c in checks:
            if c["unexpectedly_fixed"]:
                print(f"     NOTE {c['metric']} now passes - was listed as open "
                      f"({c['known_open_reason']}); update KNOWN_OPEN")
        if not sim_ok:
            for line in (real_errors[:4] or [err] or failed_meas):
                print(f"     {line}")

        summary.append({
            "id": sim_id,
            "file": cir_file,
            "returncode": rc,
            "sim_ok": sim_ok,
            "requirements_ok": req_ok,
            "status": status,
            "errors": err,
            "real_errors": real_errors,
            "failed_measures": failed_meas,
            "measurements": measurements,
            "derived": {n: values[n] for n, _, _, _ in DERIVED.get(sim_id, []) if n in values},
            "checks": checks,
        })

    summary_path = RESULTS / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = ["# KeysDock SPICE Simulation Summary\n\n"]
    lines.append(f"{len(summary)} simulations, "
                 f"{sim_errors} simulation error(s), "
                 f"{req_failures} simulation(s) with unmet requirements.\n\n")
    lines.append("| Sim | Status | Measured | Requirements |\n")
    lines.append("|-----|--------|----------|--------------|\n")
    for r in summary:
        npass = sum(1 for c in r["checks"] if c["pass"])
        lines.append(f"| {r['id']} | {r['status']} | {len(r['measurements'])} | "
                     f"{npass}/{len(r['checks'])} |\n")

    lines.append("\n## Requirement detail\n\n")
    for r in summary:
        if not r["checks"]:
            continue
        lines.append(f"### {r['id']} — {r['status']}\n\n")
        lines.append("| Metric | Value | Requirement | Result |\n")
        lines.append("|--------|-------|-------------|--------|\n")
        for c in r["checks"]:
            val = "n/a" if c["value"] is None else f"{c['value']:.6g} {c['unit']}"
            if c["op"] == "lt":
                req = f"< {c['limit']:.6g} {c['unit']}"
            elif c["op"] == "gt":
                req = f"> {c['limit']:.6g} {c['unit']}"
            else:
                lo, hi = c["limit"]
                req = f"{lo:.6g} .. {hi:.6g} {c['unit']}"
            if c["pass"]:
                mark = "PASS"
            elif c["known_open"]:
                mark = "KNOWN-OPEN"
            else:
                mark = "**FAIL**"
            lines.append(f"| `{c['metric']}` | {val} | {req} | {mark} |\n")
        for c in r["checks"]:
            if not c["pass"] and not c["known_open"]:
                lines.append(f"\n- unmet: {c['note']}\n")
            elif c["known_open"]:
                lines.append(f"\n- known open (not a new regression): {c['known_open_reason']}\n")
        lines.append("\n")

    (REPORTS / "simulation-summary.md").write_text("".join(lines), encoding="utf-8")

    print(f"\nSummary: {summary_path}")
    print(f"Report:  {REPORTS / 'simulation-summary.md'}")
    print(f"Simulation errors: {sim_errors}   Requirement failures: {req_failures}")
    return 1 if (sim_errors or req_failures) else 0


if __name__ == "__main__":
    sys.exit(main())
