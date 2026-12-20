# RGB 巡检任务舱台架

先用一台电脑和一只 USB 摄像头跑通三个位置的采集与检测。需要便携采集时，把相机端换成 Raspberry Pi Zero 2 W 和 Camera Module 3，电脑端继续使用同一套模型。两条路线都不需要电机、螺旋桨、飞控或动力电池。

**本地验证进度**　文件导入和 CPU 推理已用三张原始图片跑通，候选数依次为 1、2、0。相机驱动通过模拟接口测试。首次实物采集使用 Q15 记录。

## 1. 选一套设备

| 部件 | USB 直连 | 独立采集端 |
|---|---|---|
| 采集器 | 电脑可识别的 USB 摄像头或内置摄像头 | Raspberry Pi Zero 2 W 一块 |
| 图像传感器 | 摄像头自带 | 标准版 Camera Module 3 一个 |
| 数据连接 | USB 或内置连接 | Standard–Mini **相机**排线一根，15 针端接相机，22 针端接 Zero |
| 电源 | 电脑 USB | [官方 Micro USB 电源](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/)接 PWR IN，按[板卡简报](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-product-brief.pdf)的 5 V、2.5 A 输入规格选配 |
| 储存与固定 | 电脑磁盘、桌面支架 | 预装 Raspberry Pi OS 的 microSD 卡、读卡器、绝缘底座、相机支架与理线件 |
| 推理端 | Windows 或 Linux 电脑 | 同左，树莓派负责拍照与保存 |

