# KeysDock 硬件审计与改进计划

**审计基线**: rev 0.3.2(ESP32-C6 → ESP32-S31 迁移后的原理图重制版)
**初版审计**: 2026-09-08
**复核**: 2026-10-18(git 工作区;新增 `power.kicad_sch` 拆分 + SPICE 套件重构)

---

## 0. 2026-10-18 复核结论(先读这一节)

### 0.1 复核方法与证据

| 手段 | 结果 |
|------|------|
| `kicad-cli sch export netlist` 逐引脚比对 HEAD vs 工作区 | **271 网表成员完全一致**,唯一差异是删除了悬空的 R1 —— `power.kicad_sch` 拆分是**净表等价**的结构重构 |
| 原理图网表 ↔ `keysdock.kicad_pcb` 逐 pad 比对 | 329 footprint / 329 位号 / **0** 处网络不一致,0 未布线 |
| 8 个子页 sheet pin ↔ 子页层次标签 | 全部匹配 |
| `kicad-cli sch erc` | 108 项(HEAD 110 项);重构修掉了 HEAD 的 `hier_label_mismatch` |
| `kicad-cli pcb drc` | 3 项,全部为 B.Silkscreen 警告 |
| SPICE 套件重构后重跑 | 17/17 无仿真错误;4 条需求检查为已知未决(P0-2 / P0-5) |

**结论:原理图与 PCB 仍然自洽,power 域拆分没有引入任何电气回归。** 下表的 P0 项
除 P0-5 部分修复外全部**仍然存在**——本次 power 域改动是结构性的,并未修 P0。

### 0.2 P0 状态总览

| # | 问题 | 复核结论 |
|---|------|---------|
| P0-1 | TPS62142 AGND 与 PGND 异域 | ❌ **未修**。`U3.6 (AGND) → GNDA`,`U3.7/8/15/16/17 → GNDD`,`C11 (SS 3.3nF) → GNDA`。网表证实 GNDA/GNDD 之间只有两个连通点:NT1(设计意图)与 U3(违规) |
| P0-2 | TPS22910A 直接驱动 230 µF 灯轨 | ❌ **未修**。`U6 = TPS22910AYZVR`;VCC 总容 **230.2 µF**,SP12 实测浪涌 **20.40 A**、VCC 跌到 **1.371 V**、满白稳态 **3.936 A** |
| P0-3 | HS USB 链路上的 22 Ω 串阻 | ❌ **未修**(`R19/R20 = 22Ω`),但**论证需要更正**,见 0.4-N5 |
| P0-4 | 调试座 PC1.4 直通 VBUS | ❌ **未修**。`PC1.4 → /VUSB`,与 J1 VBUS 同网、无 ORing |
| P0-5 | 悬空/无效器件 | ⚠️ **部分修复**。R1 已删除 ✅;`S1(TS24CA) B→EN、A→R5 100Ω→GNDD、PAD0 悬空` 仍在,并且新增了 `PC2(电池座) PAD0 悬空` 的 ERC 报错 |

### 0.3 复核新增/更正的发现

#### N1 — D1 是硅整流管,不是肖特基 → **P1-5 结论翻转**(重要)

- 实物 `SM4007PL`(MCC,SOD-123FL)是 **1000 V / 1 A 通用硅整流管**,Vf ≈ 0.73 V @0.1 A、
  ≈1.0 V @1 A,**不是肖特基**。而 `AGENTS.md`、本文档旧版与 `hardware/spice/models/custom/diode.lib`
  都把它当肖特基(旧模型为 40 V Schottky)处理。
- SP13 用真实模型重跑(两种二极管对照,带 13 Ω 系统等效负载):

  | 场景 | vnet | 电池电流 |
  |------|------|---------|
  | pos1(直通)带载 | 3.700 V | 由电池供电 ✅ |
  | pos3(经 D1)带载、无 USB | ≈0 V | 放电被阻断 ✅ |
  | pos3 + USB,**硅管(实配)** | 4.197 V | **+2.5 mA,基本不充电** |
  | pos3 + USB,SS14 肖特基(假设换型) | 4.058 V | −67.4 mA,正常充电 |

