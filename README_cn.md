# LooperRobotics Ego CLI

## 概述

`looper_cli.py` 是用于管理 LooperRobotics Ego 设备的命令行工具，此版本随 `zyh/egodev` 分支提供。

当 Web 管理页面不可用、需要脚本化执行、或者希望把设备运维流程做成可重复操作时，可以使用它来完成设备检查、OTA 升级和常见维护任务。

当前已覆盖的能力：

- 自动探测设备地址并查看当前固件版本
- 查看与 Web 仪表盘同源的 `softwareVersion` 和 `firewareVersion`
- 查看已发布 OTA 版本并执行 OTA 升级
- 查看和修改网络配置
- 查看和修改 DDS 配置
- 查看系统监控、系统信息、设备时间
- 将设备时间同步到本机时间
- 控制 Looper 重启、Insightfull 启动/暂停/停止
- 执行 restore-to-factory 的 shallow 和 deep 恢复
- 查看/切换校准模式、上传校准参数和校准备份恢复
- 立体相机配置的查询和更新
- 中央相机配置的查询和更新
- 手动曝光、AE 曝光上限和 ROS 曝光调试话题的查询和设置
- 深度流（深度估计）开关的查询和切换
- Ego 手部关键点检测开关（`enable_hand`）的查询和切换
- 检查和更新与 Web 模型设置页对齐的检测模型配置
- 获取系统日志，或在无日志接口时回退到诊断快照



## 版本commit对应信息

1.2.3版本及以前的版本对应commit：`d5efdabb2088c735a3592ab7a29e274e2e039a8c`

1.2.4-1.2.5版本对应commit：`5930bb25a6d7f2902c6e89fe80f62007195a16f4`

2.0.0-2.1.0版本对应commit `ffbd22299a73dc725af33c73a3ffe6c129ad54c4`



## 目录结构

- `looper_cli.py`：CLI 入口脚本
- `looper_cli/`：命令解析、设备操作、OTA、HTTP、输出和错误处理模块
- `README.md`：英文文档
- `README_cn.md`：中文文档

## 快速开始

查看整体帮助：

```bash
python3 looper_cli.py --help
python3 looper_cli.py help
```

查看某个命令或子命令的帮助：

```bash
python3 looper_cli.py help ota
python3 looper_cli.py help ota upgrade
python3 looper_cli.py help network set
python3 looper_cli.py help restore
```

查看版本：

```bash
python3 looper_cli.py --version
```

## 设备地址规则

CLI 同时兼容旧版和新版 Insight 网络配置。

通常在 Insight `v1.2.2` 之前常见的旧地址：

- `http://192.168.137.100`
- `http://looperrobotics.net`

通常在 Insight `v1.2.2` 及之后常见的新地址：

- `http://169.254.10.1`
- `http://looper.local`

如果没有显式传入 `--device-base-url`，CLI 会自动探测这些已知地址，并优先使用第一个可访问的设备地址。
显式指定时，CLI 使用该地址，连接失败时不会改用探测到的地址。

示例：

```bash
python3 looper_cli.py current
python3 looper_cli.py --device-base-url http://169.254.10.1 current
```

## 命令总览

顶层快捷命令：

```bash
# 查看版本信息
python3 looper_cli.py current
# 列出已有的ota升级包列表
python3 looper_cli.py list
# 升级到最新发布的版本
python3 looper_cli.py upgrade --latest
# 升级到指定版本号的版本
python3 looper_cli.py upgrade --version 1.2.3
```

分组命令：

