# LooperRobotics Ego CLI

## Overview

`looper_cli.py` is the command-line utility for managing LooperRobotics Ego devices, bundled with the `zyh/egodev` branch.

It can be used for device inspection, OTA upgrades, and common maintenance tasks when the Web management page is unavailable, when scripted execution is needed, or when device operations should be repeatable.

Current capability coverage:

- Device address auto-discovery and current firmware version inspection
- Web-dashboard-aligned `softwareVersion` and `firewareVersion` inspection
- OTA release listing and OTA upgrade
- Network configuration read and update
- DDS configuration read and update
- System monitor, system info, and device time inspection
- Device time synchronization with the local machine
- Looper reboot and Insightfull start, pause, stop
- Restore-to-factory shallow and deep recovery
- Calibration mode status, switching, calibration parameter upload, and calibration backup restore
- Stereo camera configuration inspection and update
- Central camera configuration inspection and update
- Manual exposure, AE exposure limits, and ROS exposure debugging
- Sensor VIO switch inspection and toggling
- Sensor pose covariance publish inspection and update
- Deep flow (depth estimation) switch inspection and toggling
- Ego hand landmark detection (`enable_hand`) switch inspection and toggling
- Detection model setting inspection and update, aligned with the Web Model Settings page
- System log retrieval, with diagnostic snapshot fallback when the log API is unavailable

## Version Commit Mapping

Versions `1.2.3` and earlier correspond to commit: `d5efdabb2088c735a3592ab7a29e274e2e039a8c`

Versions `1.2.4` through `1.2.5` correspond to commit:`5930bb25a6d7f2902c6e89fe80f62007195a16f4`

Versions `2.0.0` through `2.1.0` correspond to commit: `ffbd22299a73dc725af33c73a3ffe6c129ad54c4`


## Repository Layout

- `looper_cli.py`: CLI entry script
- `looper_cli/`: command parsing, device operations, OTA, HTTP, output, and error handling modules
- `README.md`: English documentation
- `README_cn.md`: Chinese documentation

## Quick Start

Show top-level help:

```bash
python3 looper_cli.py --help
python3 looper_cli.py help
```

Show help for a command or subcommand:

```bash
python3 looper_cli.py help ota
python3 looper_cli.py help ota upgrade
python3 looper_cli.py help network set
python3 looper_cli.py help restore
```

Show version:

```bash
python3 looper_cli.py --version
```

## Device Address Rules

The CLI supports both legacy and current Insight network configurations.

Legacy addresses commonly seen before Insight `v1.2.2`:

- `http://192.168.137.100`
- `http://looperrobotics.net`

Current addresses commonly seen on Insight `v1.2.2` and later:

- `http://169.254.10.1`
- `http://looper.local`

If `--device-base-url` is not provided explicitly, the CLI automatically probes these known addresses and uses the first reachable device address.
When a URL is provided, the CLI uses that address and reports any connection failure.

Examples:

```bash
python3 looper_cli.py current
python3 looper_cli.py --device-base-url http://169.254.10.1 current
```

## Command Overview

Top-level shortcuts:

```bash
# View version information
python3 looper_cli.py current
# List existing OTA upgrade packages
python3 looper_cli.py list
# Upgrade to the latest released version
python3 looper_cli.py upgrade --latest
# Upgrade to a specified version
python3 looper_cli.py upgrade --version 1.2.3
```

Grouped commands:

```bash
python3 looper_cli.py ota list
python3 looper_cli.py ota upgrade --latest

# View device network information
python3 looper_cli.py network show
# Set IP addresses to segment 20 (master 169.254.20.1, slave 169.254.20.2)
python3 looper_cli.py network set --segment 20
# Explicitly set master and slave IP addresses
python3 looper_cli.py network set --master-ip 169.254.20.1 --slave-ip 169.254.20.2
# View and configure Ethernet on supported Insight 9P/9G devices
python3 looper_cli.py network show --interface eth0
python3 looper_cli.py network set --interface eth0 --device-ip 192.168.20.10 --gateway 192.168.20.1

# View the device DDS mode
python3 looper_cli.py dds show
# Set the device DDS mode to cyclonedds
python3 looper_cli.py dds set cyclonedds
# Set the device DDS mode to fastrtps
python3 looper_cli.py dds set fastrtps

# View device monitoring information, including CPU and memory usage
python3 looper_cli.py monitor status
# Display as JSON
python3 looper_cli.py monitor status --json

# Reboot the system
python3 looper_cli.py system reboot
# Shallow factory recovery: restore to the initial state of the current version
python3 looper_cli.py system recovery shallow
# Deep factory recovery: delete all software; OTA upgrade is required again
python3 looper_cli.py system recovery deep
# View device information, temperature, and runtime information
python3 looper_cli.py system info

# View device time information
python3 looper_cli.py time show
# View NTP time synchronization status
python3 looper_cli.py time status
# Enable or disable NTP time synchronization
python3 looper_cli.py time enable
python3 looper_cli.py time disable
# Set the device clock from the local host
python3 looper_cli.py time sync

# Start software
python3 looper_cli.py insight start
# Stop software
python3 looper_cli.py insight stop

# View current calibration mode status
python3 looper_cli.py calibration status
# Enable calibration mode
python3 looper_cli.py calibration enable
# Disable calibration mode
python3 looper_cli.py calibration disable
# Upload calibration file
python3 looper_cli.py calibration upload calibration.yaml
# Upload calibration file to custom endpoint (e.g., /api/upload)
python3 looper_cli.py calibration upload calibration.yaml --endpoint /api/upload
# Restore calibration files from backups
python3 looper_cli.py calibration restore

# List available stereo camera options first
python3 looper_cli.py camera stereo list
# Show the current stereo camera config
python3 looper_cli.py camera stereo show
# Set the stereo camera option using one of the listed values
python3 looper_cli.py camera stereo set --option 'mono8 544x640 30fps' -y
# Enable HDR on a supported stereo camera
python3 looper_cli.py camera stereo set --option 'mono8 544x640 30fps' --hdr on -y

# List available central camera options first
python3 looper_cli.py camera central-camera list
# Show the current central camera config
python3 looper_cli.py camera central-camera show
# Set the central camera option using one of the listed values
python3 looper_cli.py camera central-camera set --option 'mjpg 1088x1920 30fps' -y

# View the current sensor VIO switch setting
python3 looper_cli.py sensor vio show
# Enable VIO
python3 looper_cli.py sensor vio enable -y
# Disable VIO
python3 looper_cli.py sensor vio disable -y

# View current sensor pose covariance publish setting
python3 looper_cli.py sensor pose-cov show
# Enable pose covariance publishing
python3 looper_cli.py sensor pose-cov enable -y
# Disable pose covariance publishing
python3 looper_cli.py sensor pose-cov disable -y

# View current deep flow switch state
python3 looper_cli.py deep-flow show
# Enable deep flow
python3 looper_cli.py deep-flow enable -y
# Disable deep flow
python3 looper_cli.py deep-flow disable -y

# Enable depth and detection together
python3 looper_cli.py deep-flow set both -y
# Display deep flow state as JSON
python3 looper_cli.py deep-flow show --json

# Show the saved hand detection switch
python3 looper_cli.py hand show
python3 looper_cli.py hand show --json
# Enable or disable hand detection and restart the camera service
python3 looper_cli.py hand enable -y
python3 looper_cli.py hand disable -y

# Show detection model settings from the Web Model Settings API
python3 looper_cli.py model-setting show
# Enable detection mode and update the label name
python3 looper_cli.py model-setting set --enable --label-name object -y
# Disable detection mode
python3 looper_cli.py model-setting set --disable -y

# View all monitored device status information
python3 looper_cli.py logs fetch
# Write device status information to a file
python3 looper_cli.py logs fetch --output device_logs.zip

# show ros domain id
python3 looper_cli.py ros domain-id show
# set ros domain id
python3 looper_cli.py ros domain-id set --ros-domain-id 1 -y

# show ros topic name
python3 looper_cli.py ros topic show
# set ros topic name
python3 looper_cli.py ros topic set --node-name insight_full --camera-namespace camera --camera-name camera -y

```

