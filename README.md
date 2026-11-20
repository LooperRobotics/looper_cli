# LooperRobotics CLI User Guide (Ego / Insight)

One CLI repository serves Ego and Insight. This guide separates host commands, device runtime parameters and startup configuration. Audited **2026-11-17**, against the CLI implementation at `4ae5f52`; firmware may bundle an older pinned commit. A version number alone does not identify the complete command set.

The executable may still display “Ego CLI” or the older “Insight Series CLI”. Those labels are not product detection or a capability guarantee. [中文指南](README_cn.md).

## Choose the correct interface

| Interface | Where it runs | Purpose and application |
| --- | --- | --- |
| `python3 looper_cli.py ...` | Host computer | Device HTTP management; the backend persists settings and applies/restarts where implemented. |
| `/userdata/install/lib/insight_full/insight_param ...` | Device SSH/serial shell | Unix-socket access to the running insight_full process. Only registered keys/actions exist; changes are normally nonpersistent. |
| `user_params.json` / ROS startup parameters | Device configuration / launch scripts | Read at startup. Editing a file does not change the live process and does not create an insight_param key. |

The executable is **insight_param**, without a trailing s. It is different from insight_full_params.yaml and user_params.json. There is currently no generic `looper_cli params get/set` command.

## Product scope

- **Shared API entry point (Insight 3/7/9 + Ego/EgoHalo)** means a same-named backend route, not support for every model and firmware.
- **Insight** camera/ROS/insight_param rows primarily cover Insight 3/7/9/9P running insight_full. RGB rows require RGB hardware. **Insight 1 is a separate platform** and does not inherit these lower-level capabilities.
- **Ego / EgoHalo** uses quad capture, quad codecs, hand detection, PPS and its capture console. It has no Insight central-RGB/rectified-stereo-depth workflow.
- **Shared ROS configuration; firmware adaptation required** means the API name is shared but application may still use legacy scripts on Ego. An existing route alone does not establish complete product support.

A parameter supported by the underlying application still requires the product's matching models, drivers and deployed interfaces.

### Audit scope and support levels

This review compared CLI `4ae5f52`, Insight 3/7/9 OTA (`2960d2e`), Ego/EgoHalo OTA (`3435d64`), the relevant Insight 9P OTA (`1f06198`) differences, and LooperHub parameter registration. It is a source review, not exhaustive hardware acceptance testing across every model and command.

**Shared API entry point means both Insight 3/7/9 and Ego/EgoHalo firmware expose the name; it does not mean every model and firmware supports it.** Check CLI implementation, backend route availability and actual product script/driver/model integration separately.

| API entry point | Insight 3/7/9 | Ego/EgoHalo | Insight 9P | Interpretation |
| --- | --- | --- | --- | --- |
| `/api/version`, `/api/ip-config`, `/api/system-info`, `/api/time-sync-setting` | Present | Present | Present | Shared entry points; fields, application scripts and shipped versions can differ. |
| `/api/dds-type`, `/api/ros-domain-id`, `/api/camera-config`, `/api/sensor-pose-cov` | Present | Present | Present | Route presence does not establish complete Ego capture/restart integration. |
| `/api/insight-start`, `/api/insight-stop` | Present | Legacy implementation | Present | Ego legacy routes are not a guarantee of working quad capture control. |
| `/api/insight-pause`, `/api/cli-insight-pause` | Absent | Absent | Absent | The CLI retains compatibility commands, but the audited product backends expose neither route. |
| `/api/camera-fps` | Absent | Legacy implementation | Absent | Current CLI stereo show/set requires this legacy endpoint; not working stereo configuration for the audited Insight 3/7/9 and Insight 9P firmware. |
| `/api/stereo-config`, `/api/stereo-format`, `/api/camera-format` | Present | Present | Present | Product hardware still constrains the workflow; an Ego route does not provide central RGB hardware. |
| `/api/hand`, `/api/quad-video-format` | Absent | Present | Absent | Current Ego-specific HTTP integration. |
| `/api/external-sync-setting` | Present | Absent | Absent | An Insight 3/7/9 feature cannot be assumed present on Insight 9P or Ego/EgoHalo. |
| `/api/device-mode` | Absent | Absent | Present | Insight 9P device-mode integration. |

