# LooperRobotics CLI 用户指南（Ego / Insight）

本工具由 Ego 和 Insight 共用。本文按实际命令、设备运行时参数和启动配置整理，核对日期为 **2026-11-17**。命令说明以 CLI 实现（`4ae5f52`）为基线；设备固件可能固定在更早的提交，不能由一个版本号推断全部功能。

当前程序的标题或 `--version` 仍可能显示 “Ego CLI” 或旧的 “Insight Series CLI”；这是名称文案，不能用于识别设备产品或判断命令适用性。

## 阅读顺序

- 客户日常使用：先看产品范围、快速开始和[已实现的 CLI 命令与参数](#已实现的-cli-命令与参数)。
- 查参数：先分清下面三个入口，再看 `insight_param` 与启动配置表。
- CLI 没有对应命令：查看“已可查询/配置但尚未接入 CLI”，使用现有 Web/设备端入口；表中的待接入项不是已经存在的新命令。
- [English guide](README.md)。

## 三个入口不是同一套参数

| 入口 | 在哪里运行 | 用途与生效方式 |
| --- | --- | --- |
| `python3 looper_cli.py ...` | 电脑终端 | 通过设备 HTTP API 管理设备；通常由后端保存配置并执行重启/应用。 |
| `/userdata/install/lib/insight_full/insight_param ...` | 设备 SSH/串口终端 | 通过 Unix socket 查询/控制正在运行的 insight_full；只支持实际注册的参数和动作，通常不持久化。 |
| `user_params.json` / ROS 启动参数 | 设备配置文件/固件启动脚本 | 采集程序启动时读取；修改文件不等于运行中的程序已更新，也不等于可用 insight_param 查询同名键。 |

`insight_param` 是可执行文件名，末尾没有 s。`insight_params`、`insight_full_params.yaml` 和 `user_params.json` 不应混为一谈。当前没有 `looper_cli params get/set` 这类通用命令。

## 产品范围

- **Insight 3/7/9 与 Ego/EgoHalo 共用入口**：Insight 3/7/9 与 Ego/EgoHalo 固件提供同名管理接口；不是所有型号、所有固件的可用保证。
- **Insight**：本表中相机、深度、ROS、insight_param 项主要指使用 insight_full 的 Insight 3/7/9/9P；中央 RGB 项还要求对应硬件。**Insight 1 是独立平台**，不能直接套用这些底层参数。
- **Ego / EgoHalo**：四目采集、四目编码、手部检测、PPS 和采集控制台配置；没有 Insight 中央 RGB/整流双目深度流程。
- **ROS 共用配置，需固件适配**：两个后端有同名配置接口，但部分 Ego 遗留接口仍调用旧的服务脚本。列出接口不代表已完成该产品的重启/应用适配，客户交付前需确认具体固件。

底层程序也可能支持某功能，但产品未交付模型、驱动或 HTTP 接口；此时不能把“有这个键”理解成“该客户设备已支持”。

### 核对范围与支持级别

本次对照了 CLI `4ae5f52`、Insight 3/7/9 的 OTA 实现（`2960d2e`）、Ego/EgoHalo 的 OTA 实现（`3435d64`），并补查 Insight 9P 的 OTA 实现（`1f06198`）和 LooperHub 参数注册代码。这是源码审阅，尚未对所有型号、所有命令逐项实机验收。

**“Insight 3/7/9 与 Ego/EgoHalo 共用入口”只表示 Insight 3/7/9 与 Ego/EgoHalo 固件提供同名接口，不表示全型号、全固件可用。** 要分开判断：CLI 是否实现命令、该设备固件是否注册 API、该型号的脚本/驱动/模型是否真正适配。

| API 入口 | Insight 3/7/9 | Ego/EgoHalo | Insight 9P | 说明 |
| --- | --- | --- | --- | --- |
| `/api/version`、`/api/ip-config`、`/api/system-info`、`/api/time-sync-setting` | 有 | 有 | 有 | 共用入口；字段、应用脚本和交付版本仍可能不同。 |
| `/api/dds-type`、`/api/ros-domain-id`、`/api/camera-config`、`/api/sensor-pose-cov` | 有 | 有 | 有 | 有接口不等于 Ego 采集服务的应用/重启已经适配。 |
| `/api/insight-start`、`/api/insight-stop` | 有 | 有旧实现 | 有 | Ego 的同名旧接口不能直接当作四目采集控制能力。 |
| `/api/insight-pause`、`/api/cli-insight-pause` | 无 | 无 | 无 | CLI 保留旧固件兼容命令；当前核对的设备后端没有对应入口。 |
| `/api/camera-fps` | 无 | 有旧实现 | 无 | 当前 CLI stereo show/set 依赖此旧接口；不能列作当前 Insight 3/7/9、Insight 9P 已可用的双目配置。 |
| `/api/stereo-config`、`/api/stereo-format`、`/api/camera-format` | 有 | 有 | 有 | 实际相机类型仍受产品限制；Ego 有路由也不等于有中央 RGB。 |
| `/api/hand`、`/api/quad-video-format` | 无 | 有 | 无 | 当前 Ego 专用 HTTP 接入。 |
| `/api/external-sync-setting` | 有 | 无 | 无 | Insight 3/7/9 已实现，不代表 Insight 9P 或 Ego/EgoHalo 同样开放。 |
| `/api/device-mode` | 无 | 无 | 有 | Insight 9P 的工作模式控制。 |

这张表核对的是接口注册和相关实现，不是出厂型号验收表；型号支持应结合实际交付固件确认。

## 快速开始与版本确认

电脑需要 Python 3.10 或更新版本。整个仓库/下载包都要更新，入口 looper_cli.py 只负责加载 looper_cli/ 目录。

```bash
git clone https://github.com/LooperRobotics/looper_cli.git
cd looper_cli
python3 looper_cli.py --help
python3 looper_cli.py --version
python3 looper_cli.py --device-base-url http://169.254.10.1 current
python3 looper_cli.py --device-base-url http://169.254.10.1 device versions
```

已有 CLI 仓库工作区使用 `git switch main`、`git pull --ff-only origin main` 更新；这里的 main 仅指共用 CLI 代码分支。设备内嵌下载的 CLI 由固件打包时固定，可能比 CLI 仓库最新代码旧：

```bash
curl -fL http://169.254.10.1/api/looper-cli/download -o looper_cli.tar.gz
tar -xzf looper_cli.tar.gz
python3 looper_cli/looper_cli.py --help
```

`--version` 是电脑 CLI 版本；`current` 中 Current Version 来自 OTA 后端 `/api/version`；`device versions` 的 softwareVersion / firewareVersion 是产品软件/固件版本。它们不是同一版本体系，升级电脑 CLI 不会替换设备后端、采集程序或模型。

### 地址与帮助

全局选项放在子命令之前。推荐用每一层的 `--help`；当前 `help ...` 入口有固定词表，并不覆盖所有新路径。

```bash
python3 looper_cli.py camera stereo set --help
python3 looper_cli.py model-setting set --help
python3 looper_cli.py --device-base-url http://169.254.10.1 hand show --json
```

默认候选为 http://192.168.137.100、http://looperrobotics.net、http://169.254.10.1、http://looper.local。**当前大多数命令会并发探测候选，使用最先成功返回的设备；显式地址也只是候选之一。** `hand` 单独实现了显式地址固定。多设备场景执行写操作前，要核对输出的 Resolved device endpoint / Device Endpoint；不要认为所有命令都已硬绑定地址。

## 已实现的 CLI 命令与参数

| 选项 | 含义 |
| --- | --- |
| `--help` / `-h` | 本层命令帮助，任意层级可使用。 |
| `--version` | 只输出 CLI 工具版本；放在命令前。 |
| `--device-base-url` | 目标 HTTP 地址，如 http://169.254.10.1；见探测限制。 |
| `--pb-base-url` | OTA 发布服务，默认 https://looper-robotics.com/pb。 |
| `--per-page` | OTA 版本记录数量，默认 50；不代表拉取全部分页。 |
| `-y` / `--yes` | 仅支持该选项的写命令可用，用于跳过该次确认。 |
| `--json` | 仅表中标明的查询/写入命令支持；不是全局参数。 |
| `--watch-seconds` | OTA 默认 600 秒，恢复默认 6000 秒。 |
| `--samples` / `--interval-ms` | 只用于 time sync，默认 20 次 / 30 毫秒。 |

**下面是当前 CLI 已实现的清单。** 后文的设备端参数和待接入接口不计入此清单。下表省略统一前缀 `python3 looper_cli.py`。`--json`、`-y` 只能放在支持它们的具体子命令后。

### 已实现设备参数对照（交接主表）

交接清单只统计当前电脑端 looper_cli 已有的查询/设置入口；参数名使用设备接口字段，命令栏给出客户实际使用方式。所有命令都省略 python3 looper_cli.py 前缀；可选 -y 和全局选项见上表。

**加计、陀螺的四个 imu.* 标定参数目前没有电脑 CLI 查询命令，不计入已实现清单。** 设备端 insight_param 能查到它们，不等于 looper_cli 已接入；它们属于后续补充功能。

| 参数/状态字段 | 已实现查询 | 已实现设置 | 适用与限制 |
| --- | --- | --- | --- |
| 设备版本：`version`、`softwareVersion`、`firewareVersion` | `current` / `device current` / `device versions` | 只读 | Insight 3/7/9 与 Ego/EgoHalo 共用版本入口；不同版本号含义见前文。 |
| 网络：`masterIp`、`slaveIp` | `network show` | `network set --segment N`（N 为 10–250），或 `--master-ip IP --slave-ip IP` | Insight 3/7/9 与 Ego/EgoHalo 共用旧地址字段；没有 9P 的 interface/完整以太网配置参数。 |
| DDS：`ddsType` | `dds show` | `dds set cyclonedds` / `dds set fastrtps` | ROS 配置；Ego 应用/重启仍需固件适配。 |
| NTP：`enabled`、`synced` | `time status`，支持 `--json` | `time enable` / `time disable`；synced 只读 | 共用时间设置入口；没有设置 NTP 服务器的 CLI 参数。 |
| 标定模式：`calibrationMode`，写入动作 `action` | `calibration status` | `calibration enable` / `calibration disable` | 运行 insight_full 且有对应标定接口的固件；设备端运行值是 calib_mode。 |
| ROS 域：`rosDomainId` | `ros domain-id show`，支持 `--json` | `ros domain-id set --ros-domain-id ID` | ROS 配置；按固件应用。 |
| ROS 命名：`nodeName`、`cameraNamespace`、`cameraName` | `ros topic show`，支持 `--json` | `ros topic set --node-name NODE --camera-namespace NS --camera-name CAMERA` | 三个设置项须同时提供；实际话题命名与产品布局有关。 |
| 姿态协方差：`publish_pose_cov` | `sensor pose-cov show`，支持 `--json` | `sensor pose-cov enable` / `sensor pose-cov disable` | ROS VIO 配置；通常重启后应用，Ego 重启路径需适配。 |
| 双目帧率：`fps` | `camera stereo show`，支持 `--json` | `camera stereo set --option FPS` 或 `--fps FPS`；FPS 为 20/30/40/50 之一 | 命令已实现，但依赖旧 /api/camera-fps；当前 Insight 3/7/9、Insight 9P 不提供该路由。 |
| 中央相机格式：`format` | `camera central-camera show`，支持 `--json`；`camera central-camera list` 查选项 | `camera central-camera set --option OPTION` | 有中央 RGB 的 Insight，OPTION 使用设备返回的完整字符串。 |
| 深度流：`enabled` / `perception_engine` | `deep-flow show`，支持 `--json` | `deep-flow enable` / `deep-flow disable` | 支持深度估计的 Insight；可用 `deep-flow set both` 同时打开深度和检测。 |
| 目标检测：`enabled`、`labelName` | `model-setting show`，支持 `--json` | `model-setting set --enable` 或 `model-setting set --disable`；标签用 `--label-name LABEL`，可单独设置 | 支持目标检测的 Insight；enable/disable 互斥，标签可单独设置。 |
| 检测模型读数：`currentModel`、`detectionModelFile` | `model-setting show`；完整字段用 `--json` | 文件选择没有 CLI 设置参数 | 是否返回 detectionModelFile 取决于后端版本；不能与手部模型混用。 |
| 手部检测：`enable_hand` | `hand show`，支持 `--json` | `hand enable` / `hand disable` | 当前按 Ego 接入；只设置总开关，不包含手部阈值、目标数或相机选择。 |

设备时间、系统信息、监控、日志、OTA、服务开停、上传/恢复等动作列在下面的完整命令索引中；不把这些动作与可写配置参数混为一个数量。表中“命令已实现”也不等于目标型号/固件已适配。

### 已实现命令索引

| 现有命令 | 适用产品 | 参数 | 作用、生效与限制 |
| --- | --- | --- | --- |
| `current` / `device current` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | 无 | 设备地址、OTA 后端版本和产品版本；需要版本接口。 |
| `device versions` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | 无 | 读取 `softwareVersion` / `firewareVersion`，不等于 CLI 版本。 |
| `system info` / `monitor status` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--json` | 查询系统信息、CPU、内存等；监控不等于采集已就绪。 |
| `ota list` / `list` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | 全局 `--per-page`、`--pb-base-url` | 按设备产品筛选发布记录；需要设备可达和电脑联网。 |
| `ota upgrade` / `upgrade` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--version` 或 `--latest` 二选一；`--watch-seconds`、`-y` | 安装匹配产品的升级包；可能重启或中断连接。 |
| `network show` / `network set` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--segment`（10–250），或同时指定 `--master-ip` / `--slave-ip`；`-y` | 修改 USB 网络后地址会变化；CLI 没有 9P 以太网接口选择参数。 |
| `time show` / `time status` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--json` | 分别查询系统时钟 / NTP 同步设置；需要相应固件接口。 |
| `time enable` / `time disable` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `-y` | 保存 NTP 开关并按固件脚本应用；不是相机外触发或 PPS。 |
| `time sync` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--samples`、`--interval-ms`、`-y` | 根据电脑时间执行一次校时；不是配置 NTP 服务器或开启周期同步。 |
| `system reboot` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `-y` | 重启整机。 |
| `system recovery shallow` / `system recovery deep` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--watch-seconds`、`-y` | shallow 恢复当前版本初始软件；deep 清理软件，需重新安装；使用产品配套恢复包。 |
| `logs fetch` | Insight 3/7/9 与 Ego/EgoHalo 共用入口 | `--output`、`--endpoint` | 优先下载日志；无可用日志接口时只生成诊断快照，不能当作完整设备日志。 |
| `dds show` / `dds set` | ROS 共用配置，需固件适配 | `cyclonedds` / `fastrtps`；写入可用 `-y` | Insight ROS 固件为主要入口；Ego 同名接口仍依赖旧服务脚本，不能据接口存在承诺已完整适配。 |
| `ros domain-id show` / `ros domain-id set` | ROS 共用配置，需固件适配 | 查询 `--json`；设置 `--ros-domain-id`、`-y` | 保存 ROS_DOMAIN_ID；服务应用方式依赖固件，非 Insight 1 通用能力。 |
| `ros topic show` / `ros topic set` | ROS 共用配置，需固件适配 | 查询 `--json`；设置同时提供 `--node-name`、`--camera-namespace`、`--camera-name`；`-y` | 修改节点/话题命名配置；Ego 四目话题还受板级布局影响，保存后需核对实际话题。 |
| `calibration status` / `calibration enable` / `calibration disable` | 带 insight_full 的共用底层入口 | 写入可用 `-y`；status 不支持 `--json` | HTTP 模式开关由运行时接口执行；真实值可再用设备端 `insight_param calib_mode` 查询。 |
| `calibration upload` / `calibration restore` | 带相应标定文件接口的固件 | upload：文件路径、`--endpoint`；restore：`-y` | 上传产品配套标定文件，或恢复 `.bak` 备份；不是生成标定结果。 |
| `sensor pose-cov show` / `sensor pose-cov enable` / `sensor pose-cov disable` | ROS 共用配置，需固件适配 | 查询 `--json`；写入 `-y` | 读写 `publish_pose_cov`；通常需重启采集。Ego 遗留重启路径须先验证。 |
| `insight start` / `insight stop` / `insight pause` | Insight 服务控制 | 无 | 依赖 Insight 服务脚本；pause 仅为旧固件兼容入口，本次核对的 Insight 3/7/9、Insight 9P、Ego/EgoHalo 后端均未注册该接口。不要用来替代 Ego 采集脚本。 |
| `camera stereo list` / `camera stereo show` / `camera stereo set` | 旧双目 FPS 接口兼容命令 | show：`--json`；set：`--option` 或兼容参数 `--fps`；`-y` | 当前只接受 20/30/40/50 fps，调用 `/api/camera-fps`；不设置 HDR、分辨率或输出编码。当前 Insight 3/7/9、Insight 9P 未注册这个旧 API，命令存在不等于目标固件可调用。 |
| `camera central-camera list` / `camera central-camera show` / `camera central-camera set` | 有中央 RGB 的 Insight | show：`--json`；set：`--option`、`-y` | 选项来自设备；使用原样返回的字符串。Insight 3 和 Ego 无此中央 RGB 流程。 |
| `deep-flow show` / `deep-flow enable` / `deep-flow disable` | 支持深度估计的 Insight | 查询 `--json`；写入 `-y` | 设置深度开关 并重启采集；Ego 四目会强制使用 none。 |
| `model-setting show` / `model-setting set` | 支持目标检测的 Insight | show：`--json`；set：`--enable` / `--disable`、`--label-name`、`--json`、`-y` | 目标检测模型开关及标签；没有 CLI 模型文件路径参数，也不控制手部模型。 |
| `hand show` / `hand enable` / `hand disable` | Ego / EgoHalo | show：`--json`；写入 `-y` | 只读写 `enable_hand`；写入重启采集，录制中拒绝。需手部程序、模型及对应 OTA 接口。 |

### 保留的兼容别名

推荐手册和脚本使用右侧的分组命令；左侧是同一功能的旧入口，不是另一项能力。

| 兼容入口 | 推荐入口 |
| --- | --- |
| `device current` | `current` |
| `list` / `upgrade` | `ota list` / `ota upgrade` |
| `looper reboot` / `looper control reboot` | `system reboot` |
| `looper control insight-start` / `looper control insight-pause` / `looper control insight-stop` | `insight start` / `insight pause` / `insight stop` |
| `restore shallow` / `restore deep` / `recovery shallow` / `recovery deep` | `system recovery shallow` / `system recovery deep` |

### Insight 相机与算法

```bash
curl -fsS http://169.254.10.1/api/stereo-config
python3 looper_cli.py camera central-camera list
python3 looper_cli.py deep-flow set both -y
python3 looper_cli.py deep-flow show --json
python3 looper_cli.py model-setting show --json
```

`camera stereo list` 目前是 CLI 内置的四个固定选项，不会查询设备硬件能力。返回 40/50fps 不代表该传感器、驱动或模式已经支持。当前没有 `camera fps` 子命令；`camera stereo show/set` 仅在目标固件提供旧 /api/camera-fps 时可用。当前 Insight 3/7/9、Insight 9P 的完整双目配置应查询 stereo-config / stereo-format 或使用 Web 相机页。

### Ego 手部与采集

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 hand show --json
python3 looper_cli.py --device-base-url http://169.254.10.1 hand enable
```

先停止录制，再修改手部开关。`hand show` 读取已保存的 enable_hand，不代表模型已加载或已经检测到手。该功能需要对应后端、手部管线和 palm/hand 模型；手部相机与阈值目前没有 CLI 设置选项。Ego 日常录制使用采集控制台，不使用下面的标定 rec_start/rec_stop。

## 附录 A：设备端 insight_param（不计入电脑 CLI 已实现清单）

在设备终端执行；insight_full 必须运行并已启动 ParamManager。下面列的是当前源码注册项，**以设备 status 实际返回为准**。

```bash
/userdata/install/lib/insight_full/insight_param status
/userdata/install/lib/insight_full/insight_param calib_mode
/userdata/install/lib/insight_full/insight_param imu.accelerometer_noise_density
```

| 键或动作 | 类型/读写 | 适用范围 | 生效与 CLI 接入状态 |
| --- | --- | --- | --- |
| `status` | 查询 | 带 insight_full 的固件 | 列出当前真正注册的 params/actions；不是 user_params.json 的完整清单。 |
| `calib_mode` | bool，可读写 | 共用底层标定接口 | 实时切换；当前进程内生效，不代表写入启动文件。CLI 已有 calibration 命令。 |
| `fps_switch` | int，可读写；1/2/3/4/5 对应 20/30/40/50/60 fps | 有灰度 FPS 切换器的 Insight | 异步请求，不持久化；20/30 为当前可靠切换档位，其他档位仍有驱动限制。Ego 四目不适用。 |
| `imu.accelerometer_noise_density` | double，按只读使用 | 带 IMU 标定的采集固件 | 加速度噪声密度，来自 IMU 标定文件。 |
| `imu.accelerometer_random_walk` | double，按只读使用 | 带 IMU 标定的采集固件 | 加速度随机游走。 |
| `imu.gyroscope_noise_density` | double，按只读使用 | 带 IMU 标定的采集固件 | 陀螺仪噪声密度。 |
| `imu.gyroscope_random_walk` | double，按只读使用 | 带 IMU 标定的采集固件 | 陀螺仪随机游走。 |
| `cam_snap` | 动作 | 注册了该动作的标定固件 | 请求一次标定相机快照，目录 /userdata/calibr-data/。 |
| `rec_start` / `rec_stop` | 动作 | 注册了该动作的标定固件 | 开始/停止标定用 IMU+相机采集；不是 Ego Dashboard 的日常 MCAP 录制。 |

四个 imu.* 值来自 `/app/calibration/imu.json` 等固件指定的 IMU 标定文件，没有实际调参回调；应作为只读标定读数使用。部分 socket 实现即使接受写入并返回 OK，也只改变缓存值，不说明标定文件、VIO 或硬件已更新。它们在 ROS 参数镜像中是只读的。

fps_switch 查询初始值可能为 0，表示尚未提交切换档位，不是相机运行在 0fps；提交后也要核对实际输出。它不同于持久化设置后重启的 `camera stereo set --fps`。

当前源码默认 socket 为 `/app/insight_full_param.sock`；旧固件可能不同。可通过环境变量匹配设备实际配置：

```bash
INSIGHT_PARAM_SOCK=/app/insight_full_param.sock /userdata/install/lib/insight_full/insight_param status
```

`connect(...): No such file or directory` 时先确认采集进程和 socket 配置；不要自行创建空 socket 文件。动作响应表示请求已触发，不保证快照/录制文件已经完整写入。

## 附录 B：启动配置 user_params.json（不计入 CLI 已实现参数）

常见安装路径是 `/userdata/install/share/insight_full/config/user_params.json`。先只读核对：

```bash
cat /userdata/install/share/insight_full/config/user_params.json
```

以下为程序实际读取的配置。除已有 HTTP/CLI 自动应用的项目外，通常需要修改启动配置后重启采集；不能直接执行 `insight_param <同名键>` 或假定 `ros2 param set` 能热更新。表中未注明 CLI 入口的项目，目前应通过产品配套配置流程处理。

| 配置键 | 类型/取值 | 适用范围 | 说明与现有入口 |
| --- | --- | --- | --- |
| `stereo_sensor_name` | 传感器注册表名称 | Insight 双目 | 选择实际驱动配置；由产品检测维护，不能任意拼接名称。 |
| `rgb_sensor_name` | 传感器注册表名称 | 有 RGB 的 Insight | 选择中央 RGB 驱动；Ego 无中央 RGB，此项不生效。 |
| `stereo_resolution` / `rgb_resolution` | `WxH` 字符串 | 对应相机的 Insight | 启动输出尺寸；驱动/板级布局限制实际值，不代表任意分辨率都支持。 |
| `stereo_publish_encoding` | 空值 / `mono8` / `nv12` / `jpeg` | Insight 双目 ROS | 空值沿用 ProductInfo；JPEG 为 ROS 双目压缩输出，UVC 不支持该 JPEG 路径。 |
| `rgb_publish_raw` / `rgb_raw_out_width` | bool / 非负整数，0 为完整宽度 | 有 RGB 的 Insight | 原始 NV12 发布及缩放宽度；不等于四目编码切换。 |
| `debug_camera_param` | bool | 支持相机参数调试输出的采集固件 | 启动时创建调试输出；不是普通图像流开关。 |
| `perception_engine` | `none` / `depth` / `detection` / `both` | Insight；Ego 固定 none | 使用 `deep-flow set <模式>`（需要支持组合模式的服务端）；Ego 的手部检测独立于此值。 |
| `detection_model_file` / `detection_class_label` | 模型路径 / 字符串 | 支持目标检测的 Insight | CLI 已接入标签；模型路径尚无命令参数，不能填写为 hand 模型。 |
| `publish_pose_cov` | bool | ROS VIO 共用 | CLI 对应 sensor pose-cov；查询配置与运行中消息是否携带协方差需分别确认。 |
| `image_mask_bottom_ratio` | `0..0.999` | 共用 VIO | 底部遮罩比例，0 关闭；启动时写入 VIO 运行配置。 |
| `image_mask_circle_radius_ratio` | `0..2` | 共用 VIO | 圆形遮罩半径比例，0 关闭；部分 Ego 启动脚本会强制写为 0.95。 |
| `imu_acc_filter` | `normal` / `osr2` / `osr4` | 使用 BMI088 的共用采集固件 | 加速度低通档位；不是四个 imu.* 标定噪声读数。 |
| `enable_hand` | bool | Ego；已交付 RGB 手部管线的 Insight | 当前 hand HTTP 命令仅按 Ego 接入；Insight 底层支持不代表该产品 CLI 已交付同名接口。 |
| `hand_score_threshold` / `hand_nms_iou` | `0..1` | 已启用手部管线 | 手部置信度 / 重叠候选去重；CLI 尚无设置参数。 |
| `hand_frame_skip` | 整数 ≥ 1 | 已启用手部管线 | 每 N 帧处理一次；Ego 手部 VSE 通道也按该节奏抽帧。 |
| `hand_max_targets` | 整数 ≥ 1 | 已启用手部管线 | 最多处理的手部目标数。 |
| `hand_palm_redetect_interval` | 整数 ≥ 0 | 已启用手部管线 | 手掌重新检测间隔；0/1 表示每帧重新检测。 |
| `quad_hand_camera` | `stereo/left`、`stereo/right`、`left`、`right` 或空字符串 | Ego | 选择手部检测鱼眼相机；空值关闭该输入，不能用它选择 Insight RGB 相机。 |
| `quad_jpeg_quality` | 整数 `1..100` | Ego | 四目 MJPEG 质量；启动脚本和模板可能提供不同默认值。 |
| `quad_video_format` | `h264` / `h265` / `mjpeg` | Ego | 当前四目编码；有 Web/API 入口，looper_cli 尚无对应命令。 |
| `quad_video_bitrate_kbps` | 整数 `100..100000` | Ego H.264/H.265 | 编码码率，单位 kbps。 |
| `quad_video_gop` | 整数 `1..600` | Ego H.264/H.265 | 关键帧间隔。 |
| `quad_video_explicit_header` | bool | Ego H.264/H.265 | 编码头输出配置。 |
| `quad_h264_profile` | `baseline` / `main` / `high` | Ego H.264 | H.264 profile；不是 H.265 profile。 |
| `enable_pps` / `pps_pulse_us` | bool / `0` 或 `1..400000` 微秒 | Ego | PPS 输出及高电平宽度；0 沿用驱动默认值，不等于 NTP。 |
| `enable_ext_trigger` / `ext_trigger_fps` | bool / 底层 `0..30`；HTTP 开启要求 `2..30` | 支持外触发的 Insight | 外部信号触发；0 沿用配置帧率，接口设置须满足更严格校验。 |
| `ext_trigger_gpio` | 板级 GPIO 编号，允许 -1 | 支持外触发的 Insight | 板级适配参数，按配套硬件说明设置。 |

模板值、编译回退值和设备启动脚本可能不同；以设备安装文件和实际输出为准。`comment` 只是备注。产品检测可能覆盖传感器配置；部分 Ego 启动脚本会覆盖圆形遮罩，因此手工改文件不保证下一次启动保留。

### 旧四目配置：迁移项与已退役项

- `quad_h264_enabled`、`quad_h264_only` 是旧格式开关，新配置使用 `quad_video_format`；旧双路输出组合已退役。
- `quad_h264_bitrate_kbps`、`quad_h264_gop`、`quad_h264_explicit_header` 仅为旧别名，优先使用对应 quad_video_* 字段。
- `quad_h264_record`、`quad_h264_webrtc` 启用，或 `quad_h264_rtp_host` 非空，会被当前程序拒绝；使用 Dashboard 的录制/预览流程。
- `quad_h264_record_dir`、`quad_h264_segment_seconds`、`quad_h264_min_free_mb`、`quad_h264_rtp_port_base`、`quad_h264_webrtc_host`、`quad_h264_whep_port`、`quad_h264_webrtc_idle_timeout_s` 属于旧输出配置，不作为当前可调功能。

### ROS 启动参数及其他配置文件

只适用于带 TROS/ROS 参数接口的采集固件；先加载设备配套环境，再用 `ros2 node list` 确认节点，`ros2 param list <节点>` / `ros2 param get <节点> <参数>` 查询。这里的占位符应替换为实际名称。ROS 查询到一个参数不等于存在运行时应用回调，也不等于 user_params.json 接受同名键。

| 参数/配置名 | 当前状态 |
| --- | --- |
| `detection_score_threshold` / `detection_frame_skip` / `detection_max_targets` | 支持目标检测的 Insight；ROS 启动参数，CLI 未接入。frame_skip / max_targets 至少为 1。 |
| `stereo_calibration_file` / `rgb_calibration_file` / `imu_config_file` / `imu_intrinsics_file` | 相机/IMU 标定与驱动文件路径；ROS 启动加载，当前没有通用文件路径设置命令。 |
| `stereonet_model_file` / `rgb_tuning_file` / `stereo_tuning_file` / `param_manager_socket` | ROS 启动配置与查询；socket 路径与 insight_param 的 INSIGHT_PARAM_SOCK 要一致。 |
| `vio_calibration_file` / `vio_config_file` / `palm_model_file` / `hand_model_file` / `imu_library_path_template` | ROS 层有声明，可查询；当前启动读取链路并非全部回接到运行配置，列为接入核对项，不承诺设置后生效。 |
| `direct_recording_socket` | Ego ROS 本地 MCAP 控制 socket 的启动参数，不是客户用来直接发送标定 rec_start 的接口。 |
| `has_rgb` / `uvc.input_source` | 硬件/历史查询项；不能靠改值给无 RGB 的产品增加相机或把 ROS 程序切成 UVC 交付。 |
| `node_name` / `camera_namespace` / `camera_name` | 话题命名配置位于 /app/insight_full_params.yaml；CLI ros topic 接口是否应用到当前产品需验证。 |

`stereo_jpeg_quality`（90）和 JPEG 模式的 `vio_input_max_fps`（20）目前是编译配置，不是已开放的 CLI/JSON 调参项。模型、标定和驱动文件要与产品配套，不能只改路径名就认为算法已经切换。

## 附录 C：待接入 CLI 的能力

以下列入后续 CLI 接入清单，**不是已实现的命令**。优先使用现有 Web 页面；HTTP 示例只展示查询。对应 API 必须存在于设备固件中，Insight 3/7/9、Insight 9P 和 Ego/EgoHalo 的功能与固件版本需分别核对。

| 产品 | 能力 | 当前入口 | 参数与限制 |
| --- | --- | --- | --- |
| Insight | 双目分辨率、格式、HDR | `GET /api/stereo-config`；`GET/POST /api/stereo-format` | `format`、`hdr`；SC132GS HDR 需 30fps 和相应驱动。现有 stereo set 只有 FPS。 |
| Insight | 兼容模式 | `GET/POST /api/compatibility-mode` | 查询 compatibilityMode；修改按该固件的 action 协议。 |
| Insight 3/7/9 与 Ego/EgoHalo 共用入口 | OTA 产品名称查询 | `GET /api/ota/product-names` | 当前 CLI 在 OTA 筛选中内部使用，没有独立产品名称查询命令；程序标题不能替代产品查询。 |
| Insight 9P | 网卡选择与以太网配置 | `GET/POST /api/ip-config`，查询可带 `?interface=eth0` | interface 为 usb0/eth0；deviceIp、hostIp/gateway、netmask；available、scriptAvailable、liveAddresses、linkStatus 可查询。当前 CLI 没有接口选择及完整状态输出。 |
| Insight 9P | 工作模式 | `GET/POST /api/device-mode` | net / ros / uvc；以固件返回的 source、mode、running 为准，切换可能断开 USB。 |
| Insight 9P | NTP 服务器 | `GET/POST /api/time-sync-setting` | ntpServer；需要新版 time_sync.sh。time status --json 可读返回字段，修改服务器的 CLI 参数尚未接入。 |
| Insight 3/7/9 | 外部触发 | `GET/POST /api/external-sync-setting` | enable_ext_trigger、ext_trigger_fps；已在支持该接口的 Insight 3/7/9 固件中实现，不表示所有旧固件均有。 |
| Insight 检测 | 检测模型文件选择 | `GET/POST /api/model-setting` | detectionModelFile；CLI 仅有 enable/disable、label-name，show --json 可查看返回字段。 |
| Insight 深度 | 深度模型查询、上传、恢复 | `/api/stereo-model`、`/api/stereo-model/revert`；Web 模型页 | 按固件模型文件协议操作；不等于任意型号/任意模型可互换。 |
| Ego | 四目编码 | `GET/POST /api/quad-video-format`；Web Video Format | format 为 h264/h265/mjpeg；码率/GOP 等底层参数见启动表，不能假定该 HTTP 接口都接收。 |
| Ego | 风扇状态（只读） | `GET /api/fan-speed` | percent、pwm、mode；控制由固件驱动负责，当前不接受设置请求。 |
| Ego | 录制模式 | `GET/PUT /api/device/recording-mode` | rosbag / direct_mcap；按设备 supported/busy 与 Web 页面选择。 |
| Ego | 录音开关 | `GET/PUT /api/recording/audio` | 依赖 8765 采集服务；当前没有 looper_cli 录音命令。 |
| Ego | 功能按键 | `GET/PUT /api/device/function-button` | 短按、长按与动作选项以设备返回为准。 |
| Ego | 采集就绪与录制状态 | `GET http://<设备IP>:8765/api/status` | recorder、cameras、readiness、preview；当前 monitor status 不覆盖此完整状态。 |

```bash
# Insight：查询双目配置和 HDR，前提是固件提供该接口
curl -fsS http://169.254.10.1/api/stereo-config
curl -fsS http://169.254.10.1/api/stereo-format
# Ego：查询四目格式和采集就绪情况
curl -fsS http://169.254.10.1/api/quad-video-format
curl -fsS http://169.254.10.1:8765/api/status
```

设备端 `insight_param` 的完整状态、IMU 读数、fps_switch、cam_snap、rec_start/rec_stop，以及启动配置表中没有命令的有效参数，同样属于后续 CLI 接入范围；实现前不要在客户脚本中编造命令名。

## 结果判断与故障排查

| 现象 | 含义/下一步 |
| --- | --- |
| `invalid choice` | 电脑 CLI 没注册这个命令；核对完整仓库/下载包和 --help。 |
| HTTP 404 或返回 HTML | 目标固件没有该 API，或命中了错误地址；更新 CLI 本身不能补设备接口。 |
| HTTP 409 / Capture is busy | 停止录制或等待其他配置操作完成后再试。 |
| HTTP 500 且含 setting saved / settings saved | 配置可能已经保存，但应用/重启失败；先读保存值和日志，不能仅凭保存值判断运行状态。 |
| insight_param 返回 unknown command | 这个进程没有注册该键/动作；以 status 为准，检查是否混用了启动配置名。 |
| 日志快照中没有 camera.log | logs fetch 可能回退成诊断快照；使用设备终端读取真实日志。 |

Ego 重启问题可在设备终端分别查询：

```bash
tail -n 100 /var/log/ota-service.log
tail -n 100 /userdata/x5-capture/logs/camera.log
```

## 文档核对来源

- 本仓库 [命令解析](looper_cli/app.py)、[设备 HTTP 调用](looper_cli/device.py)、[版本常量](looper_cli/__init__.py)。
- LooperHub [运行时参数注册](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/node/runtime_control.cpp)、[IMU 参数来源](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/app/insight_app.cpp)。
- LooperHub [启动配置](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/app/app_config.cpp)、[四目编码配置](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/app/video_config.cpp)、[ROS 参数接线](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/node/insight_full_node.cpp)。
- Insight 3/7/9、Insight 9P、Ego/EgoHalo 对应的 OTA 接口实现；未把当前未提交的新功能当作已交付能力。