```bash
python3 looper_cli.py ota list
python3 looper_cli.py ota upgrade --latest

# 查看设备网络信息
python3 looper_cli.py network show
# 设置ip为20网段（主机169.254.20.1，从机169.254.20.2）
python3 looper_cli.py network set --segment 20
# 指定设置主从机ip
python3 looper_cli.py network set --master-ip 169.254.20.1 --slave-ip 169.254.20.2
# 查询和设置 Insight 9P/9G 的以太网口（需设备支持）
python3 looper_cli.py network show --interface eth0
python3 looper_cli.py network set --interface eth0 --device-ip 192.168.20.10 --gateway 192.168.20.1

# 查看设备的dds模式
python3 looper_cli.py dds show
# 设置设备的dds模式为cyclonedds模式
python3 looper_cli.py dds set cyclonedds
# 设置设备的dds模式为fastrtps模式
python3 looper_cli.py dds set fastrtps


# 查看设备监控的信息，包含cpu内存使用率
python3 looper_cli.py monitor status
# 以json形式显示
python3 looper_cli.py monitor status --json

# 系统重启
python3 looper_cli.py system reboot
# 浅恢复出厂，恢复到当前版本初始状态
python3 looper_cli.py system recovery shallow
# 深恢复出厂，删除所有软件，需要重新进行ota升级
python3 looper_cli.py system recovery deep
# 查看设备信息，温度与设备运行信息
python3 looper_cli.py system info

# 查看设备信息
python3 looper_cli.py time show
# 查看 NTP 时间同步状态
python3 looper_cli.py time status
# 开启或关闭 NTP 时间同步
python3 looper_cli.py time enable
python3 looper_cli.py time disable
# 用本机时间手动同步设备
python3 looper_cli.py time sync

# 启动软件
python3 looper_cli.py insight start
# 关闭软件
python3 looper_cli.py insight stop

# 查看当前标定模式状态
python3 looper_cli.py calibration status
# 使能标定模式
python3 looper_cli.py calibration enable
# 关闭标定模式
python3 looper_cli.py calibration disable
# 上传标定文件
python3 looper_cli.py calibration upload calibration.yaml
# 上传标定文件到自定义端点（例如 /api/upload）
python3 looper_cli.py calibration upload calibration.yaml --endpoint /api/upload
# 从备份恢复标定文件
python3 looper_cli.py calibration restore

# 先列出可用的立体相机选项
python3 looper_cli.py camera stereo list
# 查看当前立体相机配置
python3 looper_cli.py camera stereo show
# 使用列出的值之一设置立体相机配置
python3 looper_cli.py camera stereo set --option 'mono8 544x640 30fps' -y
# 为支持 HDR 的双目相机开启 HDR
python3 looper_cli.py camera stereo set --option 'mono8 544x640 30fps' --hdr on -y

# 先列出可用的中央相机选项
python3 looper_cli.py camera central-camera list
# 查看当前中央相机配置
python3 looper_cli.py camera central-camera show
# 使用列出的值之一设置中央相机配置
python3 looper_cli.py camera central-camera set --option 'mjpg 1088x1920 30fps' -y

# 查看当前传感器姿态协方差发布设置
python3 looper_cli.py sensor pose-cov show
# 开启姿态协方差发布
python3 looper_cli.py sensor pose-cov enable -y
# 关闭姿态协方差发布
python3 looper_cli.py sensor pose-cov disable -y

# 查看当前深度流开关状态
python3 looper_cli.py deep-flow show
# 开启深度流
python3 looper_cli.py deep-flow enable -y
# 关闭深度流
python3 looper_cli.py deep-flow disable -y

# 同时启用深度流和目标检测
python3 looper_cli.py deep-flow set both -y
# 以 JSON 格式显示深度流状态
python3 looper_cli.py deep-flow show --json

# 查看已保存的手部检测开关
python3 looper_cli.py hand show
python3 looper_cli.py hand show --json
# 开启或关闭手部检测，保存后重启相机服务
python3 looper_cli.py hand enable -y
python3 looper_cli.py hand disable -y

# 查看与 Web 模型设置页一致的检测模型配置
python3 looper_cli.py model-setting show
# 开启检测模式并更新标签名称
python3 looper_cli.py model-setting set --enable --label-name object -y
# 关闭检测模式
python3 looper_cli.py model-setting set --disable -y

# 查看设备所有监控的状态信息
python3 looper_cli.py logs fetch
# 将设备状态信息输入到文件
python3 looper_cli.py logs fetch --output device_logs.zip

# 查看ros domain id
python3 looper_cli.py ros domain-id show
# 设置ros domain id
python3 looper_cli.py ros domain-id set --ros-domain-id 1 -y

# 查看ros topic name
python3 looper_cli.py ros topic show
# 设置ros topic name
python3 looper_cli.py ros topic set --node-name insight_full --camera-namespace camera --camera-name camera -y

```