This is an interface/source comparison, not a shipped-model acceptance matrix. Confirm support against the delivered firmware.

## Quick start and version checks

Use Python 3.10 or newer. Update the whole repository/archive: looper_cli.py only imports the looper_cli/ package.

```bash
git clone https://github.com/LooperRobotics/looper_cli.git
cd looper_cli
python3 looper_cli.py --help
python3 looper_cli.py --version
python3 looper_cli.py --device-base-url http://169.254.10.1 current
python3 looper_cli.py --device-base-url http://169.254.10.1 device versions
```

For an existing CLI checkout, use `git switch main` and `git pull --ff-only origin main`; main here is the shared CLI code branch. The device download is bundled with its firmware and may be older than the latest CLI checkout:

```bash
curl -fL http://169.254.10.1/api/looper-cli/download -o looper_cli.tar.gz
tar -xzf looper_cli.tar.gz
python3 looper_cli/looper_cli.py --help
```

`--version` identifies the host CLI. Current Version comes from the OTA backend's /api/version. softwareVersion / firewareVersion identify product software/firmware. Updating the host CLI does not install a device API, capture binary or model.

### Address selection and help

Place global options before the subcommand. Prefer nested `--help`; the separate help command has a fixed topic list that does not cover every newer path.

```bash
python3 looper_cli.py camera stereo set --help
python3 looper_cli.py model-setting set --help
python3 looper_cli.py --device-base-url http://169.254.10.1 hand show --json
```

Default candidates are http://192.168.137.100, http://looperrobotics.net, http://169.254.10.1 and http://looper.local. **Most current commands probe candidates concurrently and use the first successful response; an explicit URL is still only one candidate.** hand separately pins an explicit URL. With multiple devices connected, check Resolved device endpoint / Device Endpoint before writes; hard target binding is not implemented for every command.

## Implemented CLI commands and options

| Option | Meaning |
| --- | --- |
| `--help` / `-h` | Help for the current command level. |
| `--version` | Print the CLI tool version before a subcommand. |
| `--device-base-url` | Device HTTP base URL, e.g. http://169.254.10.1; see discovery limitations. |
| `--pb-base-url` | Release service; defaults to https://looper-robotics.com/pb. |
| `--per-page` | OTA record limit, default 50; does not fetch every page. |
| `-y` / `--yes` | Skip confirmation only on commands exposing this option. |
| `--json` | Supported only by the indicated commands; not a global flag. |
| `--watch-seconds` | Defaults: OTA 600 seconds, recovery 6000 seconds. |
| `--samples` / `--interval-ms` | Only for time sync; defaults 20 samples / 30 milliseconds. |

**This is the currently implemented CLI inventory.** Device-side parameters and future integrations described later are not part of this list. The table omits the common `python3 looper_cli.py` prefix. --json and -y belong after the specific subcommand exposing them.

### Implemented device parameters (handoff inventory)

This inventory includes only existing host looper_cli query/set entry points. Names are device API fields; commands show customer syntax without the python3 looper_cli.py prefix. See the options table for optional -y and global flags.

**The four imu.* accelerometer/gyroscope calibration readings have no host CLI query command yet and are excluded from the implemented inventory.** Device-side insight_param access is not host CLI integration; these remain follow-up work.