- **结论修正**:OFF 位 + USB 在位时,硅管 0.71 V 的压降超过了 4.2 V − 3.7 V 的余量,
  电池最多只能充到 ≈3.49 V,即**实际不充电**。旧版"仍以 ~71 mA 充电、欠充 ~0.3 V"是肖特基
  代替模型导致的乐观结论。
- 决策项:若 OFF 位本就应"可充电不可放电",需把 D1 换成肖特基(SS14 类);若 OFF 位只是
  "存储/防放电",则 D1 用 0 Ω 即可去掉该压降,但会失去反向阻断。

#### N2 — TUSB320 的 VDD 缺少 100 nF 就近去耦

- 数据手册 §10.1 明确要求 "A 100-nF capacitor should be placed as close as possible to the
  TUSB320 VDD pin"。当前 `+3.3V` 的 100 nF 全部在 root / mcu / keysgroup 页,**power 页
  只有 C6 22 µF**。U7 VDD 附近没有任何 100 nF。

#### N3 — ERC 的 4 条 `power_pin_not_driven` 源于全工程没有 `PWR_FLAG`

- `+4V`(BQ24074 OUT 为 passive)、`+3.3V`(经 L1)、`VUSB`(J1 为 unspecified)、GND 域都没有
  power_out 引脚。加 3~4 个 `PWR_FLAG` 即可清零,不是电路缺陷。

#### N4 — 根图纸残留 `hierarchical_label "VUSB"`

- 根页没有父页,该层次标签非法(ERC error)。应改为 global label 或直接删除(VUSB 网络名
  由 power 子页的 VUSB sheet pin 提供)。

#### N5 — P0-3 的论证需要更正(22 Ω 的问题不是电容)

- TPD4E05U06(DQA)的线电容只有 **0.5 pF**,数据手册标注其面向 USB 3.0/HDMI 等超高速接口。
  SP10 实测:45 Ω 线、10–90% 边沿在 22 Ω 与 0 Ω 下均为 **0.32 ns** —— 0.5 pF 带来的
  RC 只有约 11 ps,**"22 Ω 串阻 + ESD 电容共同恶化眼图"的说法不成立**。
- 22 Ω 真正的影响是**幅度衰减**:终值 0.269 V(22 Ω)vs 0.400 V(0 Ω),**−33%**;再加上
  USB 2.0 HS 对源端匹配/阻抗的要求。因此 P0-3 的建议(改 0 Ω)不变,但闭环方式是
  **硬件眼图/阻抗测试**(或模组 IBIS,Espressif 未公开),不是 SPICE。

#### N6 — 五个 mux 是"同时使能",不是"逐个选中"

- `KEYS_CH_CE` 是**单一网络**,从 IO51 直接连到全部 5 个 mux 的 E#;5 个 mux 共用地址总线。
  因此一个地址步同时选中 5 组的同一个 Y 通道,固件读 5 个 ADC 通道得到 5 个键:16 步 ×
  5 通道 = **80 个时隙**覆盖 78 个键 + 2 个哨兵通道。
- 旧文档(含 `AGENTS.md`)写的"5 组各自经 KEYS_CH_CE 单独选中"是**错的**,会影响固件扫描
  时序与主循环设计。

#### N7 — mux 通道 ↔ 按键编号非线性

- XL4067 pin10=A(LSB)、pin11=B、pin14=C、pin13=D(MSB),`KEYS_CH_A` 是 LSB。
- 组内映射:Y0–Y7 → 连续 8 个键;**Y8–Y15 → 反向**(Y8→第 16 键,Y15→第 9 键)。
  固件做通道→键位查表时必须处理这段反转。

#### N8 — TUSB320 的 I2C 地址与配置(此前文档未记录)

- ADDR 接 GND → **I2C 7-bit 地址 0x47**;PORT 接 GND → **UFP(纯设备)**;~EN 接 GND →
  **永久使能**;CC 上的 Rd 由 TUSB320 内部提供(5.1 kΩ typ),所以板上没有外部 5.1 kΩ CC 电阻。
