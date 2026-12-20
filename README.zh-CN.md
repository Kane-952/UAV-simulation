# 无人机巡检系统｜工程验证与交付

**[在线回放](https://kane-952.github.io/uav-engineering-qualification/#flight)** · [English](README.md) · [英文状态页](docs/status.md) · [五种采购方案](docs/aircraft.zh-CN.md) · [相机接线与采集](docs/hardware.md)

项目从校园与园区巡检任务出发，串联飞行控制、车辆检测、可拆任务舱设计和整机验证。**5 次通过验收的 PX4 软件在环任务共通过 128 项检查**，包括 3 次常规巡检、1 次 AI 故障返航和 1 次低电量返航。

![校园巡检仿真，从起飞、航点悬停到返航降落](docs/assets/inspection.gif)

*左侧为 Gazebo 校园场景录屏节选，右侧汇总另行在默认场景中完成的 5 次任务验收结果。*

## 一次航点中断如何定位和复测

首次巡检在第一个航点中断，检测程序已经写出了结果。任务程序从批次顶层读取样本编号，实际编号保存在第一条图像记录中。修正读取位置并校验样本和任务编号后，常规巡检从 **17/24 项通过，提升到连续 3 次各 24/24 项通过**。[查看故障原始记录与修复](docs/incident.md) · [查看系统联调与返航时间线](docs/integration.md)

![常规巡检、AI 故障与低电量返航的航迹和高度](docs/assets/flight-zh.png)

[切换任务查看返航时刻](https://kane-952.github.io/uav-engineering-qualification/#flight) · [核对 128 项检查](reports/checks.csv) · [追踪 16 项验收标准](https://kane-952.github.io/uav-engineering-qualification/#quality)

## 从仿真到样机方案

| 460 mm 机体布局 | 可拆卸任务舱基板 |
|:---:|:---:|
| ![机体布局图](docs/assets/airframe.png) | ![基板开窗设计](docs/assets/plate.png) |

基板开窗后，计算质量从 38.62 g 降至 20.78 g，**减重 17.84 g（46.20%）**。[24 行分层物料表](reports/bom.csv)单独核算任务舱。可查看[安装接口](docs/assets/interface.png)、[台架底板三维模型](hardware/B01-R1.stl)及[五种整机采购方案](https://kane-952.github.io/uav-engineering-qualification/#supply)。

<details>
<summary>展开研发排期，查看 9 个工作包、10 项交接和 3 种资源与延期情景</summary>

![变更评审排期图](docs/assets/schedule.svg)

[比较交付日](https://kane-952.github.io/uav-engineering-qualification/#plan) · [接口表](program/interfaces.csv) · [风险清单](program/risks.csv) · [第一周英文周报](docs/week-1.md) · [第二周英文周报](docs/week-2.md)

</details>

## 先看一次任务

下载仓库并解压，直接打开 [docs/index.html](docs/index.html)。在「飞行记录」切换任务，点击事件跳转到对应的航迹和高度。其余五个视图可比较排期、筛选未通过的验收项、复核算法变更、查看机械设计和逐项核对采购清单。

在仓库根目录用 Python 3.11 或 3.12 执行以下命令。基础验证只需要标准库。

```bash
python -I -S -B verify.py
```

程序执行 110 项自动化测试，核验 49 个冻结文件，重放任务和安全逻辑，再检查报表、图纸和网页数据。原仿真采用 PX4 v1.17.0、Gazebo `gz_x500` 和 `default` 场景。航点触发离线推理，每个航点使用预先指定的测试图像。

| 工程问题 | 结论 | 证据 |
|---|---|---|
| 首次完整巡检为何停在 WP1 | 首次通过 17/24 项。修正批次读取并核对样本及运行编号后，连续三次通过 24/24 项 | [问题复盘](docs/incident.md) · [回归测试](tests/test_inspection.py) |
| 发出返航请求后是否落地 | 两次故障场景各通过 28/28 项。独立复算 11 次航点停留、9 次推理完成、5 次落地和解除武装 | [遥测复算](reports/crosscheck.csv) · [逐项检查](reports/checks.csv) |
| 置信度是否调高到 0.35 | 被删的 3 个候选此前均获人工确认，另 2 个已否决候选仍保留。维持 0.25 | [变更评审](docs/change.md) · [19 条对照](reports/change_impact.csv) |
| 复核资源如何影响交付 | 一个复核人预计第 9 个工作日完成，增加一人预计第 8 天。样本延期两天时预计第 10 天 | [工作分解与排期](docs/program.md) |
| 首版实物怎么落地 | 先做台架与数据交接，再比较五种配置的交期、安装接口和带载条件 | [采购指南](docs/aircraft.zh-CN.md) · [询价稿](sourcing/aircraft-rfq.md) · [试验计划](program/flight-plan.csv) |

## 按模块验证

```bash
python -m qualification.crosscheck
python -m qualification.vision
python -m qualification.stations
python -m qualification.planning --qa 2
python -m qualification.platforms
python -m unittest tests.test_inspection tests.test_crosscheck -v
```

- **任务回放**　[原始尝试索引](evidence/attempts.json)保留 9 次运行的结果。5 次验收任务包含 2,354 条遥测与 3,553 条事件。[安全逻辑](reports/scenarios.csv)覆盖 30 个策略场景和 12 个指令适配场景。
- **感知验证**　20 张 Open Images 图片、18 个车辆标注框和 411 个候选预测，完整候选集 AP50 为 71.40%。[采集程序](docs/hardware.md)可导入照片、录像或连接相机，生成带框网页、检测记录和交接清单。
- **逐航点诊断**　[WP3 的空结果](reports/waypoints.csv)交接正确，图上的车辆却被漏检。把阈值降到 0.20 仍漏检，降到 0.01 后找回该车，整批待复核框从 19 增至 91 个。保留 0.25，并把无候选的图像纳入人工复核。
- **结构与物料**　[460 mm 设计](docs/design.md)估算整机 1,428.16 g，含 162.16 g 任务舱。[桌面底板](hardware/README.md)提供打印对位图、STL 与 DXF。更换平台后重新称重、核对供电和测量续航。
- **项目管理**　[验证矩阵](reports/qualification.csv)将 16 项标准关联到版本、职能、结果与证据，11 项已通过。另有[接口表](program/interfaces.csv)、[行动项](program/actions.csv)、[问题](program/issues.csv)、[风险](program/risks.csv)、[会议议程](docs/meetings.md)和[决策记录](program/decisions.csv)。

飞行后可用[架次记录检查程序](qualification/trials.py)核对同一配置下至少三份独立日志、每架次三个位置的图像、检测输出和人工决定。命令和目录结构见[带载验收方案](docs/aircraft.zh-CN.md)。

## 后续验证与维护

人工独立复核、国内正式回价、阈值变更、整机与相机实测分别登记。自主采集和询价记录放入 `local/`。模型、图片来源及复用条件见 [SOURCES.md](SOURCES.md)。

调整源表后，先更新派生文件并检查差异，再执行只读验证。

```bash
python verify.py --refresh
python verify.py
```

[自动化检查配置](.github/workflows/verify.yml)覆盖 Windows 和 Linux。冻结证据保留比赛时的版本。