| Parameter/state fields | Implemented query | Implemented write | Scope and limitations |
| --- | --- | --- | --- |
| Versions: `version`, `softwareVersion`, `firewareVersion` | `current` / `device current` / `device versions` | Read-only | Shared Insight 3/7/9 and Ego/EgoHalo version interfaces; these identify different components. |
| Network: `masterIp`, `slaveIp` | `network show` | `network set --segment N` (N: 10–250), or `--master-ip IP --slave-ip IP` | Shared legacy address fields; no 9P interface/full Ethernet configuration flags. |
| DDS: `ddsType` | `dds show` | `dds set cyclonedds` / `dds set fastrtps` | ROS configuration; Ego application/restart needs firmware integration. |
| NTP: `enabled`, `synced` | `time status`, with `--json` | `time enable` / `time disable`; synced is read-only | Shared time-settings entry point; no CLI NTP-server setter. |
| Calibration: `calibrationMode`, write `action` | `calibration status` | `calibration enable` / `calibration disable` | Requires insight_full and the calibration API; device runtime key is calib_mode. |
| ROS domain: `rosDomainId` | `ros domain-id show`, with `--json` | `ros domain-id set --ros-domain-id ID` | ROS configuration applied by firmware. |
| ROS naming: `nodeName`, `cameraNamespace`, `cameraName` | `ros topic show`, with `--json` | `ros topic set --node-name NODE --camera-namespace NS --camera-name CAMERA` | All three fields are required for a write; product layout also affects topics. |
| Pose covariance: `publish_pose_cov` | `sensor pose-cov show`, with `--json` | `sensor pose-cov enable` / `sensor pose-cov disable` | ROS VIO configuration, normally applied after restart; validate Ego restart integration. |
| Stereo FPS: `fps` | `camera stereo show`, with `--json` | `camera stereo set --option FPS` or `--fps FPS`; FPS is one of 20/30/40/50 | CLI exists but requires legacy /api/camera-fps, absent from audited Insight 3/7/9 and Insight 9P. |
| Central camera format: `format` | `camera central-camera show`, with `--json`; `camera central-camera list` for options | `camera central-camera set --option OPTION` | Insight with central RGB; use an exact option returned by the device. |
| Depth: `enabled` / `perception_engine` | `deep-flow show`, with `--json` | `deep-flow enable` / `deep-flow disable` | Insight depth builds; use `deep-flow set both` to enable depth and detection together. |
| Detection: `enabled`, `labelName` | `model-setting show`, with `--json` | `model-setting set --enable` or `model-setting set --disable`; `--label-name LABEL` may be used alone | Insight detection builds; enable/disable are exclusive, label may be set alone. |
| Detection model readings: `currentModel`, `detectionModelFile` | `model-setting show`; `--json` for full fields | No CLI file-selection setter | detectionModelFile availability depends on backend version; unrelated to hand models. |
| Hand detection: `enable_hand` | `hand show`, with `--json` | `hand enable` / `hand disable` | Current Ego integration only exposes the master switch, not thresholds, target limits or source camera. |

Clock, system information, monitoring, logs, OTA, lifecycle and upload/restore operations are covered in the command index below. They are not counted as writable configuration parameters. An implemented command is also not proof of target firmware compatibility.

### Implemented command index