## OTA 工作流程

执行 OTA 相关命令时，CLI 当前会按以下流程工作：

1. 解析并探测可访问的设备地址
2. 查询设备当前版本
3. 从 `https://looper-robotics.com/pb` 获取 OTA 发布信息
4. 下载目标版本对应的固件与签名文件
5. 以 `4 MB` 分块方式上传固件
6. 调用设备 OTA 启动接口
7. 通过 WebSocket 持续输出设备侧 OTA 日志

## 行为说明

`list` 和 `ota list`

- 两者等价
- 会显示版本号、发布日期、文件数、通道、记录 ID 和发布说明
- 长发布说明会自动换行，方便终端阅读

`upgrade` 和 `ota upgrade`

- 两者等价
- 必须二选一传入 `--version <x.y.z>` 或 `--latest`
- 可通过 `--watch-seconds` 控制启动升级后继续跟踪设备侧日志的时长

`device versions`

- 读取与 Web 前端一致的版本信息来源
- 显示 `softwareVersion` 和 `firewareVersion`

`network set`

- 支持 `--segment <n>`，也支持显式传入 `--master-ip` 与 `--slave-ip`
- 例如 `--segment 20` 会推导为 `169.254.20.1` 和 `169.254.20.2`

`dds set`

- 目前支持 `cyclonedds` 和 `fastrtps`

`monitor status`

- 汇总 CPU、内存、温度、运行时长和 IP 等信息
- 包含与 Web Time Sync 页面相同的时间同步状态
- `--json` 会输出原始数据

`model-setting show` 和 `model-setting set`

- 与 Web Model Settings 页面保持一致，调用 `/api/model-setting`
- 读取当前的 `enabled`、`labelName` 和 `currentModel`
- 支持 `--enable`、`--disable` 和 `--label-name` 来更新设备侧配置

`time status`、`time enable` 和 `time disable`

- 对齐 Web Time Sync 页面
- 读取和写入 `/api/time-sync-setting`
- `time status --json` 会输出原始响应数据

`system recovery`、`restore`、`recovery`

- 指向同一套 restore-to-factory 行为
- `shallow` 表示恢复到当前版本的初始状态
- `deep` 表示删除软件，之后需要重新 OTA

`insight stop`

- 与 Web 一样调用 `POST /api/insight-stop`
- `looper control insight-stop` 是同一个动作的别名入口

`calibration upload`

- 默认向 `/api/upload` 上传 `.yaml` 标定文件
- 若某个固件使用自定义上传接口，可通过 `--endpoint` 显式指定

`calibration restore`

- 从设备恢复校准参数备份文件
- 查找 `.bak` 文件并将其复制回原始文件名
- 用于恢复之前的校准设置

`camera stereo list`、`camera stereo show` 与 `camera stereo set`

- 列表通过 `/api/stereo-config` 读取设备支持的编码、输出分辨率和帧率，查询与设置使用 `/api/stereo-format`
- `--option` 可选完整格式。指定 `--fps` 或只提供帧率时，必须唯一匹配一个格式
- 支持 HDR 的 Insight 设备可使用 `--hdr on/off`。在支持 HDR 的格式之间切换时保留当前开关，选到其他格式时按 Web 行为关闭 HDR

`camera central-camera list`、`camera central-camera show` 与 `camera central-camera set`