- 数据手册约束:VDD 必须在 25 ms 内爬升完毕;VBUS_DET 去抖 2 ms;~EN 外部控制时需在 VDD
  有效后再保持低 ≥50 ms(本板直接接地,天然满足)。

#### N9 — 其余 ERC 项定性

- `duplicate_pins` ×3:PC1 / PC2 / S1 的 `PAD`(pin 0)在符号里出现两次且都未连接 → 每个
  器件贡献 2 条 `unconnected-...` 网络。建议符号层面把 PAD 合并为一个引脚或直接接地。
- `multiple_net_names` ×1:U5 隐藏 pin8 名为 `GND`,实际网络为 `GNDD`。
- `pin_to_pin` 81 errors:其中 **77 条**是 78 个霍尔 `HE_AWAKE` 开漏输出并联到 SAKI_MOVE,
  属设计意图;可在符号层把该引脚类型改为 passive/open-collector 以消除噪声。

#### N10 — 数据手册核对后仍需注意的实配值

- BQ24074 **ITERM = 0.01·R_ITERM/R_ISET = 40 mA**(USB100 档)/ **0.03·… = 120 mA**(其他
  档位)。旧版审计写的 "25 mA" 是错的(SPICE 模型原先硬编码 40 mA,现按外部电阻推导)。
- XL4067 数据手册**只有静态参数**:无电容、无电荷注入、无关断隔离、无时序。因此
  SP04/SP05 里用的 Cch 5 pF / Ccom 20 pF / 关断耦合 0.2 pF **都是估算,不是数据手册值**,
  crosstalk 结论必须实测确认。
- TLA2518 采样开关电阻数据手册为 **RSW = 150 Ω typ**(旧 SPICE 模型用 500 Ω 且并联了固定
  500 Ω,等效 250 Ω 且采样电容从不保持,已修正)。

### 0.4 复核确认仍然成立的部分

- ✅ SP01:VBAT 分压 R9 接 GNDA,AIN7 = 2.100 V @4.2 V(0.500 比值),全电池域 < 2.3 V
- ✅ SP16:TS 经 R14 10 kΩ 接 GND = 官方 NTC 禁用接法,V(TS) = 0.750 V,CHG 允许充电
- ✅ TUSB320 外围(除 N2 的 100 nF):PORT/ADDR/~EN/ID/INT 上拉、900 kΩ VBUS_DET 分压
  (阈值 3.299 V ∈ 2.95–3.8 V 窗口,VBUS 直流负载 5.03 µA)
- ✅ SC4823 唤醒链:内置 1 MΩ 上拉 ×78 ≈12.8 kΩ;**注意唤醒判定是 VOUT 下降 >0.4 V 且
  12.5 ms(typ)/15 ms(max)轮询一次**,不是即时检测
- ✅ 双地系统 + 单一 NetTie 桥接(除 P0-1 的 buck 归属问题)
- ✅ Strapping:IO60/61 10 kΩ 上拉 + BOOT 按键,EN RC 在 15.88 ms 越过 VIH
- ✅ 充电参数匹配:ILIM 1.46 A > ISET 1.19 A,系统优先/补充模式行为正确
- ✅ +3.3 V PDN:|Z| 4.1 mΩ @1 MHz,峰值 50 mΩ
- ✅ 通道切换整定 30.7 ns vs 400 ns 采集窗口(13× 余量)

---

## 1. 当前架构概述(rev 0.3.2)

事实性细节见 **`docs/architecture.md`**,此处只列结论。

### 1.1 页结构