| Existing command | Product scope | Arguments | Effect and limitations |
| --- | --- | --- | --- |
| `current` / `device current` | Insight 3/7/9 + Ego/EgoHalo | None | Endpoint, OTA backend version and product versions; version APIs required. |
| `device versions` | Insight 3/7/9 + Ego/EgoHalo | None | Read product software/firmware versions, separate from the CLI version. |
| `system info` / `monitor status` | Insight 3/7/9 + Ego/EgoHalo | `--json` | Read system/resource information; this does not prove capture is ready. |
| `ota list` / `list` | Insight 3/7/9 + Ego/EgoHalo | Global `--per-page`, `--pb-base-url` | Filter releases by device product; requires device access and host internet. |
| `ota upgrade` / `upgrade` | Insight 3/7/9 + Ego/EgoHalo | Exactly one of `--version` / `--latest`; `--watch-seconds`, `-y` | Install a product-matched package; installation may restart services/device. |
| `network show` / `network set` | Insight 3/7/9 + Ego/EgoHalo | `--segment` (10–250), or both `--master-ip` / `--slave-ip`; `-y` | USB address changes affect connectivity; no 9P Ethernet interface selector exists in this CLI. |
| `time show` / `time status` | Insight 3/7/9 + Ego/EgoHalo | `--json` | Read system clock / NTP settings respectively; matching firmware APIs required. |
| `time enable` / `time disable` | Insight 3/7/9 + Ego/EgoHalo | `-y` | Control NTP synchronization through firmware scripts; separate from camera trigger/PPS. |
| `time sync` | Insight 3/7/9 + Ego/EgoHalo | `--samples`, `--interval-ms`, `-y` | Perform a one-shot clock adjustment from the host; does not configure an NTP server or periodic service. |
| `system reboot` | Insight 3/7/9 + Ego/EgoHalo | `-y` | Reboot the device. |
| `system recovery shallow` / `system recovery deep` | Insight 3/7/9 + Ego/EgoHalo | `--watch-seconds`, `-y` | Shallow restores initial software for the current version; deep removes software and requires reinstallation. Product-specific recovery packages apply. |
| `logs fetch` | Insight 3/7/9 + Ego/EgoHalo | `--output`, `--endpoint` | Download logs where available; otherwise produce a diagnostic snapshot, not complete device logs. |
| `dds show` / `dds set` | Shared ROS configuration; firmware adaptation required | `cyclonedds` / `fastrtps`; `-y` for writes | Primarily an Insight ROS workflow. Ego retains legacy script dependencies; an existing API alone is not proof of complete support. |
| `ros domain-id show` / `ros domain-id set` | Shared ROS configuration; firmware adaptation required | `--json` for queries; `--ros-domain-id`, `-y` for writes | Persist ROS_DOMAIN_ID; application depends on firmware and is not a general Insight 1 capability. |
| `ros topic show` / `ros topic set` | Shared ROS configuration; firmware adaptation required | `--json`; writes require all of `--node-name`, `--camera-namespace`, `--camera-name`; `-y` | Configure naming; Ego quad topics also depend on board layout. Verify actual topics after applying. |
| `calibration status` / `calibration enable` / `calibration disable` | Shared underlying entry point on insight_full firmware | `-y` for writes; no `--json` on status | HTTP mode control calls the runtime interface; verify the live value with device-side `insight_param calib_mode`. |
| `calibration upload` / `calibration restore` | Firmware with the calibration file APIs | Upload: file path, `--endpoint`; restore: `-y` | Upload product-matched calibration files or restore .bak backups; does not perform calibration itself. |
| `sensor pose-cov show` / `sensor pose-cov enable` / `sensor pose-cov disable` | Shared ROS configuration; firmware adaptation required | `--json` for queries; `-y` for writes | Read/write publish_pose_cov, normally followed by capture restart. Validate Ego's legacy restart path before use. |
| `insight start` / `insight stop` / `insight pause` | Insight service control | None | Requires Insight service scripts. Pause is legacy-only and absent from all three audited product backends; these commands do not replace Ego camera scripts. |
| `camera stereo list` / `camera stereo show` / `camera stereo set` | Legacy stereo-FPS compatibility commands | Show: `--json`; set: `--option` or legacy `--fps`; `-y` | Accepts 20/30/40/50 fps through /api/camera-fps; no HDR, resolution or output encoding control. Audited Insight 3/7/9 and Insight 9P firmware does not register this legacy API; command availability is not firmware compatibility. |
| `camera central-camera list` / `camera central-camera show` / `camera central-camera set` | Insight with a central RGB camera | Show: `--json`; set: `--option`, `-y` | Use the exact option returned by the device; this central RGB workflow does not apply to Insight 3 or Ego. |
| `deep-flow show` / `deep-flow enable` / `deep-flow disable` | Insight with depth inference | `--json` for queries; `-y` for writes | Set the depth switch and restart capture; Ego quad mode forces none. |
| `model-setting show` / `model-setting set` | Insight with object detection | Show: `--json`; set: `--enable` / `--disable`, `--label-name`, `--json`, `-y` | Control object detection and its label; no CLI model-file selector, and no hand-model control. |
| `hand show` / `hand enable` / `hand disable` | Ego / EgoHalo | Show: `--json`; `-y` for writes | Only enable_hand is exposed. Writes restart capture and are rejected while recording; hand runtime/models and the API are required. |

### Compatibility aliases

Prefer the grouped form in the right column. Aliases do not add separate capabilities.

| Compatibility entry point | Preferred entry point |
| --- | --- |
| `device current` | `current` |
| `list` / `upgrade` | `ota list` / `ota upgrade` |
| `looper reboot` / `looper control reboot` | `system reboot` |
| `looper control insight-start` / `looper control insight-pause` / `looper control insight-stop` | `insight start` / `insight pause` / `insight stop` |
| `restore shallow` / `restore deep` / `recovery shallow` / `recovery deep` | `system recovery shallow` / `system recovery deep` |

### Insight cameras and inference