## OTA Workflow

When OTA-related commands are executed, the CLI currently works as follows:

1. Parse and probe reachable device addresses
2. Query the current device version
3. Fetch OTA release information from `https://looper-robotics.com/pb`
4. Download the firmware and signature files for the target version
5. Upload firmware in `4 MB` chunks
6. Call the device OTA start API
7. Continuously stream device-side OTA logs through WebSocket

## Behavioral Notes

`list` and `ota list`

- Equivalent commands
- Display version, release date, file count, channel, record ID, and release notes
- Wrap long release notes for terminal readability

`upgrade` and `ota upgrade`

- Equivalent commands
- Require either `--version <x.y.z>` or `--latest`
- Support `--watch-seconds` to continue tracking device-side logs after the upgrade starts

`device versions`

- Reads the same version information source as the Web frontend
- Shows `softwareVersion` and `firewareVersion`

`network set`

- Supports `--segment <n>` and also explicit `--master-ip` plus `--slave-ip`
- For example, `--segment 20` derives `169.254.20.1` and `169.254.20.2`

`dds set`

- Currently supports `cyclonedds` and `fastrtps`

`monitor status`

- Aggregates CPU, memory, temperature, uptime, IP, and related information
- Includes the same time sync status used by the Web Time Sync page
- `--json` outputs the raw data

`model-setting show` and `model-setting set`

- Mirror the Web Model Settings page and call `/api/model-setting`
- Read the current `enabled`, `labelName`, and `currentModel` values
- Support `--enable`, `--disable`, and `--label-name` to update the device-side settings

`time status`, `time enable`, and `time disable`

- Mirror the Web Time Sync page
- Read and write `/api/time-sync-setting`
- `time status --json` outputs the raw response payload

`system recovery`, `restore`, and `recovery`

- Point to the same restore-to-factory behavior
- `shallow` restores the initial state of the current version
- `deep` deletes software and requires OTA again afterward

`insight stop`

- Sends `POST /api/insight-stop` like the Web control
- `looper control insight-stop` is an alias entry for the same action

`calibration upload`

- Uploads a `.yaml` calibration file to `/api/upload` by default
- If a firmware uses a custom upload API, specify it explicitly with `--endpoint`

`calibration restore`

- Restores backup calibration files from the device
- Looks for `.bak` files and copies them back to their original names
- Useful for recovering previous calibration settings

`camera stereo list`, `camera stereo show`, and `camera stereo set`

- Read supported codecs, output resolutions, and frame rates from `/api/stereo-config`, and read or update the selection through `/api/stereo-format`
- Pass a full format with `--option`. A frame rate with `--fps` or `--option` must match one available format
- Use `--hdr on/off` on supported Insight devices. Switching between HDR-compatible formats preserves the current setting. Selecting another format turns HDR off, as in the Web UI

`camera central-camera list`, `camera central-camera show`, and `camera central-camera set`

- Follow the same workflow as the Web central camera settings page
- First list the available central-camera options, then select one of those values for configuration
- Use `camera central-camera set --option '<value>'` to configure the device
- The selected value is applied through the device camera format endpoint and reboots the device to apply the change

#### Camera exposure

##### Connect and check supported settings