| 页 | 文件 | 内容 |
|----|------|------|
| 1 | `keysdock.kicad_sch` | USB-C、D2/U5 ESD、TLA2518、VBAT 分压、LED 数据串阻 |
| 2 | `power.kicad_sch` | BQ24074、TPS62142、TPS22910A、TUSB320LAI、S3、D1、NT1、全部充电/降压无源件 |
| 3 | `mcu.kicad_sch` | ESP32-S31-WROOM-3、EN RC、BOOT 按键、strapping |
| 4–7 | `keysgroup.kicad_sch` ×4 | 1 × XL4067TS + 16 × SC4823S6 |
| 8 | `keysgroup-last.kicad_sch` | 1 × XL4067TS + 14 × SC4823S6(Y8/Y9 经 R23 上拉作哨兵) |
| 9 | `leds.kicad_sch` | 82 × XL-6028RGBW-WS2812B + 82 × 100 nF |

### 1.2 电源树

```
USB-C VBUS ──D2(TPD1E10B06 ESD)──┬── C12 1µF ── BQ24074 IN
                                 └── PC1.4(调试座引出 VBUS ⚠ P0-4)
BQ24074: ILIM R15 1.10k = 1.464A | ISET R18 750R = 1.187A
         ITERM R17 3k = 40mA(USB100)/120mA(其他) | TMR R16 47k = 6.3h
         TS R14 10k→GND = 官方 NTC 禁用 | ~CE 接 GND = 永久使能
         EN1/EN2 ← IO2/IO3: 00=USB100, 10=USB500, 01=ILIM, 11=standby
         OUT ≈ 4.4V → P,+4V (24.7µF)
BAT 脚 = S3 公共端;pos1 直通电池,pos3 经 D1(SM4007PL,硅)到电池
P,+4V ── EN 接高 ── TPS62142(FB→GND 固定 3.3V,FSW→GND 2.5MHz,DEF→GND,
                   C11 3.3nF SS,L1 2.2µH)── P,+3.3V(97.5µF)
      └── TPS22910A(ON=IO18,高有效)→ VCC(230.2µF,82 灯)
VBAT 检测: R8/R9 100k/100k → GNDA → TLA2518 AIN7(2.100V @4.2V ✓)
```

### 1.3 ESP32-S31 GPIO 分配(已逐脚核对)