```bash
curl -fsS http://169.254.10.1/api/stereo-config
python3 looper_cli.py camera central-camera list
python3 looper_cli.py deep-flow set both -y
python3 looper_cli.py deep-flow show --json
python3 looper_cli.py model-setting show --json
```

camera stereo list is currently a hardcoded four-option list, not hardware discovery. Listing 40/50fps does not establish sensor/driver/mode support. There is no camera fps subcommand. camera stereo show/set only works when the target exposes legacy /api/camera-fps. For complete stereo configuration on audited Insight 3/7/9 and Insight 9P firmware, use stereo-config/stereo-format or the Web camera page.

### Ego hand detection and capture

```bash
python3 looper_cli.py --device-base-url http://169.254.10.1 hand show --json
python3 looper_cli.py --device-base-url http://169.254.10.1 hand enable
```

Stop recording before changing hand detection. hand show reports saved enable_hand, not model readiness or an actual detection. The feature needs the hand runtime, palm/hand models and matching backend API. Camera choice and thresholds have no CLI setters yet. Normal Ego recording uses the capture console, not the calibration rec_start/rec_stop actions below.

## Appendix A: device-side insight_param (outside the implemented host CLI inventory)

Run these in the device shell while insight_full and its ParamManager are running. This is the source registry; **the device's actual status response is authoritative for available names**.

```bash
/userdata/install/lib/insight_full/insight_param status
/userdata/install/lib/insight_full/insight_param calib_mode
/userdata/install/lib/insight_full/insight_param imu.accelerometer_noise_density
```

| Key/action | Type and access | Scope | Application and CLI coverage |
| --- | --- | --- | --- |
| `status` | Query | insight_full firmware | List actually registered params/actions, not every user_params.json key. |
| `calib_mode` | bool, read/write | Shared underlying calibration interface | Live process setting, not a startup-file update; also exposed through calibration commands. |
| `fps_switch` | int, read/write; gears 1/2/3/4/5 mean 20/30/40/50/60 fps | Insight with the grey FPS switcher | Asynchronous and nonpersistent; 20/30 are the reliable runtime gears. Higher gears have driver limitations. Not for Ego quad capture. |
| `imu.accelerometer_noise_density` | double; treat as read-only | Capture firmware with IMU calibration | Accelerometer noise density from IMU calibration. |
| `imu.accelerometer_random_walk` | double; treat as read-only | Capture firmware with IMU calibration | Accelerometer random walk. |
| `imu.gyroscope_noise_density` | double; treat as read-only | Capture firmware with IMU calibration | Gyroscope noise density. |
| `imu.gyroscope_random_walk` | double; treat as read-only | Capture firmware with IMU calibration | Gyroscope random walk. |
| `cam_snap` | Action | Calibration firmware registering the action | Request a calibration camera snapshot under /userdata/calibr-data/. |
| `rec_start` / `rec_stop` | Action | Calibration firmware registering the actions | Start/stop calibration IMU+camera capture, separate from normal Ego Dashboard MCAP recording. |

The four imu.* values come from the firmware's IMU calibration file, commonly /app/calibration/imu.json, and have no effective tuning callback. Treat them as read-only readings. Some socket versions accept writes to their cached values, but OK does not mean calibration, VIO or hardware changed. Their ROS mirrors are read-only.

An initial fps_switch query can return 0: no gear has been requested, not a 0fps camera. Verify actual output after requests. Runtime gear selection differs from persistent camera stereo set --fps followed by a restart.

The current compiled default socket is /app/insight_full_param.sock; older builds may differ. Match the device configuration with the environment override:

```bash
INSIGHT_PARAM_SOCK=/app/insight_full_param.sock /userdata/install/lib/insight_full/insight_param status
```

For a connect(...): No such file or directory error, check the capture process and configured socket; do not create an empty file. Action acknowledgment means triggered, not that capture files have finished writing.

## Appendix B: startup user_params.json (outside implemented CLI parameters)

A common installation path is /userdata/install/share/insight_full/config/user_params.json. Inspect it on the device:

```bash
cat /userdata/install/share/insight_full/config/user_params.json
```

These fields are consumed by the application. Unless an existing HTTP/CLI route applies them automatically, changes normally require capture restart. Do not assume insight_param accepts the same name or ros2 param set hot-applies it. Fields without a documented CLI entry currently require the product's configuration workflow.

