# SPICE Model Inventory

Baseline: rev 0.3.2, re-verified 2026-10-18. Every row below was re-checked against the
datasheet in `hardware/docs/`; anything that could not be traced is marked **UNVERIFIED**
and the affected simulation says so in its header.

## First-party manufacturer models (reference only)

| Part | Literature | Location | Compatibility |
|------|------------|----------|---------------|
| TPS22910AYZVR | SLVMA45A | `models/vendor/ti/SLVMA45A/` | PSpice; digital primitives do not parse in ngspice 47 |
| TPS62142RGTR | SLVM442B | `models/vendor/ti/SLVM442B/` | PSpice; constructs incompatible with ngspice 47 |
| TLA2528 (TLA2518 family) | SBAM431 | `models/vendor/ti/SBAM431/` | TINA format; not ngspice compatible |

None of these are used in a run; the behavioral models below are.

## Third-party / open-source searches (re-checked 2026-10)

- **ESP32-S31 / S31-WROOM-3** — Espressif ships KiCad libraries and design guidelines only;
  no SPICE and no public IBIS for the USB HS PHY. Modelled as a current-step load (SP03)
  and an RC strapping network (SP14).
- **TUSB320LAi** — TI publishes IBIS only (no SPICE/PSpice transient model). Behavioral
  model written from SLLSEQ8D.
- **TPD4E05U06 / TPD1E10B06** — TI publishes IBIS only; the datasheets do give TLP/surge
  clamp points, which the behavioral models are fitted to.
- KiCad Spice Library, LTwiki, ngspice examples — no matches for XL4067TS, SC4823S6,
  BQ24074 or TLA2518.

## Custom behavioral models