| 引脚 | 功能 | 说明 |
|------|------|------|
| IO0 (LP) | ~USB_PWR_INT(TUSB320 INT,200k 上拉) | 深睡可唤醒 ✓ |
| IO1 (LP) | SAKI_MOVE(霍尔唤醒 OR) | 深睡唤醒源 ✓ |
| IO2/3 (LP) | BQ24074 EN1/EN2 | 深睡可控 ✓ |
| IO4/5 | ~BAT_CHG / ~BAT_PGOOD(1.5k 上拉) | |
| IO6/7 | USB_PWR_SCL/SDA(4.7k 上拉) | TUSB320,**地址 0x47** |
| IO16 | RANA(霍尔 sleep) | 非 LP GPIO,深睡需 GPIO hold |
| IO18 | ~ANON(TPS22910A ON,**高有效**) | 命名易误导,固件注意 |
| GPIO20–23 | SPI2 → TLA2518(CLK/MOSI/MISO/CS) | |
| USB_DP/DM | USB2.0 **High-Speed** OTG(480Mbps) | 经 R19/20 22Ω ⚠ P0-3 |
| IO35 | TOMO0 → R7 499Ω → LED1 DIN | |
| IO46–49 | KEYS_CH_A–D(mux 地址,A 为 LSB,D 为 MSB) | |
| IO51 | KEYS_CH_CE(单一网络,驱动全部 5 个 mux 的 E#) | 见 N6 |
| GPIO58/59 | UART0 → PC1 调试座 | |
| IO60/61 | BOOT_1/BOOT_0,各 10k 上拉 + BOOT_0 按键(R6 100Ω) | 符合 Table 4-3 ✓ |
| GPIO36/37 | 未连接(strapping 浮空=内部默认)✓ | |

---

## 2. 问题清单(带 2026-10-18 复核状态)

### P0 — 投产前必须解决

#### P0-1 TPS62142 违反 TI 强制接地要求:AGND 与 PGND 异域 — ❌ 未修

- **现象**: U3 pin6(AGND)→ **GNDA**;pin15/16(PGND)+EP → GNDD;两域仅经远处 NT1 单点桥接。
  网表层面证实 **GNDA/GNDD 之间只有 NT1 与 U3 两个连通元件**。
- **依据**: `tps62140a.pdf` pin 6 原文:"AGND — Analog ground. **Must be connected directly
  to the exposed thermal pad and common ground plane.**"(pin 15/16 同样措辞)。
- **危害**: buck 开关回流被迫穿过 GNDA 模拟岛再经 NT1 回 GNDD。SP06 场景 B 量化结果为
  GNDA 弹跳 0.300 mV、ADC 参考误差 0.221 mV——量级不大,但它是唯一的"功率级注入模拟参考"
  路径,且直接违反数据手册强制要求。
- **修复**: AGND 改接 GNDD(与 PGND/EP 就近共连);固定版 FB 接本地地;C11(SS/TR)回流同步
  改到本地地。改板后把 SP06 的激励点移到 buck PGND 复核。

#### P0-2 TPS22910A 直接驱动 230 µF 灯轨电容,浪涌失控 — ❌ 未修

- **现象**: VCC 总容 = C15 1µF + C32 1µF + C33/C34 10µF + C35/C36 100µF + 82×100nF =
  **230.2 µF**(旧文写的 239.2 µF 把每灯 100 nF 重复计了一次;C32 是 1 µF 不是 10 µF)。
- **依据**: TPS22910A 数据手册 §9.3.3 自述 slew 3.3 V/µs 高于 1 A 浪涌所需上限,推荐
  TPS22913B(66 µs)类器件。
- **SP12 实测**: 开启浪涌峰值 **20.40 A**,VCC 跌到 **1.371 V**,+4 V 轨跌到 1.340 V;
  满白稳态 **3.936 A** > 2 A 连续额定;源阻抗 0.21 Ω(0.15 Ω + 60 mΩ Ron)。
- **修复**: 换 TPS22913B/TPS22912C(慢斜率)或加受控预充;固件限流(USB 默认源 ~300 mA、
  电池 ≤2 A)无论如何都要有。

#### P0-3 USB2.0 High-Speed 链路上的 22 Ω 串联电阻 — ❌ 未修,论证已更正

- **现象**: R19/R20(22 Ω)串在 TPD4E05U06 与 S31 USB_DP/DM 之间;S31 USB0 为 HS OTG。
- **更正(见 N5)**: 22 Ω **不是**因为"与 ESD 电容共同恶化眼图"——0.5 pF × 22 Ω ≈ 11 ps,
  SP10 实测边沿 0.32 ns 无差别。真正的问题是 **HS 源端匹配/阻抗要求** 与 **−33% 幅度衰减**
  (0.269 V vs 0.400 V 终值,45 Ω 负载)。
- **修复**: R19/R20 改 0 Ω(保留 ESD 近端放置),以 **硬件 USB 眼图/阻抗测试** 闭环
  (Espressif 不公开模组 HS IBIS,SPICE 无法替代)。

#### P0-4 调试座 PC1 把 VBUS 引出,与 USB-C VBUS 同网无隔离 — ❌ 未修

- **现象**: `PC1.4 → /VUSB`(J1 VBUS 同一网络),外部附件可反灌 5 V,与 USB-C 源直接并联。
- **危害**: 双源冲突;未经 CC 协商取电违反 USB-C 规范;热插拔浪涌直入充电器输入。
- **修复**(任选): a) 改为经 P-MOS/理想二极管受控输出;b) 纯输出供电则加自恢复保险丝并标注;
  c) 至少在装配文档中禁止"USB-C 与带源附件同时接"。

#### P0-5 悬空/无效器件 — ⚠️ 部分修复