| Configuration key | Type / values | Scope | Meaning and existing entry point |
| --- | --- | --- | --- |
| `stereo_sensor_name` | Sensor registry name | Insight stereo | Select the installed sensor/driver profile; product detection may rewrite it. |
| `rgb_sensor_name` | Sensor registry name | Insight with RGB | Select the central RGB driver profile; ignored by Ego quad mode. |
| `stereo_resolution` / `rgb_resolution` | `WxH` strings | Insight with the corresponding cameras | Startup output geometry constrained by the installed driver/layout; not arbitrary resolutions. |
| `stereo_publish_encoding` | Empty / `mono8` / `nv12` / `jpeg` | Insight stereo ROS | Empty keeps ProductInfo; JPEG opts into compressed stereo ROS output, not the UVC path. |
| `rgb_publish_raw` / `rgb_raw_out_width` | bool / nonnegative integer; 0 keeps full width | Insight with RGB | Raw NV12 publishing and scaling width, separate from Ego quad codec selection. |
| `debug_camera_param` | bool | Capture firmware supporting camera-parameter diagnostics | Enable camera-parameter diagnostic output at startup, not the normal image stream. |
| `perception_engine` | `none` / `depth` / `detection` / `both` | Insight; Ego forces none | Use `deep-flow set <mode>` with firmware supporting combined mode; Ego hand detection is independent. |
| `detection_model_file` / `detection_class_label` | Model path / string | Insight with object detection | CLI exposes the label but not model-path selection; this is not a hand-model setting. |
| `publish_pose_cov` | bool | Shared ROS VIO | Mapped to sensor pose-cov; verify stored configuration and actual message covariance separately. |
| `image_mask_bottom_ratio` | `0..0.999` | Shared VIO | Bottom mask ratio; 0 disables it. Applied to the VIO runtime configuration at startup. |
| `image_mask_circle_radius_ratio` | `0..2` | Shared VIO | Circular mask radius ratio; 0 disables it. Some Ego startup scripts force 0.95. |
| `imu_acc_filter` | `normal` / `osr2` / `osr4` | Shared BMI088 capture firmware | Accelerometer low-pass selection, separate from the four imu.* calibration readings. |
| `enable_hand` | bool | Ego; Insight builds shipping the RGB hand pipeline | Current hand HTTP integration targets Ego; underlying Insight support does not guarantee a shipped hand API. |
| `hand_score_threshold` / `hand_nms_iou` | `0..1` | Enabled hand pipeline | Hand confidence / ROI suppression; no current CLI setters. |
| `hand_frame_skip` | Integer ≥ 1 | Enabled hand pipeline | Process every Nth frame; also controls Ego hand-tap frame thinning. |
| `hand_max_targets` | Integer ≥ 1 | Enabled hand pipeline | Maximum number of hand targets. |
| `hand_palm_redetect_interval` | Integer ≥ 0 | Enabled hand pipeline | Palm redetection interval; 0/1 redetect every frame. |
| `quad_hand_camera` | `stereo/left`, `stereo/right`, `left`, `right`, or empty | Ego | Select the fisheye hand source; empty disables the tap. Not an Insight RGB selector. |
| `quad_jpeg_quality` | Integer `1..100` | Ego | Quad MJPEG quality; scripts/templates may override the compiled default. |
| `quad_video_format` | `h264` / `h265` / `mjpeg` | Ego | Selected quad codec; Web/API available, no current looper_cli command. |
| `quad_video_bitrate_kbps` | Integer `100..100000` | Ego H.264/H.265 | Encoder bitrate in kbps. |
| `quad_video_gop` | Integer `1..600` | Ego H.264/H.265 | Keyframe interval. |
| `quad_video_explicit_header` | bool | Ego H.264/H.265 | Encoded stream header configuration. |
| `quad_h264_profile` | `baseline` / `main` / `high` | Ego H.264 | H.264 profile selection, not an H.265 profile. |
| `enable_pps` / `pps_pulse_us` | bool / `0` or `1..400000` microseconds | Ego | PPS output and pulse width; 0 keeps driver defaults. Separate from NTP. |
| `enable_ext_trigger` / `ext_trigger_fps` | bool / runtime `0..30`; HTTP enable requires `2..30` | Insight with external-trigger support | External camera trigger; 0 keeps configured rate, while HTTP applies stricter validation. |
| `ext_trigger_gpio` | Board GPIO number; -1 allowed | Insight with external-trigger support | Board integration setting; use the delivered hardware specification. |