| Part | File | Basis / datasheet anchors | Known gaps |
|------|------|---------------------------|------------|
| BQ24074RGTR | `models/custom/bq24074.lib` | Input-limit table EN1/EN2 (100 mA/500 mA/KILIM/standby); K_ISET = 890, K_ILIM = 1610; ITERM = KITERM·R_ITERM/R_ISET, KITERM 0.01 (USB100) / 0.03 (other), 10 % default when open; TS window 0.30–2.10 V with 75 µA bias; system priority + battery-supplement mode | No thermal loop, no DPPM foldback, no safety timer (board R16 47 kΩ ≈ 6.3 h), no BAT short-check phase, ~CE not ported (board ties it low) |
| TUSB320LAIRWBR | `models/custom/tusb320.lib` | RVBUS_PD = 95 kΩ; VBUS_THR 2.95/3.3/3.8 V; RVBUS ext 855/887/920 kΩ; RCC_D (Rd) = 5.1 kΩ; IUNATTACHED/IACTIVE_UFP = 70 µA; Rp_ODext 200 kΩ, Rp_TLext 4.7 kΩ; ADDR = L → I2C 0x47; EN_N low ≥50 ms after VDD | CC role/current-mode state machine, Try.SRC/SNK, I2C register file, 2 ms VBUS debounce, dead-battery Rd |
| TPS62142RGTR | `models/custom/tps62142.lib` | Fixed 3.3 V; ISS/TR = 2.5 µA into the 3.3 nF C11 (t_SS ≈ 1.06 ms); internal 0.8 V reference; VUVLO = 2.7 V; FSW = GND → ~2.5 MHz; DEF = GND → nominal; PG at 95 % | Ideal source + 50 mΩ: no current-mode loop, no slope compensation, no current limit, no PFM at light load. **Cannot** represent the AGND/PGND domain split (SP03 ties both to node 0) |
| TLA2518 AFE | `models/custom/tla2518_afe.lib` | RSW = 150 Ω typ (Fig. 22), CSH = 12 pF | No quantiser/INL/offset, no ESD clamp diodes, no charge injection → reported acquisition errors are lower bounds |
| TPS22910AYZVR | `models/custom/tps22910a.lib` | ON **active-high** (VIH 1.1 V); Ron ≈ 60 mΩ; 2 A continuous, **no current limit**; ~1 µs output rise; reverse-current block at VOUT > VIN + 44 mV | The ±30 A clamp is a numeric guard only. The ~1 µs rise is a typical; a faster VIN shortens it |
| XL4067TS | `models/custom/xl4067ts.lib` | Ron = 110 Ω typ / 180 Ω max at VCC = 4.5 V (200 Ω used, conservative for 3.3 V operation); VIL/VIH; IS(OFF) 0.1 µA/channel | **UNVERIFIED capacitance**: the datasheet has no capacitance, charge-injection, off-isolation or timing table. CCH 5 pF, CCOM 20 pF and COFF 0.2 pF are estimates, exposed as parameters so SP05 can show the sensitivity |
| SC4823S6-TR | `models/custom/sc4823s6.lib` | SLEEP high = sleep (1.5 µA, VOUT high-Z), SLEEP low = work (0.6 mA); **AWAKE is an input in work mode** gating VOUT, an open-drain output in sleep mode; RPullup = 1.0 MΩ; wake on VOUT **decrease** > 0.4 V (≈121 Gs) evaluated every tinterval = 12.5 ms typ / 15 ms max; 3.3 mV/Gs ratiometric, linear 0.2 V…VCC−0.2 V | Poll is modelled with a single 12.5 ms interval (no 15 ms worst-case corner); no tWK/tPO timing, no 300 kHz bandwidth roll-off |
| WS2812B LED | `models/custom/ws2812b.lib` | XL-6028RGBW, 12 mA/ch × 4ch = 48 mA full white, VIH = 0.5·VDD; per-LED 100 nF lumped as 8.2 µF | No data-path timing, no inrush of the LED's own logic |
| TPD4E05U06DQAR | `models/custom/diode.lib` | Unidirectional; VRWM 5.5 V, VBR 6.5 V min, RDYN 0.8 Ω (DQA), CL 0.5 pF, CCROSS 0.06 pF; clamp fitted to 10 V @1 A / 14 V @5 A | Single channel of the four; clamp extrapolation past 5 A is not datasheet-backed |
| TPD1E10B06DPYR | `models/custom/diode.lib` | Bidirectional; VRWM 5.5 V, VBR 6.0 V min, RDYN 0.4 Ω, CIO **12 pF**, clamp 10 V @1 A / 14 V @5 A, 6 A 8/20 µs surge | — |
| TS24CA | `models/custom/diode.lib` | **UNVERIFIED** — the supplied datasheet is a scan with no machine-readable parameter table (audit P2-5). Vbr ≈ 27 V / Cj ≈ 50 pF are engineering estimates | Everything about this part |
| SM4007PL | `models/custom/diode.lib` | MCC SM4007PL: **1000 V / 1 A silicon rectifier**, VF ≈ 0.73 V @0.1 A, ~1.0 V @1 A, trr 2 µs | — |
| Passives / traces | `models/custom/passive.lib` | 0402/1206 capacitor ESR + ESL in **series** with C, 2.2 µH inductor with 0.1 Ω DCR, 0402 resistors, battery with internal resistance, 15 mΩ/10 nH PCB trace | No capacitor DC bias derating (a 10 µF 0402 at 4 V is far below its nominal value) |

## ngspice-47 quirks encountered

- Batch mode with `-r rawfile` suppresses **all** `.print` and `.meas` output — run without it.
- `.op` together with `.dc` makes `.meas dc` silently produce nothing.
- A G-element whose expression uses `V(n+,n-)` in the direction *(out, in)* instead of
  *(in, out)* is a **negative resistance** and diverges. This silently hid in the XL4067
  model because a real 200 Ω resistor was in parallel with it.
- Independent current sources cannot be probed with `i(Iname)`; insert a 0 V voltage source
  and measure `i(Vsense)`.
- A node literally named `3.3` is parsed as a number, not a node — use an explicit node plus
  a voltage source.
- `.meas ... TRIG v(x)=0.04` shorthand is rejected; use `TRIG v(x) VAL=0.04`.
- Measuring `MIN`/`MAX` over a window that includes the LC settling transient reports the
  start-up excursion, not the steady-state ripple; place the window at the end of a load
  segment (this bit SP15).
- A subcircuit instance that drives a node to a *different* net inside the same symbol
  (e.g. the removed `R1 IN OUT 200`) is invisible to ERC — only reading the model catches it.