- ✅ R1(10k,+3.3 V 一端悬空)已删除。
- ❌ `S1(TS24CA)`:通道 B 接 EN、通道 A 经 R5 100 Ω 接 GNDD、PAD0 悬空。
  **SP09 量化**:30 V 慢速过驱下 EN 引脚达到 **28.57 V**(TVS 侧仅 14.27 V),R5 的 100 Ω
  在泄放回路里贡献 ~14 V;而且即便去掉 R5,24 V 级别的 TS24CA 对 3.6 V 绝对最大值的 EN 脚
  也毫无保护意义。**建议整体删除**(EN 已有 R2+C1),或按 EN 的实际钳位需求换 3.3 V 级 ESD。
- ❌ `PC2(电池座 HC-1.25-2PWT) PAD0` 悬空,产生 `duplicate_pins` ERC 报错;PC1、S1 同理。

### P1 — 可靠性 / 合规

| # | 问题 | 复核状态与说明 |
|---|------|---------------|
| P1-1 | 模块 3V3 本地去耦不足 | ⚠️ `mcu` 页只有 C7/C8/C9 = 3×100 nF;1 µF 在 root、22 µF 在 power 页,**仍缺就近 10 µF**。另见 **N2**(TUSB320 VDD 缺 100 nF) |
| P1-2 | 充电默认 100mA 档 | ❌ 未修。SP02 实测:默认档 + 330 mA 系统负载 → SYS **3.437 V**、充电 0 A(电池补充模式),P,+4V 距 buck UVLO(2.7 V)还有余量但已接近 SP03 的 3.45 V 边界。固件必须尽早按 TUSB320 状态切 EN2/EN1 |
| P1-3 | LED 满白电流超预算 | ❌ 未修。82 × 12 mA × 4ch = 3.94 A > TPS22910 2A、> BQ24074 SYS 能力 |
| P1-4 | VUSB 输入电容仅 1µF | ❌ 未修(`C12 = 1 µF`)。有趣的是 SP09 显示 1 µF 反而能独自吸收一次 30 A 快速 ESD(仅升到 1.212 V);但 1.46 A 输入限流 + VIN-DPM 场景下纹波仍大,建议加 10 µF |
| P1-5 | S3 OFF 位充电行为 | 🔄 **结论翻转,见 N1**。实配硅管 D1 在 OFF 位 **基本无法充电**(只能到 ≈3.49 V);若需要充电请换肖特基 |
| P1-6 | RANA 深睡保持 | ❌ 仅固件侧,未文档化。IO16 非 LP GPIO,深睡须启用 GPIO hold |

### P2 — 优化 / 待确认

| # | 项 | 复核状态 |
|---|----|---------|
| P2-1 | mux E# 复位期浮空 | ❌ `/KEYS_CH_CE` 无下拉,且它是**驱动全部 5 个 mux 的单一网络**(见 N6)。复位期 IO51 浮空 → 5 个 mux 同时使能于未定义地址。建议加 10 kΩ 下拉 |
| P2-2 | T5 未用通道 Y8/Y9 经 R23 10k 上拉到 3.3V | ✅ 保持不变,作为哨兵电压;固件应映射为"空键" |
| P2-3 | TPS62142 PG 经 R10 上拉后未接 MCU | ✅ 可接受;如需掉电告警可接入 |
| P2-4 | 无 EN 复位按键 | ✅ 仅 BOOT_0(S2 → R6 100 Ω);配合 USB 复位足够 |
| P2-5 | TS24CA 规格书为扫描件 | ❌ 仍未核对 → SPICE 模型参数标记为 **UNVERIFIED**;且见 P0-5,建议直接删除该器件 |
| P2-6 | PCB 天线区 keep-out 与 GNDA/GNDD 桥接位置 | 部分复核:NT1 是 GNDA/GNDD 之间唯一的 NetTie,位于 PCB (66, 102.5) mm,TLA2518 位于 (55, 92.75) mm,约 15 mm 距离;天线 keep-out 未复核 |

### 文档/工程卫生(2026-10-18 复核新增)