Templates, compiled fallbacks and startup scripts may provide different defaults; inspect installed configuration and actual output. comment is metadata only. Product detection may rewrite sensor fields, and some Ego scripts overwrite the circular mask.

### Legacy quad configuration

- quad_h264_enabled / quad_h264_only are legacy switches; migrate to quad_video_format. Legacy dual output is retired.
- quad_h264_bitrate_kbps, quad_h264_gop and quad_h264_explicit_header are legacy aliases; prefer the corresponding quad_video_* fields.
- Enabling quad_h264_record / quad_h264_webrtc, or setting a nonempty quad_h264_rtp_host, is rejected by the current application. Use Dashboard recording/preview.
- quad_h264_record_dir, quad_h264_segment_seconds, quad_h264_min_free_mb, quad_h264_rtp_port_base, quad_h264_webrtc_host, quad_h264_whep_port and quad_h264_webrtc_idle_timeout_s belong to retired outputs and are not current tuning features.

### ROS startup parameters and additional files

Only applies to capture firmware exposing TROS/ROS parameters. Load the device's matching environment, identify the node with ros2 node list, then use ros2 param list <node> / ros2 param get <node> <parameter>. Replace placeholders with actual names. ROS visibility does not establish a runtime callback or a same-named user_params.json setting.

| Parameter/configuration | Current state |
| --- | --- |
| `detection_score_threshold` / `detection_frame_skip` / `detection_max_targets` | Insight object detection; ROS startup parameters, no CLI flags. frame_skip/max_targets are at least 1. |
| `stereo_calibration_file` / `rgb_calibration_file` / `imu_config_file` / `imu_intrinsics_file` | Calibration/driver paths loaded at ROS startup; no generic CLI path setters. |
| `stereonet_model_file` / `rgb_tuning_file` / `stereo_tuning_file` / `param_manager_socket` | ROS startup configuration/query; the socket path must match insight_param's INSIGHT_PARAM_SOCK. |
| `vio_calibration_file` / `vio_config_file` / `palm_model_file` / `hand_model_file` / `imu_library_path_template` | Declared/queryable in ROS, but not all overrides are wired back into runtime configuration. Integration gaps, not guaranteed effective setters. |
| `direct_recording_socket` | Ego ROS startup socket for local MCAP control; not the calibration rec_start interface. |
| `has_rgb` / `uvc.input_source` | Hardware/legacy introspection fields; changing a value does not add RGB hardware or turn the ROS build into the UVC product. |
| `node_name` / `camera_namespace` / `camera_name` | Naming configuration in /app/insight_full_params.yaml; verify application of ros topic changes on each product. |

stereo_jpeg_quality (90) and the JPEG-mode vio_input_max_fps cap (20) are currently compiled settings, not exposed CLI/JSON knobs. Model/calibration/driver files must match the product; changing a filename is not proof an algorithm has switched.

## Appendix C: future CLI integrations

This is the follow-up integration inventory, **not implemented command syntax**. Use existing Web pages first; examples below are read-only HTTP requests. Check Insight 3/7/9, Insight 9P and Ego/EgoHalo features and firmware versions separately.