- 与 Web 端 central camera 设置页面保持一致
- 先列出可用的 central-camera 选项，再用其中之一进行设置
- 通过 `camera central-camera set --option '<值>'` 配置设备
- 选择的值会通过设备端 camera format 接口下发，并在应用后重启设备

#### 相机曝光

**1. 在电脑上连接设备并查看设置**

在能打开设备 Web 管理页的电脑上打开终端，进入包含 `looper_cli.py` 的目录。使用下载包时，进入解压出的 `looper_cli` 目录。使用 Web 仓库源码时，进入仓库下的 `looper_cli` 子模块目录。把下面的路径和地址换成你的 CLI 目录和设备 Web 地址。还没有 CLI 时，参见[通过设备接口下载 CLI](#通过设备接口下载-cli)。

```bash
cd /path/to/looper_cli
LOOPER_DEVICE_URL=http://169.254.10.1

python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure show
```

`show` 会显示设备模式、支持的目标、保存值、出厂值和 ROS 曝光调试状态。识别到下表档位时，还会显示当前允许设置的最大值。需要 JSON 时，在命令末尾加 `--json`。省略 `--device-base-url` 时，CLI 会自动探测设备。连接了多台设备时，用 `--device-base-url` 选定要操作的设备。

**2. 选择相机并设置曝光**

`stereo` 是双目相机，左右目共用一组曝光设置。`central-camera` 是中央 RGB 相机。根据 `show` 的结果，选择支持的目标和所需的命令。

| 相机采集档位 | 手动曝光和 AE 上限的最大值 |
| --- | --- |
| 双目 SC132GS（线性，2 lane） | 15.80 ms |
| 中央 RGB IMX415（1080p，30 fps） | 33.21 ms |

超过表中对应档位最大值的请求会在写入前被拒绝，因此不会触发相机服务重启。

```bash
# 手动曝光固定为 3 毫秒
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set stereo --manual-ms 3
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set central-camera --manual-ms 3

# 启用自动曝光，并将上限设为 3 毫秒
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set stereo --ae-max-ms 3
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set central-camera --ae-max-ms 3

# 切回自动曝光，沿用已保存的上限
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set stereo --auto
```

`--ae-max-ms 0` 会启用自动曝光并使用出厂 AE 调参。写入命令默认需要确认，在命令末尾加 `-y` 可跳过确认。设置有变化时，相机服务会重启，采集可能短暂中断。手动曝光值超出 ISP 支持范围时，相机可能启动失败，设备会尝试恢复旧配置并再次启动。

设置后再次运行 `show`，确认对应相机的保存值。设备处于 ROS 模式时，还可以按下一步检查实际曝光。

**3. 在 ROS 模式下验证实际曝光**

先在电脑上开启曝光调试话题。

```bash
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure debug enable
```

然后在设备终端加载 ROS 2 工作空间，查找话题并读取一条中央 RGB 的曝光数据。将示例中的话题名换成 `topic list` 查到的完整路径。

```bash
source /userdata/install/setup.bash
ros2 topic list | grep '/camera_param$'
ros2 topic echo /camera/camera/camera_param --filter 'm.camera_index == 2' --once
```

`camera_index` 为 `0`、`1`、`2` 时分别对应左目、右目和中央 RGB。`manual_attr.exp_time` 的单位是秒，`0.003` 秒等于 3 毫秒。手动曝光的读数可能因传感器的曝光步长而略有差异。自动曝光的读数会随光线变化。检查上限时，可查看设备的相机启动日志，确认已加载 `stereo_ae_max_exposure_ms` 或 `rgb_ae_max_exposure_ms` 对应的调参。

也可以在电脑上订阅。电脑的 ROS 2 环境需要加载包含设备同版本 `vision_msgs/msg/CameraExposure` 消息定义的工作空间。如果能列出话题，但 `echo` 报 `message type ... is invalid`，先检查该消息类型是否已加载，或直接在设备终端读取。

**4. 恢复出厂曝光或关闭调试**

`reset` 同时恢复所选相机的手动曝光值和 AE 上限。调试话题可单独关闭。

```bash
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure reset stereo
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure reset central-camera
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure debug disable
```

#### EgoHalo 和 Insight 7 Duo 曝光

沿用上面的设备地址和 `camera exposure show`。这两款设备使用 `quad` 目标，为直连相机共用一组曝光时间和模拟增益。曝光时间单位为毫秒，模拟增益为倍率，出厂配置为自动曝光和 `1.0x` 模拟增益。

```bash
# 给直连相机设置 3 毫秒手动曝光和 1.0x 模拟增益
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set quad --manual-ms 3 --analog-gain 1

# EgoHalo 启用自动曝光，并把四路的曝光上限设为 5 毫秒
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set quad --ae-max-ms 5

# 切回自动曝光，沿用已保存的 AE 上限和模拟增益设置
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure set quad --auto

# 恢复该目标支持的出厂曝光设置
python3 looper_cli.py --device-base-url "$LOOPER_DEVICE_URL" camera exposure reset quad
```

EgoHalo 固件支持 `quad_ae_max_exposure_ms` 时，`show` 会显示 AE 的保存上限和出厂值。使用 `--ae-max-ms 0` 可启用出厂 AE 调参。`show` 用来核对保存值，实际曝光通过设备日志或 ROS 话题检查。

`--analog-gain` 可以单独更新保存值，手动曝光时生效。设备 ISP 校验当前相机支持的实际范围。配置变更会重启相机，录制中会拒绝修改。若新配置启动失败，设备会尝试恢复旧配置并再次启动。ROS 曝光调试仍通过 `camera exposure debug enable` 或 `disable` 操作，话题路径以设备的 `ros2 topic list` 输出为准。

`deep-flow show`、`deep-flow enable`、`deep-flow disable` 与 `deep-flow set`

- 对应 Web 端 Looper 控制页面上的深度流开关
- `show` 查看当前状态，`--json` 输出原始响应数据
- `enable` 与 `disable` 写入 `/api/deep-flow` 并重启相机服务以使配置生效
- 在支持组合模式的固件上，`set <模式>` 可选择 `none`、`depth`、`detection` 或 `both`，并回读确认保存结果

`hand show`、`hand enable` 与 `hand disable`

- 调用设备的 `/api/hand` 接口；需要部署包含该接口的新后端及新版 CLI
- 读写 `enable_hand` 开关
- 沿用 `quad_hand_camera`、检测阈值和其他已有配置；手部检测独立于 `perception_engine`
- 保存后重启 Ego 采集服务
- 复用 Ego 的录制占用检查和相机配置锁；正在录制或切换视频格式时返回占用错误
- `show` 显示已保存的配置，不代表模型已加载或已检测到手部
- EgoHalo 固件需包含 LooperHub `98fc74f`（PR #313）的手部管线及配套模型
- 省略 `-y` 时会先询问确认；重启失败会返回错误，并说明配置已保存
- 指定 `--device-base-url` 时只操作该设备，参数放在 `hand` 前，例如：

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 hand enable -y
```

`logs fetch`

- 会优先尝试已知的日志下载接口
- 如果设备没有可用日志归档接口，会回退到诊断快照
- 支持 `--output` 指定保存路径

## 更多 Web 设备功能

用 `--device-base-url` 指定设备地址。设备后端会根据型号、固件和能力设置决定接口是否可用。

| 功能 | 命令 |
| --- | --- |
| Insight 9P/9G 网口 | `network show --interface eth0`，显示保存的 IP、实时地址和链路状态 |
| Insight 9P/9G 设备模式 | `device mode show`，再用 `device mode set ros` 切换到设备列出的模式 |
| Insight 9P/9G NTP 服务器 | `time ntp-server show`、`time ntp-server set 192.168.1.10`、`time ntp-server set --automatic` |
| 休眠和唤醒状态 | `insight status`，读取采集服务的运行状态 |
| RealSense 兼容模式 | `compatibility show`、`compatibility enable`、`compatibility disable` |
| 检测模型写入 | `model-setting write ./model.bin`，上传本地文件并由设备应用 |
| EgoHalo 四目编码 | `camera quad show`、`camera quad set h265`，查询可区分已保存配置与实际输出 |
| EgoHalo 风扇转速 | `fan show`，只读百分比与控制模式 |

EgoHalo 采集数据命令沿用网页的 Looper 账号授权和设备配对。每次运行按终端提示在浏览器完成授权，账号需要 Data Upload 权限。设备要求配对码时，加 `--prompt-pair-code` 在终端输入。

```bash
python3 looper_cli.py --device-base-url "$DEVICE_URL" recordings list
python3 looper_cli.py --device-base-url "$DEVICE_URL" recordings download RECORDING_ID FILE_NAME --output ./FILE_NAME
python3 looper_cli.py --device-base-url "$DEVICE_URL" recordings upload RECORDING_ID
```

用列表中的实际录制 ID 和文件名替换示例。下载会校验文件分片，目标文件已存在时会报错。上传会将指定录制发往 Web 使用的云端，并按云端计划跳过已上传的分片。

## 已覆盖的设备 API

当前 CLI 已覆盖这些确认可用的设备本地接口：

- `/api/version`
- `/api/reboot`
- `/api/insight-start`
- `/api/insight-stop`
- `/api/insight-status`
- `/api/insight-pause`
- `/api/system/recovery`
- `/api/mode`
- `/api/ip-config`
- `/api/device-mode`
- `/api/compatibility-mode`
- `/api/dds-type`
- `/api/system-time`
- `/api/cpu-monitor`
- `/api/memory-monitor`
- `/api/system-info`
- `/api/time-sync-setting`
- `/api/time-sync/ping`
- `/api/set-time-v2`
- `/api/ota/upload`
- `/api/ota/start`
- `/api/ota/ws`
- `/api/upload` (支持备份现有文件的多部分表单文件上传)
- `/api/restore` (恢复备份文件)
- `/api/sensor-pose-cov` (GET/POST publish_pose_cov 配置)
- `/api/stereo-config` (GET 设备支持的双目格式)
- `/api/stereo-format` (GET/POST 双目格式和 Insight HDR)
- `/api/camera-format` (GET/POST 中央相机配置)
- `/api/camera-format-options` (GET 可用中央相机选项)
- `/api/camera-exposure` (GET/POST 手动曝光、AE 上限和 ROS 曝光调试设置)
- `/api/write-model` (POST 检测模型文件)
- `/api/quad-video-format` (GET/POST EgoHalo 四目编码)
- `/api/fan-speed` (GET EgoHalo 风扇)
- `/api/export/v1/` (EgoHalo 录制导出协议)
- `/api/deep-flow` (GET/POST 深度流开关配置)
- `/api/hand` (GET/POST `enable_hand` 手部关键点检测开关)

## 故障排查

- 先确认当前主机可以访问设备所在网络
- 运行 `python3 looper_cli.py current`，确认自动探测命中了哪个地址
- 自动探测不合适时，使用 `--device-base-url` 显式指定设备地址
- 确认设备当前没有被其他 OTA 任务占用
- OTA 上传和安装过程中保持供电和网络稳定

## 通过设备接口下载 CLI

后端提供了 CLI 下载接口，可以直接从设备拉取完整 CLI 包：

```bash
curl -L http://<device-host>/api/looper-cli/download -o looper_cli.tar.gz
tar -xzf looper_cli.tar.gz
python3 looper_cli/looper_cli.py --help
```

如果想先查看下载信息：

```bash
curl http://<device-host>/api/looper-cli
```
