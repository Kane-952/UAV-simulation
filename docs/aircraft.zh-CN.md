# 现成套件与带载验证方案

**先询价 S500 V2 组合和国内 P450 现售整机，再决定买哪一套。** 若重点是亲手组装、保留 PX4 和可拆相机，优先核实 A。若必须按期带载飞行，优先看能交付整机登记、安装图和实测记录的 B 或 C。只需要自采 RGB 数据时，借用已有 D 类平台更省事。

[51 行采购核对表](../sourcing/aircraft.csv) · [价格覆盖范围](../reports/platforms.csv) · [实物验证计划](../program/flight-plan.csv) · [供应商询问稿](../sourcing/aircraft-rfq.md)

## 1. 先分清要买什么

| 路线 | 自己完成的工作 | 公开价格口径，2026-12-19 核对 | 交付前提 |
|---|---|---|---|
| A　S500 V2 + 6C + RunCam | 组装机体、接入飞控、验证可拆录像模块，保留硬件和软件联调记录 | 8 项小计 **US$930.72**，含两块电池和两对备桨。按预算情景 7.20 元/美元约 **¥6,701** | 还需确认 7 项成本和整机合规路径。安装件未匹配前先不买 |
| R　S500 V2 + D435 | A 的互斥备选。装配原厂相机座，联调机载电脑与 USB 相机 | 9 项小计 **US$1,125.32**，约 **¥8,102** | 还需核价 9 项，包括电脑、供电和配套安装件。先验证驱动和供电 |
| B　阿木 P450 现售配置 | 用供应商集成的飞行平台，自己确认传感器、相机输出和软件接口 | 现售版询价。2026 年[中南大学采购公告](https://www.ccgp.gov.cn/cggg/zygg/zbgg/202605/t20260519_26593089.htm)中带 Mid360 的特定 P450 配置为 **¥34,300/台**，共 4 台 | 要求给出本次具体型号、配置清单、识别与激活支持、试飞服务和发货日期 |
| C　Matrice 4E + AL1 | 在原厂机体上加装随动照明模块，比较装前装后重心、操作限制和成像 | [4E 旗舰套装](https://store.dji.com/cn/product/dji-matrice-4e-plus-combo?from=site-nav&set_region=CN&site=brandsite) ¥31,576 + [AL1](https://store.dji.com/cn/product/dji-al1-spotlight?vid=180021) ¥1,999，合计 **¥33,575** | 先考虑借用或租用。核对版本、配件和新机激活，补齐备用电池与场地 |
| D　Mini 5 Pro | 使用原厂相机采集、交接、检测和复核 | [标准版含 RC-N3](https://store.dji.com/cn/product/dji-mini-5-pro?from=store_homepage&set_region=CN) **¥4,788**，同页 RC-N3 畅飞版 ¥5,988 | 用匹配的手机与充电器。该路线保留原厂机体配置，不加外挂 |

本表按任务范围比较。A、R、C、D 为已查到的商品小计。B 的案例用于了解同类采购量级，未录入现售配置的报价栏。按一架机建表，飞行电池目标为一用一备。含税人民币到手价、运费和承诺交期由供应商按实际收货地回复。7.20 是可换的预算参数。

### 原来的零件哪些需要加工

- **可直接选购**　相机、Pi Zero 2 W、排线、存储卡、独立电源、飞控、电机、电调和成套框架都有商品选项。原设计中的机体、线束、部分电装仍是分配值，详见 [BOM](../reports/bom.csv)。
- **按原图复现需要定制或重新匹配**　460 mm 机体布局、80 × 60 mm 开窗基板、C 形轨道、止挡、非对称定位键、锁止与防脱件。I10 要核对 1.6 mm 总余隙和压头初始位置。
- **可跳过加工**　[桌面版 B01-R1](../hardware/README.md) 可以换成分离支架。选 A 时用平台配套的经核对适配的成品托盘和相机座。选 B 或 C 时采用厂商已适配的原厂件。四类平台都保留原设计作为竞赛依据，分别记录实装质量和续航。

## 2. 想亲手组装时，按 A 路线询价

| 采购项 | 数量 | 网页单价 | 要求供应商核对 |
|---|---:|---:|---|
| [Holybro S500 V2 ARF，30062](https://holybro.com/products/s500-v2-kit) | 1 套 | US$259 | 480 mm 轴距。含带分电板的机架、2216 KV920、20 A 电调、1045 桨。确认四路动力、起落架、绑带和装配包齐全 |
| [Pixhawk 6C 铝壳 + PM02，11055+15010](https://holybro.com/products/pixhawk-6c?variant=42420293533885) | 1 套 | US$227.99 | 指定模拟电源模块和配套线束，确认减振安装件。避免误选无电源模块版本 |
| [M10 主 GPS，12040](https://holybro.com/products/m10-gps) | 1 套 | US$43.99 | 标准 10 针 GPS1，核对支架、线长和[飞控固件要求](https://holybro.com/products/pixhawk-6c)，勿混买 6 针副 GPS |
| [RunCam 5 Orange](https://runcam.com/products/runcam-5-orange) | 1 台 | US$129.99 | 含电池约 56 g，38 × 38 × 36 mm，独立录像至 microSD。请提供一段原始 MP4 |
| [FlySky FS-i6S + FS-iA6B](https://www.getfpv.com/radios/radio-controllers/flysky-fs-i6s-10ch-2-4ghz-afhds-2a-radio-transmitter-w-fs-ia6b-receiver.html) | 1 套 | US$90.99 | 发射机、接收机、电池及接收机线束。按国内无线电要求核实具体版本和合法使用条件 |
| [Gens ace GEA334S45T3GT](https://www.genstattu.com/gens-ace-3300mah-4s-45c-14-8v-lipo-battery-xt60-ec3-deans-air-classic/) | 2 块 | US$60.29 | 4S 3,300 mAh 45C，约 339 ± 20 g，138 × 42 × 26 mm。要求出示原生 XT60 实物与极性、平衡头、线长和固定空间 |
| [SkyRC B6ACneo，SK-100200](https://www.monkeyhobby.com/new-skyrc-b6acneo-smart-charger-dc-200w-ac-60w-battery-balance-charger-b6ac-neo-sk-100200-upgraded-for-b6ac-v2/) | 1 台 | US$46.59 | 对照 [厂商规格](https://www.skyrc.com/b6acneo/) 确认国内电源线、4S LiPo 平衡充电、输出线和电池平衡头匹配 |
| [Holybro 1045 备桨 530084](https://holybro.com/products/spare-parts-s500-v2-kit?variant=41591094313149) | 1 套 | US$11.59 | 两对，核对与 30062 同版 |

**四个决定能否按期装起来的接口**

1. **动力与电池**　原竞赛选用 EC5 的 5 Ah 电池。S500 V2 页面推荐 4S、3,000–5,000 mAh、20C 以上和 XT60。表内候选先做尺寸和接口核验。托盘放不下、插头不一致或极性不清楚就先换同规格现货。原机 13.22 分钟计算值只对应原机。S500 需要按实际挂载重新称重和测续航。
2. **遥控与数据链**　对照 [接收机端口](https://www.flysky-cn.com/ia6b-canshu) 和 [飞控端口](https://docs.holybro.com/autopilot/pixhawk-6c/pixhawk-6c-ports) 确认同一 PPM 或 SBUS 输入口、线序和失联状态。首轮地面联调用 USB 数据线传日志。飞行所需的控制、状态监测和识别链路分别确认。海外套装附带的 433/915 MHz 数传不直接列入国内清单。
3. **相机机械接口**　先索取 S500 V2 同版底部承载板、托架、紧固件的料号和装机图。用 [RunCam 5 成品座](https://shop.runcam.com/set-of-mounts-for-runcam-5/) 作为候选，核实适配 Orange 版本、托盘孔距或带槽、二次防脱、镜头视野与离地间隙。**未找到厂家确认这两端直接互配的资料。** 如果商家不能交付不用钻孔的匹配件，A 暂缓，转 B 或 C。桌面相机夹和 B01 底板留在地面。
4. **整机识别与激活**　[阿木 4G Remote ID](https://www.amovlab.com/news/detail?id=428) 的厂商联调覆盖 Pixhawk 6C 与 PX4。要求集成商确认本机的生产者、型号、唯一识别码、激活流程、系统固件、广播与网络上报、SIM 卡及服务费用。模块的适配记录和本次整机的验证记录分开检查。

**其余采购项**　录像卡优先按相机说明选 U3，容量不超过 128 GB。另配符合飞控要求的日志卡、读卡器、发射机电池和备用组、适配的数据线、绑带和紧固件、电子秤、卡尺、万用表、适配工具及厂商要求的电池存放防护用品。已有设备在回价表登记为 `OWNED`。

**为什么不直接买全套**　核对时，[S500 V2 开发套件](https://holybro.com/products/s500-v2-development-kit) 和 [X500 V2 开发套件](https://holybro.com/products/px4-development-kit-x500-v2) 页面显示缺货。S500 的 ARF 版可加购，裸机架另售。按 [Holybro 发货政策](https://holybro.com/policies/shipping-policy)，有货订单通常在付款结清后 2–4 个工作日处理。国内可售、实际发货和送达日期仍需按具体 SKU 确认。


### 组装备选 R　用原厂相机座与 D435

[Holybro 31110](https://holybro.com/products/depth-camera-mount) 已有成品，支持 S500 导轨和 RealSense 系列。独立商品页可加购，[S500 备件页](https://holybro.com/products/spare-parts-s500-v2-kit?variant=41591094378685)对应选项显示缺货。两处信息有差异，优先问清 31110、导轨和电脑承载板 31067 是否能同批到货。对照 [D435 尺寸表](https://www.realsenseai.com/wp-content/uploads/2025/09/Intel-RealSense-D400-Series-Datasheet-October-2025.pdf)确认实际孔距、视场、出线、防脱与减振。厂商说明覆盖相机系列，仍需看本版实装图。

| 与 A 相比的变化 | 公开计价 | 需现场确认 |
|---|---:|---|
| 去掉 RunCam 和配套录像附件 | 减 US$129.99 及对应未报价项 | 保留地面日志读取能力 |
| [D435 相机](https://www.realsenseai.com/stereo-depth-cameras/) 与成品 31110 | 加 US$314 + US$10.59 | 相机标称 75 g。核实 [USB 3 和 RGB 数据](https://dev.realsenseai.com/docs/depth-and-tracking-cameras-alignment/)、接头净空和实测重量 |
| [Pi 4 Model B 4 GB](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/specifications/) 或供应商适配电脑 | 待报价 | 先在目标系统验证 USB 3 彩色流、时间戳和连续写盘。补系统卡、散热、固定与线缆 |
| 独立稳压供电和保护线束 | 待报价 | 核对输入范围、电脑和 USB 外设的联合峰值、压降、发热及故障隔离。由供应商给出兼容供电方案 |

R 的公开小计比 A 多 **US$194.60**，未含两边未报价项。R 用于验证机载采集与数据接口。首轮只导出 RGB 文件到地面程序，深度处理不在验收范围。D435 端连续采集与驱动联调留到供应商样例确认后进行。A 与 R 分别保留全套清单，选用其中一套。

## 3. 缩短采购和联调周期

### B　国内科研整机，优先找实验室借用或询价

[厂商 P450 方案](https://www.amovlab.com/news/detail?id=265) 有不同代际的机体、机载计算机和相机组合。[Prometheus 说明](https://amovlab.com/open/source/detail?id=1) 列出了 PX4、ROS 和软件仿真支持。联系[厂商服务入口](https://www.amovlab.com/service/)或[官方淘宝渠道](https://amovlab.taobao.com/)，要求“在售整机标准 RGB 配置”和“同版本指导组装”两份明细，按 AIR-B01 至 B09 一项一项勾选。

优先保留 PX4 日志导出、原配 RGB 相机和支架、机载图像导出、人工接管与国内交付支持。首轮不要求 Mid360、额外算力或多传感器扩展。要求供应商用交付固件提供日志样例和一段相机原片。若报价只含演示软件或不允许导出数据，先解决接口问题。

### C　原厂可拆模块，适合验证带载变化

[4E 套装](https://store.dji.com/cn/product/dji-matrice-4e-plus-combo?from=site-nav&set_region=CN&site=brandsite) 核对国行机体、RC Plus 2 行业版、首块电池、充电管家、100 W 电源、存储卡、线材与备桨。补一块匹配电池、读卡器和缺少的备件。AL1 是可拆照明模块，RGB 图像由机体相机提供。可先借一套进行日间地面功能演示，不要求夜间飞行。

按[原厂规格](https://enterprise.dji.com/matrice-4-series/specs)，标准桨机体标称起飞重量 1,219 g，最大起飞重量 1,420 g，最大载荷 200 g。AL1 约 91 g，未含支架。初筛余量按 `min(200, 1420 − 1219) − 91 = 109 g` 计算，须再扣除支架、固定件和实物偏差。按实装桨型核对限制。[厂商提示](https://store.dji.com/cn/product/dji-al1-spotlight?vid=180021) 安装后左右侧避障性能下降。将安装复核、感知限制、设备识别、随动功能和拆卸复原都列入验收。

### D　有现成设备时先采集

[Mini 5 Pro](https://store.dji.com/cn/product/dji-mini-5-pro?from=store_homepage&set_region=CN) 保留原厂相机、标准电池和相配遥控器，核实兼容手机、App、数据线、充电器、存储、原片导出、可用日志与[备桨](https://store.dji.com/cn/product/dji-mini-5-pro-propellers?from=site-nav&set_region=CN&vid=199881)。比较标准版补足第二块电池与[畅飞套装](https://store.dji.com/cn/product/dji-mini-5-pro-fly-more-combo-dji-rc-n3?vid=199612)的总价。该方案可以先提供三组真实图像和复核报告。机体集成和可拆模块验证留给 A、B 或 C。

### 选择顺序

| 最想证明的能力 | 选择 | 先索取的证据 |
|---|---|---|
| 自己装配、验证接口与处理缺件 | A，或 B 的指导装配版 | 同版本成品安装套件清单、整机支持路径、替换件交期 |
| 软硬件联调、任务数据导出、验证项目管理 | B | 脱敏原片、日志和固件清单、交付验收服务 |
| 赶交付，展示受支持的可拆任务附件 | C，优先借租 | 国行设备版本、原厂附件、可用档期和操作服务 |
| 尽快获得可复核的巡检结果 | 借用 D 类设备 | 原片、日志、使用许可、时间对齐记录 |

另核对了 [Crazyflie 2.1+ AI 套装](https://store.bitcraze.io/products/the-ai-bundle)。2026-12-20 厂商页面列出预计 2027-01-10 补货，[AI-deck 1.1 规格](https://www.bitcraze.io/documentation/hardware/ai_deck_1_1/ai_deck_1_1-datasheet.pdf)为 320 × 320 单色相机。首轮要求 RGB 原片，故不列入五套报价。

## 4. 按国内回价比较总额和交期

在仓库根目录运行。第一条显示公开小计，第二条生成空白回价表。最后一条使用示例日期，请按实际询价和目标时间替换。

```bash
python -m qualification.platforms
python -m qualification.platforms --template local/aircraft.csv
python -m qualification.platforms --quotes local/aircraft.csv --as-of 2026-12-19 --need-by 2027-01-31
```

保留原料号、数量和品名，按 UTF-8 CSV 保存。`line_cny_delivered` 填整行数量的含税到手总价，运费只计一次。`delivered_days` 填下单到送达的自然日，`valid_from` 和 `valid_through` 填报价或资产确认有效期，日期形如 `2026-12-19`。`reference` 填脱敏凭证代号。

- `QUOTED` 填正数。`INCLUDED` 填 0，凭证栏引用同路线付费主项的完整 ID，交期与主项一致。`OWNED` 填 0 元和 0 天，凭证栏填已核实的资产或服务编号。
- 空缺、过期或 `HOLD` 的项目会列入 `missing`。该路线暂不出总价与齐套日。资料有效且齐全后，`critical` 给出最长交期项，`LATE` 表示晚于目标，`REVIEW` 表示可进行方案评审。
- 估算假设同日并行下单。若需先到样再购买下一件，按依赖顺序拆批，单独登记后续里程碑。齐套之后再排验收、装配、联调、场地和飞行。供应商改版、到货替代或延期时，重开对应接口检查。

## 5. 中国大陆户外试验前的核对

以 2026-12-19 核对的资料为基础。采购时核对型号，实际飞行前复查当地要求。

1. **生产者和识别码**　[工信部第 66 号令第二至八条](https://www.miit.gov.cn/zcfg/jdcjxl/art/2024/art_736ee4c79f2f4883a2d43f0673705bd5.html)覆盖组装和拼装。组装机的生产者须在首次飞行前完成唯一产品识别码信息备案。先确认生产者是谁、怎样获得生产者及型号代码、怎样备案和标注。若自行承担生产者责任，按主管部门流程核实可执行性。
2. **登记、激活和运行识别**　[两项强制国标](https://www.samr.gov.cn/xw/sj/art/2025/art_d802799857c248f7b42b2d33abf0d68a.html)已于 2026 年 5 月 1 日实施。[民航局解读](https://www.caac.gov.cn/ZWFWQJD/ZCJD/202604/t20260421_230620.html)给出了生产者系统中转与自制设备直接交互两种方式。核对实名登记、激活、取消激活、固件版本与系统对接。按[运行识别规范](https://www.caac.gov.cn/XXGK/XXGK/BZGF/BZGF_GJBZ/202601/t20260120_229783.html)和[解读](https://www.caac.gov.cn/XXGK/XXGK/ZCFBJD/202601/t20260120_229793.html)核实本次新机的广播式及网络式运行识别，保留整机验证记录。核实[通信设备核准、频率与使用条件](https://www.miit.gov.cn/jgsj/wgj/wjfb/art/2024/art_1c3a092d3bcd4d41abe69c369ba7bab6.html)。
3. **机型、人员与保险**　按[《无人驾驶航空器飞行管理暂行条例》](https://www.miit.gov.cn/jgsj/zfs/xzfg/art/2023/art_ece2749074fd4c53a915b964d2264fd8.html)核对产品分类和运行性质。轻型的判定还涉及速度、空域保持、可靠被监视和人工介入等条件。小型及以上按规定核对操控员执照，非经营性小型及以上以及经营性飞行核对责任保险。由学校、实验室等单位组织时另核对运营合格证适用情况和单位授权。变化后的机型、性能或登记事项须再核实。
4. **时间和场地**　查[民航局平台公告](https://www.caac.gov.cn/XXGK/XXGK/TZTG/202312/t20231231_222550.html)与 [UOM](https://uom.caac.gov.cn/) 的空域、当地公告和临时管制，核对活动是否需申请、批准及起飞前报告。确定场地方许可、受控测试区、操作人员、观察员、气象条件与备降方案。校园主题可在获准场地用静态目标复现。

## 6. 从开箱到带载验收

[分阶段验证表](../program/flight-plan.csv) · [单架次空表](../program/sortie-form.csv) · [图像和录像处理步骤](hardware.md)

| 阶段 | 进入和通过条件 | 留存记录 |
|---|---|---|
| G0 选型 | 确认上述路径、匹配件、同一版配置清单和书面到手价。若供应商提供试飞支持，一并确认档期 | 报价、图纸、件号、交期和样例数据 |
| G1 来料 | 型号、数量、固件、线序及电池状态符合订单。替代件先评审 | 到货照片、版本和差异表 |
| G2 地面联调 | 拆桨，初查断开动力电池。按手册检查控制、状态、存储与接管。核对 [PX4 执行器检查要求](https://docs.px4.io/main/en/config/actuators)。完成 P1–P3 三张不同照片或录像抽帧、传输、解码、推理和人工复核 | 接口清单、原片哈希、日志、时钟对应关系和报告 |
| G3 逐架次复核 | 实称整机与载荷，核对允许重量、重心、防脱、线束、桨盘净空、视野和传感器。操控员确认手册规定的气象、电量余量、应急处置、现场条件与审批有效 | 当次配置、阈值、检查表和操控员确认 |
| G4 基准 | 在批准条件下，由合适的操控员先验证厂商支持的基准配置，确认正常着陆、日志可读、电量余量符合计划 | 架次编号、时长、起止电量、异常 |
| G5 带载 | 更换支持的任务模块后重做 G2、G3。先静态检查，再分段验证。对照同一场景下的质量、可用时长、画面稳定性、接口与紧固件状态 | 装前装后对比、照片、复测结果。固定相机按 G4 直接进入 G6 |
| G6 复测 | 建议按同一最终配置完成 3 个独立架次，每次 3 个观察位置、1 份完整日志、1 份人工复核的图像报告。保留未通过记录，问题复测后再关闭 | 3 份日志、9 个有来源的图像记录、问题及处置表 |

出现异常振动、固定件位移、识别或控制链路异常、定位告警、余量不足、场地有人进入或天气越限，停止测试并由操控员按手册处置。故障注入和低电量触发测试留在仿真中。真实采集时保留原始记录，公开材料移除人员、车牌、地点、序列号和账号等信息。

### 自动整理 G6 记录

每个架次使用独立编号，例如 `S01`。先按[采集指南](hardware.md)完成校验、推理和交接记录。按下方结构存放，`S02`、`S03` 同样整理。这个目录用于同一最终配置的复测。基准、带载初试和其他版本各自留存。

```text
local/G6/
  S01/
    log.ulg            原始飞行日志，保留实际扩展名，主文件名用 log
    recording.mp4      视频模式保留原片，扩展名与实际格式一致
    P1.jpg  P2.jpg  P3.jpg
    manifest.json
    detections.json
    inspection.html
    bench-record.csv
  S02/
  S03/
```

```bash
python -m qualification.trials --draft local/G6
python -m qualification.trials --check local/G6/sorties.csv
```

1. 第一条命令按子目录建表，计算日志、图像清单和报告指纹，所有架次初始状态为 `HOLD`。不覆盖已有记录。后续新增架次可在独立目录生成该行，连同对应子文件夹追加到本批次，保留原行。
2. 人工复核每个位置，在 `bench-record.csv` 的 `human_decision` 填 `CONFIRMED`（确认目标）、`CLEAR`（确认无目标）或 `CORRECTED`（已修正，`exception` 填明原因）。原始推理文件保持不变。
3. 在 `sorties.csv` 录入实际版本、人员代号、场地与审批依据、飞前检查单、同一时间基准的对齐依据、起止电量百分数、已批准的最低余量、起飞质量与限值（克）、时长（秒）和复核人。所有检查项完成后填 `YES`，复核后填 `REVIEWED`。替换掉的失败架次标为 `SUPERSEDED`，记录关联问题和复核人。仍需处理的异常保留 `HOLD`。
4. 运行第二条命令。系统核对架次和文件夹、原片、日志、图像清单、三张图片、检测记录、人工结论及配置一致性。三次及以上记录完整、没有待处理项时显示 `RECORDS COMPLETE`。重复日志、相同图片、同一视频再抽帧、固件变化、余量不足或超出填写的重量限制会阻断本批复核。

程序检查记录完整性。飞行日志的内容、照片与现场位置的对应、指令响应、实际授权和处置结论由操控员和复核人核实。

原竞赛 Q13、台架 Q15 和新平台 G0–G6 分开验收。更换平台后按交付机型重新定义质量、功率和可用时长基线。`G6` 的三次复测是本项目建议的验收条件。