| Product | Capability | Current entry point | Fields and limitations |
| --- | --- | --- | --- |
| Insight | Stereo geometry, format and HDR | `GET /api/stereo-config`; `GET/POST /api/stereo-format` | format/hdr; SC132GS HDR requires 30fps and matching driver. Current stereo set only exposes FPS. |
| Insight | Compatibility mode | `GET/POST /api/compatibility-mode` | Read compatibilityMode; writes follow the firmware's action protocol. |
| Insight 3/7/9 + Ego/EgoHalo | OTA product names | `GET /api/ota/product-names` | Used internally for release filtering; no standalone product-name command. The program title is not a product query. |
| Insight 9P | Network interface and Ethernet settings | `GET/POST /api/ip-config`; query with `?interface=eth0` | interface usb0/eth0; deviceIp, hostIp/gateway, netmask; available, scriptAvailable, liveAddresses and linkStatus queries. No current CLI interface selector or complete state output. |
| Insight 9P | Device mode | `GET/POST /api/device-mode` | net/ros/uvc; inspect source/mode/running. Switching may disconnect USB. |
| Insight 9P | NTP server | `GET/POST /api/time-sync-setting` | ntpServer requires the updated time_sync.sh. time status --json can read returned fields; server selection has no CLI setter yet. |
| Insight 3/7/9 | External trigger | `GET/POST /api/external-sync-setting` | enable_ext_trigger/ext_trigger_fps on supporting Insight 3/7/9 firmware; not present in every older image. |
| Insight detection | Detection model-file selection | `GET/POST /api/model-setting` | detectionModelFile; CLI only sets enable/disable and label-name; show --json exposes response fields. |
| Insight depth | Depth model inspection, upload and restore | `/api/stereo-model`, `/api/stereo-model/revert`; Web model page | Follow the firmware's model-file protocol; model compatibility is product-specific. |
| Ego | Quad video codec | `GET/POST /api/quad-video-format`; Web Video Format | format selects h264/h265/mjpeg. Do not assume all lower-level bitrate/GOP keys are accepted by this API. |
| Ego | Fan status (read-only) | `GET /api/fan-speed` | percent/pwm/mode; control belongs to the firmware driver. Current API does not accept writes. |
| Ego | Recording adapter | `GET/PUT /api/device/recording-mode` | rosbag/direct_mcap; respect device support/busy state and Web options. |
| Ego | Recording audio | `GET/PUT /api/recording/audio` | Requires the 8765 capture service; no current looper_cli audio command. |
| Ego | Function button | `GET/PUT /api/device/function-button` | Use short/long-press options returned by the device. |
| Ego | Capture readiness and recording status | `GET http://<device-IP>:8765/api/status` | recorder/cameras/readiness/preview; monitor status does not provide this complete capture state. |

```bash
# Insight, where these APIs are deployed
curl -fsS http://169.254.10.1/api/stereo-config
curl -fsS http://169.254.10.1/api/stereo-format
# Ego
curl -fsS http://169.254.10.1/api/quad-video-format
curl -fsS http://169.254.10.1:8765/api/status
```

Full insight_param status, the IMU readings, fps_switch, cam_snap, rec_start/rec_stop and effective startup fields without commands are also part of the missing CLI coverage inventory. Do not invent command names in customer scripts before implementation.

## Interpreting results and troubleshooting

| Symptom | Meaning / next step |
| --- | --- |
| invalid choice | This host CLI has not registered the command. Check the complete checkout/archive and --help. |
| HTTP 404 or HTML | The target lacks this API or discovery reached another endpoint. A CLI update cannot install a device API. |
| HTTP 409 / Capture is busy | Stop recording or wait for the other configuration operation. |
| HTTP 500 with setting saved / settings saved | Configuration may have been saved while application/restart failed. Check both stored values and logs; saved is not proof of live state. |
| insight_param unknown command | The running process did not register that name. Check status and distinguish startup keys from runtime controls. |
| No camera.log in fetched output | logs fetch may have fallen back to a diagnostic snapshot; read the actual device logs. |

For Ego restart failures, run these separately in the device shell:

```bash
tail -n 100 /var/log/ota-service.log
tail -n 100 /userdata/x5-capture/logs/camera.log
```

## Reference sources

- Repository [argument parser](looper_cli/app.py), [HTTP operations](looper_cli/device.py) and [version constants](looper_cli/__init__.py).
- LooperHub [runtime registry](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/node/runtime_control.cpp) and [IMU parameter map](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/app/insight_app.cpp).
- LooperHub [startup configuration](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/app/app_config.cpp), [quad codec configuration](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/app/video_config.cpp) and [ROS wiring](https://github.com/deepmirrorinc/LooperHub/blob/922e8f6/tros_ws/src/insight_full/src/node/insight_full_node.cpp).
- OTA implementations for Insight 3/7/9, Insight 9P and Ego/EgoHalo. Uncommitted work was not documented as a shipped capability.