Run these commands from the folder containing `looper_cli.py`. The examples use the default USB address `http://169.254.10.1`. If your device uses a different address, use the address of its Web management page.

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure show
```

`show` lists the supported targets, saved settings and factory values. If `Stereo` is available, use the Insight commands below. If `Quad` is available, use the EgoHalo and Insight 7 Duo commands. Add `--json` for JSON output.

Write commands ask for confirmation by default. Add `-y` to skip confirmation. Changes restart the camera service and can briefly interrupt capture. If startup fails, the device attempts to restore the previous configuration and restart.

##### Factory auto-exposure limits by device

Match the device and module number (`MODULE_NUMBER` in `/app/ProductInfo`). The table lists the **factory auto-exposure (AE) ceiling in the default capture mode**. Both stereo cameras share one ceiling. The central RGB camera has a separate ceiling. A dash means the device has no central RGB camera.

| Device | Module number | Stereo pair or camera group | Default AE ceiling | Central RGB | Default RGB AE ceiling |
| --- | --- | --- | ---: | --- | ---: |
| Insight 3 | 211C | SC132GS color stereo | 3 ms | — | — |
| Insight 7 | 309A | SC132GS monochrome stereo | 1 ms | SC835HAI | 10 ms |
| Insight 7 | 311A, 1T16 | SC132GS color stereo | 3 ms | SC835HAI | 10 ms |
| Insight 9 | 308A, 308B, 308C | SC132GS monochrome stereo | 1 ms | IMX415 | 20 ms |
| Insight 9, 9P, 9G | 311B | SC132GS color stereo | 3 ms | SC835HAI | 10 ms |
| Insight 7 Duo | 2T30 | SC235HGS direct capture pair (`quad`) | 3 ms | — | — |
| EgoHalo, EgoHalo H1 | 2T30 | SC235HGS four cameras (`quad`) | 3 ms | — | — |
| EgoHalo H1 | 2T36 | OG02D10 four cameras (`quad`) | 10 ms | — | — |

**Notes**

- In auto-exposure (AE) mode, the camera adjusts the exposure time as lighting changes.
- When `ae_max_ms` is `0`, the camera uses the factory AE limit for the current mode. `max_exposure_ms` is the highest value you can set.
- With stereo HDR enabled, the default AE limit is 3 ms.

##### Central RGB exposure limits by output format

Find your central RGB sensor in the device table above. Run `camera central-camera show` to check the current format or `camera central-camera list` to see available formats. Each cell shows the **default AE limit / maximum you can set** in milliseconds for the output format selected in the Web interface or CLI. A dash means the format is unavailable on that sensor.

| RGB output format | SC835HAI (default / max) | IMX415 (default / max) |
| --- | ---: | ---: |
| `mjpg 1088x1920 30fps` | 10 / 33 | 20 / 33 |
| `mjpg 1920x1080 30fps` | 15 / 33 | 30 / 30 |
| `mjpg 1280x720 30fps` | 15 / 33 | 30 / 30 |
| `mjpg 640x480 30fps` | 15 / 33 | 20 / 33 |
| `nv12 720x1200 20fps` | — | 20 / 33 |
| `nv12 544x960 20fps` | — | 20 / 33 |
| `nv12 544x960 30fps` | — | 20 / 33 |

##### Insight stereo and central RGB

Use `stereo` for both eyes on Insight. On a device with a central RGB camera, use `central-camera` to configure that camera separately. Run the commands you need.

Run `camera exposure show` to check the maximum for the current capture mode (`max_exposure_ms` in JSON). For central RGB, see the output format table above. The following limits apply to stereo cameras. Only the maximum is rounded down to a whole millisecond. You can still enter fractional values within the limit.

| Camera capture mode | Maximum manual exposure or AE ceiling |
| --- | --- |
| SC132GS stereo (1088×1280, linear, 1 lane, 20/30 fps) | 30 ms |
| SC132GS stereo (1088×1280, linear, 1 lane, 40 fps) | 24 ms |
| SC132GS stereo (1088×1280, linear, 1 lane, 50 fps) | 19 ms |
| SC132GS stereo (1088×1280, linear, 1 lane, 60 fps) | 16 ms |
| SC132GS stereo (1088×1280, linear, 2 lanes, 20/30/60 fps) | 15 ms |
| SC132GS stereo (1088×1280, HDR, 2 lanes, 30 fps) | 11 ms |

For example, the 50 fps, 1-lane mode accepts 18.95 ms and 19 ms. The CLI rejects 19.01 ms before sending a write. Direct API writes above the limit return HTTP 400 without saving changes or restarting the camera. For other capture profiles with a known frame rate, the fallback limit is the largest whole millisecond strictly below one frame period. If the device omits the maximum (including older Web services), the CLI blocks positive exposure and AE ceiling values. Reset remains available.

When you change the stereo or central camera format or toggle HDR, the device checks only the active setting against the new limit. In manual mode it checks the exposure time. In auto mode it checks the AE ceiling. If the change is rejected, lower the active value first. Manual mode preserves the saved AE ceiling. If `--auto` rejects that ceiling in the new mode, use `--ae-max-ms` with a valid value or `--ae-max-ms 0` for factory AE tuning.

```bash
# Set Insight stereo manual exposure
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set stereo --manual-ms 3