| # | 项 | 处理 |
|---|----|------|
| D-1 | `AGENTS.md` 描述的是 rev 0.3.0 / ESP32-C6 / `P,+4V` / `models/ti/` / 已完成的 SP05–SP08 仍列为 pending | 已按 0.3.2 重写 |
| D-2 | `AGENTS.md` 引用的 `docs/architecture.md` 不存在 | 已新建 |
| D-3 | 旧文档称"5 组各自经 KEYS_CH_CE 单独选中"(错误,见 N6)、"SM4007PL 为肖特基"(错误,见 N1)、"ITERM 25 mA"(错误,见 N10) | 已更正 |
| D-4 | `hardware/spice/keysdock.net` 是 6 月 ESP32-C6 时代的残留网表(引用已删除的 R1/U1) | 已删除 |
| D-5 | `hardware/spice/scripts/parse_results.py` 会用旧变量名重新生成 `findings.md`,直接覆盖当前文档 | 已删除,功能由 `run_all.py` 的指标提取取代 |
| D-6 | `results/*.raw`(SP12 单个 72 MB)与 `*.log` 全部纳入版本控制,`.git` 已达 1 GB | 已加入 `.gitignore` 并取消跟踪;持久化证据改为 `results/summary.json` |
| D-7 | SPICE 全套 14 个模型的建模错误(TVS 方向、硅/肖特基、mux 永不关断、ADC 采样开关、唤醒轮询缺失、SP02 双电池实例等 14 项) | 已修复,清单见 `hardware/spice/reports/findings.md` §0 |
| D-8 | 全工程无 `PWR_FLAG` → 4 条 ERC `power_pin_not_driven`(见 N3) | 待处理(原理图侧) |

---

## 3. 与固件/软件相关的硬件约束(复核后更新)

- **扫描**:16 个地址步 × 5 个 ADC 通道 = 80 时隙(78 键 + 2 哨兵);五个 mux **同时使能**,
  共用一个地址总线和一个 E# 网络(N6)。通道→键位映射在每组内 Y8–Y15 反向(N7)。
  AIN2–AIN6 对应组 1–5,AIN7 为 VBAT/2。
- **通道切换整定为 30.7 ns**,400 ns 采集窗口有 13× 余量;SPI 时钟若大幅提速,需保持窗口
  ≥300 ns(SP11:2 kΩ 源 + 200 ns 窗口误差已达 9.4 LSB)。
- **电源策略**:上电默认 BQ24074 = USB100;固件按 TUSB320 Rp 状态(0x47)与电池状态设
  EN1/EN2;默认档 + 330 mA 系统负载会把 P,+4V 拉到 3.44 V。
- **LED**:`~ANON` 实为高有效 ON;满白 3.94 A 远超开关额定,固件必须限流。
- **睡眠/唤醒**:RANA 拉高 → 78 片入睡眠(1.5 µA each);唤醒经 SAKI_MOVE(IO1 LP)。
  **唤醒延迟最大 15 ms**(12.5 ms 轮询周期 + 检测),不要按 µs 级设计。工作模式下 AWAKE 是
  **输入**,MCU 需驱动 SAKI_MOVE 高才能读到 VOUT。
- **深睡**:IO0(TUSB320 INT)、IO1(SAKI_MOVE)为 LP 唤醒源;RANA 用 GPIO hold;IO2/IO3 可控。

---

## 4. 后续动作

1. **P0-1**(AGND→GNDD,C11 同步改本地地)+ 改板后把 SP06 激励点移到 buck PGND。
2. **P0-2** 换慢斜率负载开关 → 重跑 SP12,并把 `run_all.py` 的 `KNOWN_OPEN` 项逐条消掉。
3. **N1/D1 决策**(换肖特基 or 改 0 Ω or 接受)+ 同步更新 SP13 与本文档。
4. **P0-3 / P0-4 / P1-4 / N2** 一次投板一起改,然后出 USB 眼图测试计划。
5. **P0-5 残留** + 根页 VUSB 标签 + PAD 引脚 + `PWR_FLAG`;之后 ERC 应只剩 `HE_AWAKE`
   输出并联那一批(可改符号引脚类型消除)。
6. SPICE 侧剩余:SP05 的 COFF 需实测标定;XL4067 的电容/电荷注入参数无数据手册依据。