[官方相机安装图和命令](https://www.raspberrypi.com/documentation/accessories/camera-software.html) · [相机排线规格](https://www.raspberrypi.com/products/camera-cable/) · [主板接口](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/) · [电源规格表](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html)

需要一起固定主板和相机时，可用 [B01-R1 底板和对位图](../hardware/README.md)。临时台架使用成品相机支架和独立绝缘底座即可。

## 2. 摆放与接线

1. 先用可调桌面支架固定相机，主板放在绝缘底座上，接头附近留出弯曲余量。将拍摄方向标为 P1、P2、P3。选三个能清楚区分的画面，包括一个无车画面。用可公开使用的车辆图片做静态目标也可以。
2. USB 路线直接接电脑。树莓派路线先关机并拔掉电源，打开 CSI 排线座锁扣。按官方安装图核对触点方向，分别插入 15 针与 22 针端并锁紧。不要用 DSI 显示排线代替相机排线。
3. 通过 Raspberry Pi Imager 给 microSD 写入带 `rpicam-apps` 的 Raspberry Pi OS，配置本机账户。选用局域网复制时，可在写卡阶段配置 SSH 和 2.4 GHz Wi-Fi。插卡后再接电源。系统启动后执行 `rpicam-hello --list-cameras`。能列出传感器后继续。
4. 台架用独立支架完成接口验证。原设计的 [任务舱接口图](assets/interface.png) 和 [轻量化基板](assets/plate.png) 用于后续机械评审。先测量实际安装孔、相机视场和排线弯曲空间，再决定转接件。

```mermaid
flowchart LR
  U[USB camera] --> A[Computer capture]
  C[Camera Module 3] -->|CSI 15 to 22 pin| P[Zero 2 W]
  P -->|microSD| F[3 JPEGs and manifest]
  A --> F
  F -->|copy session folder| V[Identity and file checks]
  V --> N[CPU inference]
  N --> H[HTML report and JSON]
```

## 3. 电脑端环境

以下命令在仓库根目录执行。电脑端使用 Python 3.12。采集与推理分开安装，避免不同 OpenCV 和 NumPy 版本的依赖冲突。Windows PowerShell 示例无需激活环境。

```powershell
python -m venv local/vision
.\local\vision\Scripts\python.exe -m pip install -r requirements-vision.txt
```

从 [YOLOv5 v7.0 模型文件](https://github.com/ultralytics/yolov5/releases/download/v7.0/yolov5n.onnx) 获取权重，放到 `local/model/yolov5n-v7.0.onnx`。程序在推理前校验 [模型指纹](../configs/vision.json)。在 Linux 上把虚拟环境中的 `Scripts\python.exe` 换成 `bin/python`。运行 `python verify.py` 检查历史任务不需要安装这些包。

### A. 电脑摄像头

```powershell
python -m venv local/usb
.\local\usb\Scripts\python.exe -m pip install -r requirements-usb.txt
.\local\usb\Scripts\python.exe -m bench capture --source usb --device 0 --out local/run-001
```

每次看到提示，再调整画面并按回车。程序只在操作员确认后访问设备，每个位置拍摄后释放相机。若 0 是内置相机，可按实际设备索引改为 1。中断后使用新目录，如 `local/run-002`。

### B. 树莓派采集

把仓库中的 `bench/` 目录复制到树莓派上的 `~/uav/bench/`。Pi 端只需 Python 3.10 或更新版本和系统相机工具，采集命令不会加载模型。在 Pi 上运行以下命令。

```bash
cd ~/uav
rpicam-hello --list-cameras
python3 -m bench capture --source pi --out local/run-001
python3 -m bench verify local/run-001
```

每个位置拍一张，CSI 采集请求 1280 × 720 JPEG。复制整个 `run-001` 文件夹到电脑的 `local/` 下。可以使用 U 盘，或通过已配置的 [SCP 文件传输](https://www.raspberrypi.com/documentation/computers/remote-access.html)。下面用实际用户名和主机地址替换示例中的 `USER` 与 `HOST`，命令在电脑仓库根目录执行。

```powershell
scp -r USER@HOST:uav/local/run-001 ./local/
```

### C. 已有图片联调

无需访问摄像头。用三个内容不同的 JPEG 文件替换示例输入。该模式在记录中标为 `files`。

```powershell
python -m bench capture --source files --out local/run-001 --files local/a.jpg local/b.jpg local/c.jpg
```

### D. 飞行录像回放

在第 3 节 A 的 OpenCV 环境中，将相机原片放入 `local/`。先回看视频，记录三处目标对应的帧号，再执行下面的命令。帧号从 0 起，按严格递增顺序输入，示例取自仿真录像。

```powershell
.\local\usb\Scripts\python.exe -m bench capture --source video --video local/flight.mp4 --indices 940 1310 1670 --out local/run-001
```

支持本机解码器可读的 MP4、MOV、AVI 或 MKV。程序顺序读取原片，保留视频 SHA-256、三个帧号和解码器报告的帧率，后续步骤与照片相同。若要关联实际航点，另存相机与飞控的时间对齐记录，并用飞行日志核对。随套件采购前，请供应商发一段目标拍摄模式的原片，用这条命令验证能否解码。

## 4. 校验与推理

```powershell
.\local\vision\Scripts\python.exe -m bench verify local/run-001 --decode
.\local\vision\Scripts\python.exe -m bench infer local/run-001 --model local/model/yolov5n-v7.0.onnx
```

打开 `local/run-001/inspection.html`。相片上叠加检测框和置信度，明细写入 `detections.json`。记录检测数量和复核结论。无候选画面也进入人工复核。参考 [WP3 漏检复盘](change.md)，分别记录文件交接是否完整、目标是否存在、候选框是否正确。

| 检查 | 通过条件 | 未通过时 |
|---|---|---|
| 相机与位置 | 来源是 usb 或 pi，三个位置各有一个不同的 JPEG | 查相机权限、索引、接线和光照，换新目录重拍 |
| 交接 | P1 至 P3 顺序正确，复制前后文件指纹相同，三张图均能解码 | 从原卡重新复制并复查，不手改清单 |
| 原始记录 | 每张图有相对时间和保存时间，session 唯一 | 时间异常时保留失败目录，检查系统时钟 |
| 模型 | 权重指纹匹配，三张图都有独立结果和可查看的报告 | 核对模型版本、目录和环境 |
| 中断恢复 | 采集中断不会留下完成清单，重试使用新目录 | 保留日志，登记故障和复测记录 |

使用 [台架记录表](../program/bench-form.csv) 填写实际设备、来源、会话、异常和复核结果。Q15 的验收包含向另一台设备复制并复核。P1–P3 是桌面位置，与 PX4 的 WP1–WP3 分开保存。`saved_utc` 表示落盘时间，文件导入时沿用导入时间。

## 5. 可重复的软件自检

```bash
python -m unittest tests.test_bench -v
python -m bench.smoke --images local/images --model local/model/yolov5n-v7.0.onnx --out local/smoke-001
```

第一条运行模拟测试。第二条使用 [航点配置](../simulation/px4_sitl/mission_config.yaml) 中三个样本 ID 对应的原始 JPEG，自动比对三次历史巡检的图像指纹和候选数量。参考 [文件联调记录](../evidence/bench_smoke.json)。

## 6. 生成交接记录

采集端输出 `Manifest SHA-256`。从采集端的终端另行保留该值。把会话目录完整复制到接收电脑，执行第 4 节的推理，再在接收端运行以下命令。

```powershell
$sourceHash = Read-Host "输入采集端显示的清单 SHA-256"
.\local\vision\Scripts\python.exe -m bench receipt local/run-001 --expect $sourceHash
```

程序检查清单与源端指纹、图像解码、实际分辨率、会话、模型和检测框，写入 `bench-record.csv`。程序保留已存在的记录。填写采集设备、接收设备、操作者代号、系统和人工复核栏。核实三个画面各不相同、接收端独立复核完成后，再作 Q15 判断。出现异常时保留原目录，用新的会话编号复测。照片导入和录像抽帧都标记为 `FILE REPLAY`。