# Set the Insight stereo AE ceiling
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set stereo --ae-max-ms 3

# Configure the Insight central RGB camera separately
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set central-camera --manual-ms 3
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set central-camera --ae-max-ms 3

# Return stereo cameras to auto exposure with their saved ceiling
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set stereo --auto

# Restore factory exposure settings for the selected camera
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure reset stereo
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure reset central-camera
```

`--ae-max-ms 0` selects factory AE tuning. `reset` restores both exposure settings for the selected camera.

##### EgoHalo four cameras and Insight 7 Duo

For the current 30 fps capture modes, SC235HGS allows up to 33 ms and OG02D10 allows up to 32 ms. These limits apply to manual exposure and, where supported, the AE ceiling.

`show` displays `Quad` for the four EgoHalo cameras and for the two direct-capture cameras on Insight 7 Duo. Use lowercase `quad` in commands. Cameras in the group share one exposure time and analog gain.

```bash
# Set shared manual exposure and analog gain
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set quad --manual-ms 3 --analog-gain 1

# Set a 5 ms AE ceiling on supported EgoHalo firmware
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set quad --ae-max-ms 5

# Return to auto exposure
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure set quad --auto

# Restore factory exposure settings
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure reset quad
```

`--analog-gain` takes a multiplier and can be saved by itself. It applies in manual mode. On EgoHalo firmware with an AE ceiling, `--auto` keeps the saved ceiling and `--ae-max-ms 0` selects factory AE tuning. Changes are blocked while recording.

##### View live exposure on either device

With the device in ROS mode and using the default Fast DDS setting, run the following command. Once the device Web service has been updated to a version with live exposure support, the CLI displays measurements directly from the device without requiring ROS on your computer.

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure debug enable
```

The terminal uses the same layout as `ros2 topic echo`. Under `manual_attr`, `exp_time` is in seconds (0.003 s = 3 ms), and `again` and `dgain` are the analog and digital gain. Older device Web services may return only these measurements and the camera index. Indices `0`, `1`, and `2` identify the stereo left, stereo right, and central RGB cameras. Indices `3` and `4` identify EgoHalo's side cameras. Press Ctrl+C to stop viewing. Run the following command to turn off reporting on the device.

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 camera exposure debug disable
```

`deep-flow show`, `deep-flow enable`, `deep-flow disable`, and `deep-flow set`

- Mirror the deep flow switch on the Web Looper Control page
- `show` reports the current state; `--json` outputs the raw response payload
- `enable` and `disable` write `/api/deep-flow` and restart the camera service to apply the change
- On supported firmware, `set <mode>` selects `none`, `depth`, `detection`, or `both` and verifies the saved mode

`hand show`, `hand enable`, and `hand disable`

- Requires an updated device backend providing `/api/hand` and this CLI version
- Reads or writes the `enable_hand` switch
- Keeps the existing `quad_hand_camera`, thresholds, and other settings; hand detection is independent of `perception_engine`
- Restarts the Ego capture service after saving
- Reuses Ego recording occupancy checks and the camera configuration lock; recording and concurrent video format changes return a busy error
- `show` reports the saved configuration, rather than model readiness or detected hands
- EgoHalo requires firmware containing LooperHub `98fc74f` (PR #313) and its hand models
- Omitting `-y` prompts for confirmation. Restart failures report that the setting was saved but could not be applied
- An explicit `--device-base-url` targets only that device; place it before `hand`:

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 hand enable -y
```

`logs fetch`

- Attempts known log download APIs first
- Falls back to a diagnostic snapshot if the device has no available log archive API
- Supports `--output` to specify the save path

## Additional Web Device Commands

Use `--device-base-url` to select the device. Availability depends on the device's product, firmware, and declared capabilities.

| Feature | Commands |
| --- | --- |
| Insight 9P/9G network interfaces | `network show --interface eth0` shows saved settings, live addresses, and link state |
| Insight 9P/9G device mode | `device mode show`, then `device mode set ros` to select a mode reported by the device |
| Insight 9P/9G NTP server | `time ntp-server show`, `time ntp-server set 192.168.1.10`, or `time ntp-server set --automatic` |
| Sleep/wakeup status | `insight status` reports whether the capture service is running |
| RealSense compatibility | `compatibility show`, `compatibility enable`, and `compatibility disable` |
| Detection model file | `model-setting write ./model.bin` uploads a local model file |
| EgoHalo quad encoding | `camera quad show` and `camera quad set h265` distinguish the configured format from active output |
| EgoHalo fan speed | `fan show` reads the speed percentage and control mode |

EgoHalo recordings use the same Looper account authorization and device pairing as Web Data Upload. Follow the browser authorization prompt for each command, using an account with Data Upload permission. Add `--prompt-pair-code` if the device requires a pairing code.

```bash
python3 looper_cli.py --device-base-url "$DEVICE_URL" recordings list
python3 looper_cli.py --device-base-url "$DEVICE_URL" recordings download RECORDING_ID FILE_NAME --output ./FILE_NAME
python3 looper_cli.py --device-base-url "$DEVICE_URL" recordings upload RECORDING_ID
```

Use the recording ID and file name from the list. Downloads verify each part and reject an existing output file. Uploads send the selected recording to the cloud configured for Web Data Upload and follow its plan to skip parts already uploaded.

## API Coverage

The current CLI covers these confirmed device-local APIs:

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
- `/api/upload` (multipart form file upload with backup support)
- `/api/restore` (restore backup files)
- `/api/stereo-config` (GET supported stereo camera formats)
- `/api/stereo-format` (GET/POST stereo format and Insight HDR)
- `/api/camera-format` (GET/POST central camera configuration)
- `/api/camera-format-options` (GET available central camera options)
- `/api/camera-exposure` (GET/POST manual exposure, AE limits and ROS exposure debug settings)
- `/api/camera-exposure/stream` (GET live exposure and gain)
- `/api/write-model` (POST a detection model file)
- `/api/quad-video-format` (GET/POST EgoHalo quad encoding)
- `/api/fan-speed` (GET EgoHalo fan speed)
- `/api/export/v1/` (EgoHalo recording export protocol)
- `/api/deep-flow` (GET/POST deep flow switch configuration)
- `/api/hand` (GET/POST `enable_hand` hand landmark detection switch)
- `/api/sensor-vio` (GET/POST `enable_vio` VIO switch configuration)

## Troubleshooting

- First confirm that the current host can access the device network
- Run `python3 looper_cli.py current` to confirm which address auto-discovery selected
- Use `--device-base-url` to explicitly specify the device address when auto-discovery is not suitable
- Confirm that the device is not currently occupied by another OTA task
- Keep power and network stable during OTA upload and installation

## Download CLI Through Device API

The backend provides a CLI download API. You can pull the full CLI package directly from the device:

```bash
curl -L http://<device-host>/api/looper-cli/download -o looper_cli.tar.gz
tar -xzf looper_cli.tar.gz
python3 looper_cli/looper_cli.py --help
```

To inspect download information first:

```bash
curl http://<device-host>/api/looper-cli
```
