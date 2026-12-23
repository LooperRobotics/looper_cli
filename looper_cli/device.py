import concurrent.futures
import hashlib
import json
from dataclasses import dataclass
from http.client import HTTPException
import math
import os
import re
import subprocess
import time
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from looper_cli import DEFAULT_DEVICE_BASE_URLS, DEVICE_DETECTION_TIMEOUT, PRODUCT_NAME
from looper_cli.device_logs import DeviceLogStreamer
from looper_cli.errors import LooperCliError
from looper_cli.http import (
    build_headers,
    http_get_bytes,
    http_json,
    open_request,
)
from looper_cli.output import log


CALIBRATION_MODE_ENDPOINT = "/api/mode"
CALIBRATION_UPLOAD_ENDPOINT = "/api/upload"
RESTORE_ENDPOINT = "/api/restore"
CAMERA_FPS_ENDPOINT = "/api/camera-fps"
STEREO_CONFIG_ENDPOINT = "/api/stereo-config"
STEREO_FORMAT_ENDPOINT = "/api/stereo-format"
CAMERA_FORMAT_ENDPOINT = "/api/camera-format"
CAMERA_FORMAT_OPTIONS_ENDPOINT = "/api/camera-format-options"
CAMERA_EXPOSURE_ENDPOINT = "/api/camera-exposure"
CAMERA_EXPOSURE_STREAM_ENDPOINT = "/api/camera-exposure/stream"
DEEP_FLOW_ENDPOINT = "/api/deep-flow"
HAND_ENDPOINT = "/api/hand"
MODEL_SETTING_ENDPOINT = "/api/model-setting"
SENSOR_VIO_ENDPOINT = "/api/sensor-vio"
SENSOR_POSE_COV_ENDPOINT = "/api/sensor-pose-cov"
ROS_DOMAIN_ID_ENDPOINT = "/api/ros-domain-id"
CAMERA_CONFIG_ENDPOINT = "/api/camera-config"
DEVICE_MODE_ENDPOINT = "/api/device-mode"
COMPATIBILITY_MODE_ENDPOINT = "/api/compatibility-mode"
INSIGHT_STATUS_ENDPOINT = "/api/insight-status"
QUAD_FORMAT_ENDPOINT = "/api/quad-video-format"
QUAD_FORMATS = ("h264", "h265", "mjpeg")
FAN_SPEED_ENDPOINT = "/api/fan-speed"
WRITE_MODEL_ENDPOINT = "/api/write-model"
MODEL_FILE_LIMIT = 64 * 1024 * 1024
REBOOT_ENDPOINT = "/api/reboot"
LOG_DOWNLOAD_CANDIDATES = [
    "/api/system-logs/download",
    "/api/system/logs/download",
    "/api/logs/download",
    "/api/logs/export",
]
IP_CONFIG_ENDPOINT = "/api/ip-config"
IP_SUBNET_MASK = "255.255.255.0"
DDS_TYPE_ENDPOINT = "/api/dds-type"
SYSTEM_TIME_ENDPOINT = "/api/system-time"
CPU_MONITOR_ENDPOINT = "/api/cpu-monitor"
MEMORY_MONITOR_ENDPOINT = "/api/memory-monitor"
SYSTEM_INFO_ENDPOINT = "/api/system-info"
TIME_SYNC_PING_ENDPOINT = "/api/time-sync/ping"
TIME_SYNC_SETTING_ENDPOINT = "/api/time-sync-setting"
SET_TIME_V2_ENDPOINT = "/api/set-time-v2"
INSIGHT_START_ENDPOINT = "/api/insight-start"
INSIGHT_PAUSE_ENDPOINT_CANDIDATES = [
    "/api/insight-pause",
    "/api/cli-insight-pause",
]
INSIGHT_STOP_ENDPOINT = "/api/insight-stop"
OTA_DEVICE_VERSIONS_ENDPOINT = "/api/ota/device-versions"
SYSTEM_RECOVERY_ENDPOINT = "/api/system/recovery"


def normalize_device_base_url(url: str) -> str:
    return url.rstrip("/")


def normalize_central_camera_option(option: str) -> str:
    return str(option or "").strip()


def get_device_version(device_base_url: str, timeout: float = 5.0) -> Optional[str]:
    try:
        payload = http_json(
            f"{normalize_device_base_url(device_base_url)}/api/version",
            timeout=timeout,
        )
    except (HTTPError, URLError, OSError, TimeoutError):
        return None
    if isinstance(payload, dict):
        return payload.get("version")
    return None


def resolve_device_base_url(configured_url: Optional[str] = None) -> str:
    if configured_url is not None:
        target = normalize_device_base_url(configured_url.strip())
        try:
            parsed = urlsplit(target)
            if (
                parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.query or parsed.fragment
            ):
                raise ValueError
            _ = parsed.port
        except ValueError as exc:
            raise LooperCliError(
                "Provide a valid HTTP or HTTPS device URL with --device-base-url"
            ) from exc
        return target

    candidates = []
    for candidate in DEFAULT_DEVICE_BASE_URLS:
        normalized = normalize_device_base_url(candidate)
        if normalized not in candidates:
            candidates.append(normalized)

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(candidates)) as executor:
        future_map = {
            executor.submit(
                get_device_version, candidate, DEVICE_DETECTION_TIMEOUT
            ): candidate
            for candidate in candidates
        }
        for future in concurrent.futures.as_completed(future_map):
            candidate = future_map[future]
            version = future.result()
            if version:
                log(f"Resolved device endpoint: {candidate} (version {version})")
                executor.shutdown(wait=False, cancel_futures=True)
                return candidate

    raise LooperCliError(
        "Unable to reach device version endpoint from any known address: "
        + ", ".join(candidates)
    )


@dataclass
class DeviceSession:
    configured_base_url: Optional[str]
    resolved_base_url: Optional[str] = None
    current_version: Optional[str] = None

    def ensure_resolved(self) -> str:
        if self.resolved_base_url is None:
            self.resolved_base_url = resolve_device_base_url(self.configured_base_url)
        return self.resolved_base_url

    def ensure_version(self) -> Optional[str]:
        if self.current_version is None:
            self.current_version = get_device_version(self.ensure_resolved())
        return self.current_version


def get_ota_device_versions(session: DeviceSession) -> dict:
    payload = _device_json_get(session, OTA_DEVICE_VERSIONS_ENDPOINT)
    if not isinstance(payload, dict):
        raise LooperCliError("Failed to read OTA device versions")
    return {
        "softwareVersion": payload.get("softwareVersion") or "",
        "firewareVersion": payload.get("firewareVersion") or "",
    }


def _display_version(value: object) -> str:
    text = str(value or "").strip()
    return text or "--"


def print_current_status(session: DeviceSession) -> int:
    ota_versions = get_ota_device_versions(session)
    print(PRODUCT_NAME)
    print(f"Device Endpoint : {session.ensure_resolved()}")
    print(f"Current Version : {_display_version(session.ensure_version() or 'unknown')}")
    print(f"softwareVersion: {_display_version(ota_versions.get('softwareVersion'))}")
    print(f"firewareVersion: {_display_version(ota_versions.get('firewareVersion'))}")
    return 0


def device_versions_show(_args, session: DeviceSession) -> int:
    payload = get_ota_device_versions(session)
    _print_key_values(
        "Device Versions",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("softwareVersion", _display_version(payload.get("softwareVersion"))),
            ("firewareVersion", _display_version(payload.get("firewareVersion"))),
        ],
    )
    return 0


def print_json(data) -> None:
    print(json.dumps(data, indent=2))


def _device_url(session: DeviceSession, path: str) -> str:
    return f"{session.ensure_resolved()}{path}"


def _device_json_get(session: DeviceSession, path: str, timeout: float = 10.0):
    return http_json(_device_url(session, path), timeout=timeout)


def _device_json_post(
    session: DeviceSession, path: str, payload: dict, timeout: float = 30.0
):
    data = json.dumps(payload).encode("utf-8")
    return http_json(
        _device_url(session, path),
        method="POST",
        data=data,
        headers={"Content-Type": "application/json"},
        timeout=timeout,
    )


def _print_key_values(title: str, entries: list[tuple[str, object]]) -> None:
    print(PRODUCT_NAME)
    print(title)
    for key, value in entries:
        print(f"{key:<16}: {value}")


def _settings_data(payload, operation: str) -> dict:
    if not isinstance(payload, dict) or payload.get("success") is not True:
        message = payload.get("message") if isinstance(payload, dict) else None
        raise LooperCliError(f"{operation}: {message or 'request rejected'}")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise LooperCliError(f"{operation}: invalid response data")
    return data


def _confirm_change(args, message: str) -> bool:
    if args.yes or input(f"{message} [y/N]: ").strip().lower() in {"y", "yes"}:
        return True
    log("Aborted by user")
    return False


def _read_camera_exposure(session: DeviceSession) -> dict:
    try:
        return _device_json_get(session, CAMERA_EXPOSURE_ENDPOINT)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        exc.close()
        raise LooperCliError("The device Web service does not offer the camera exposure API") from exc


def camera_exposure_show(args, session: DeviceSession) -> int:
    payload = _read_camera_exposure(session)
    data = _settings_data(payload, "Cannot read camera exposure")
    if args.json:
        print_json(payload)
        return 0
    targets = data.get("targets")
    if not isinstance(targets, dict):
        raise LooperCliError("Invalid camera exposure response")
    entries = [("Mode", data.get("mode", "unknown"))]
    for target, label in (("stereo", "Stereo"), ("central-camera", "Central camera"), ("quad", "Quad"), ("debug", "ROS debug")):
        if target not in targets:
            continue
        state = targets[target]
        if not state.get("supported"):
            entries.append((label, state.get("reason") or "Unavailable"))
            continue
        configured, factory = state["configured"], state["factory"]
        if target == "debug":
            saved = "enabled" if configured["enabled"] else "disabled"
            default = "enabled" if factory["enabled"] else "disabled"
        elif target == "quad":
            saved = _describe_quad_exposure(configured)
            default = _describe_quad_exposure(factory)
        else:
            saved = _describe_exposure(configured)
            default = _describe_exposure(factory)
        entries.append((label, f"{saved} (factory: {default})"))
        maximum = state.get("max_exposure_ms")
        if type(maximum) in (int, float):
            entries.append((f"{label} maximum", f"{maximum:.2f} ms"))
        elif target != "debug":
            entries.append((f"{label} maximum", "unavailable"))
    _print_key_values("Saved Camera Exposure Settings", entries)
    return 0


def _describe_exposure(setting: dict) -> str:
    manual_ms, ae_max_ms = setting["manual_ms"], setting["ae_max_ms"]
    limit = _describe_ae_limit(ae_max_ms)
    if manual_ms:
        return f"manual {manual_ms:g} ms (AE would use {limit})"
    return f"auto, {limit}"


def _describe_ae_limit(ae_max_ms: float) -> str:
    return f"{ae_max_ms:g} ms limit" if ae_max_ms else "factory tuning"


def _describe_quad_exposure(setting: dict) -> str:
    manual_ms, gain = setting["manual_ms"], setting["analog_gain"]
    ae_max_ms = setting.get("ae_max_ms")
    if manual_ms:
        description = f"manual {manual_ms:g} ms, analog gain {gain:g}x"
        if ae_max_ms is not None:
            description += f" (AE would use {_describe_ae_limit(ae_max_ms)})"
        return description
    if ae_max_ms is not None:
        return f"auto, {_describe_ae_limit(ae_max_ms)}, saved manual analog gain {gain:g}x"
    return f"auto, saved manual analog gain {gain:g}x"


def _watch_camera_exposure(session: DeviceSession) -> None:
    try:
        stream = open_request(
            _device_url(session, CAMERA_EXPOSURE_STREAM_ENDPOINT),
            headers={"Accept": "text/event-stream"},
            timeout=20,
        )
    except HTTPError as exc:
        with exc:
            if exc.code == 404:
                log("This device Web service needs an update for viewing without local ROS. Trying the local ROS viewer.")
            else:
                try:
                    message = json.loads(exc.read(4096)).get("message")
                except (ValueError, AttributeError):
                    message = None
                message = message or f"Device live exposure request failed (HTTP {exc.code})"
                if exc.code != 501:
                    raise LooperCliError(message) from exc
                log(f"{message}. Trying the local ROS viewer.")
        _watch_camera_exposure_ros(session)
        return

    with stream:
        if stream.headers.get_content_type() != "text/event-stream":
            raise LooperCliError("The device did not return a live exposure stream")
        log("Viewing live exposure from the device. Press Ctrl+C to stop viewing.")
        for line in iter(lambda: stream.readline(65536 + 16), b""):
            if not line.startswith(b"data: "):
                continue
            sample = json.loads(line[6:])
            if not isinstance(sample, dict):
                raise LooperCliError("Invalid live exposure sample from the device")
            if "message" in sample:
                raise LooperCliError(str(sample["message"]))
            if isinstance(sample.get("ros_yaml"), str):
                print(sample["ros_yaml"].rstrip("\n"), "---", sep="\n", flush=True)
                continue
            index, exposure, analog, digital = (
                sample.get(key) for key in ("camera_index", "exposure_ms", "analog_gain", "digital_gain")
            )
            if type(index) is not int or any(type(value) not in (int, float) for value in (exposure, analog, digital)):
                raise LooperCliError("Invalid live exposure sample from the device")
            # Earlier device streams only carry these four measurements.
            print(
                f"camera_index: {index}\nmanual_attr:\n  exp_time: {exposure / 1000}\n"
                f"  again: {analog}\n  dgain: {digital}\n---", flush=True,
            )
        raise LooperCliError("The device closed the live exposure stream")


def _watch_camera_exposure_ros(session: DeviceSession) -> None:
    camera = _settings_data(_device_json_get(session, CAMERA_CONFIG_ENDPOINT), "Cannot read camera topic configuration")
    domain = _settings_data(_device_json_get(session, ROS_DOMAIN_ID_ENDPOINT), "Cannot read ROS domain ID")
    domain_id = str(domain.get("rosDomainId", ""))
    if not re.fullmatch(r"[0-9]+", domain_id):
        raise LooperCliError("The device did not provide a numeric ROS domain ID")
    topic_parts = [camera.get("cameraNamespace"), camera.get("cameraName")]
    if not all(isinstance(part, str) and part.strip("/") for part in topic_parts):
        raise LooperCliError("The device did not provide a camera namespace and name")
    topic = "/" + "/".join(part.strip("/") for part in topic_parts) + "/camera_param"

    log(f"Viewing {topic} on ROS domain {domain_id}. Press Ctrl+C to stop viewing.")
    result = subprocess.run(
        [
            "bash", "-c",
            """
            looper_topic=$1
            looper_domain_id=$2
            if ! command -v ros2 >/dev/null && [ -r /opt/ros/humble/setup.bash ]; then
                . /opt/ros/humble/setup.bash >/dev/null || exit 1
            fi
            if ! command -v ros2 >/dev/null; then
                echo "ROS 2 is unavailable on this computer. Load ROS 2 Humble to view exposure." >&2
                exit 1
            fi
            if ! ros2 interface show vision_msgs/msg/CameraExposure >/dev/null 2>&1; then
                if [ -r "$HOME/ego_ros_ws/install/local_setup.bash" ]; then
                    . "$HOME/ego_ros_ws/install/local_setup.bash" >/dev/null || exit 1
                fi
                if ! ros2 interface show vision_msgs/msg/CameraExposure >/dev/null 2>&1; then
                    echo "CameraExposure is unavailable in local ROS." >&2
                    exit 1
                fi
            fi
            export ROS_DOMAIN_ID="$looper_domain_id" ROS_LOCALHOST_ONLY=0
            exec ros2 topic echo --no-daemon "$looper_topic" vision_msgs/msg/CameraExposure
            """,
            "looper-exposure", topic, domain_id,
        ],
        check=False,
    )
    if result.returncode != 0:
        raise LooperCliError(f"Local ROS viewer exited with status {result.returncode}")


def _check_exposure_limit(session: DeviceSession, payload: dict) -> None:
    if "manual_ms" not in payload and "ae_max_ms" not in payload:
        return
    if payload.get("ae_max_ms") == 0:
        return
    data = _settings_data(_read_camera_exposure(session), "Cannot read exposure limit")
    targets = data.get("targets")
    state = targets.get(payload["target"]) if isinstance(targets, dict) else None
    if not isinstance(state, dict) or not state.get("supported"):
        raise LooperCliError((state.get("reason") if isinstance(state, dict) else None) or "Exposure target unavailable")
    ms = payload.get("manual_ms", payload.get("ae_max_ms"))
    if ms == 0:
        # --auto reactivates the previously saved AE ceiling.
        ms = state["configured"].get("ae_max_ms", 0)
        if ms == 0:
            return
    maximum = state.get("max_exposure_ms")
    if type(maximum) not in (int, float) or not math.isfinite(maximum) or maximum <= 0:
        raise LooperCliError("Exposure limit unavailable. Check the capture mode and device Web service version.")
    if ms > maximum:
        raise LooperCliError(f"{payload['target']} exposure cannot exceed {maximum:g} ms. Lower the value or reset exposure.")


def camera_exposure_set(args, session: DeviceSession) -> int:
    if args.exposure_command == "debug":
        payload = {"target": "debug", "enabled": args.action == "enable"}
        change = f"{args.action.capitalize()} the ROS camera_param topic"
    elif args.exposure_command == "reset":
        payload = {"target": args.target, "reset": True}
        change = f"Restore factory exposure for {args.target}"
    else:
        payload = {"target": args.target}
        actions = []
        if args.auto:
            payload["manual_ms"] = 0
            actions.append(f"Switch {args.target} to auto exposure")
        elif args.manual_ms is not None:
            if not math.isfinite(args.manual_ms) or args.manual_ms <= 0:
                raise LooperCliError("Provide a positive manual exposure time in milliseconds. Use --auto to switch to AE.")
            payload["manual_ms"] = args.manual_ms
            actions.append(f"Set {args.target} manual exposure to {args.manual_ms:g} ms")
        elif args.ae_max_ms is not None:
            if not math.isfinite(args.ae_max_ms) or args.ae_max_ms < 0:
                raise LooperCliError("Provide a non-negative AE limit in milliseconds")
            payload["ae_max_ms"] = args.ae_max_ms
            limit = f"a {args.ae_max_ms:g} ms limit" if args.ae_max_ms else "factory tuning"
            actions.append(f"Switch {args.target} to AE with {limit}")
        if args.analog_gain is not None:
            if args.target != "quad":
                raise LooperCliError("--analog-gain is only available for quad")
            if not math.isfinite(args.analog_gain) or args.analog_gain < 1:
                raise LooperCliError("Analog gain must be at least 1x")
            payload["analog_gain"] = args.analog_gain
            actions.append(f"Save quad analog gain {args.analog_gain:g}x")
        if not actions:
            raise LooperCliError("Provide --manual-ms, --auto, --ae-max-ms or --analog-gain")
        _check_exposure_limit(session, payload)
        change = " and ".join(actions)
    if not _confirm_change(args, f"{change}? The camera service will restart if the setting changes."):
        return 1
    try:
        response = _device_json_post(session, CAMERA_EXPOSURE_ENDPOINT, payload, timeout=120.0)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        exc.close()
        raise LooperCliError("The device Web service does not offer the camera exposure API") from exc
    except (OSError, HTTPException, ValueError) as exc:
        raise LooperCliError("Exposure change unconfirmed. Check with 'camera exposure show'.") from exc
    _settings_data(response, "Cannot set camera exposure")
    log(response.get("message") or "Exposure configuration saved")
    if args.exposure_command == "debug" and args.action == "enable":
        try:
            _watch_camera_exposure(session)
        except (OSError, HTTPException, ValueError, LooperCliError) as exc:
            if isinstance(exc, HTTPError):
                exc.close()
            log(f"Exposure debug is enabled on the device. Live viewing failed: {exc}")
    return 0


def _device_mode_data(payload, operation: str) -> dict:
    data = _settings_data(payload, operation)
    modes = data.get("availableModes")
    if not isinstance(modes, list) or not modes or not all(isinstance(mode, str) and mode for mode in modes):
        raise LooperCliError("The device did not report available modes")
    return data


def _print_device_mode(data: dict) -> None:
    _print_key_values("Device Mode", [
        ("Configured Mode", data.get("mode", "unknown")),
        ("Running Mode", data.get("running", "unknown")),
        ("Source", data.get("source", "unknown")),
        ("Available Modes", ", ".join(data["availableModes"])),
    ])


def device_mode_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, DEVICE_MODE_ENDPOINT, timeout=8.0)
    data = _device_mode_data(payload, "Cannot read device mode")
    if args.json:
        print_json(payload)
    else:
        _print_device_mode(data)
    return 0


def device_mode_set(args, session: DeviceSession) -> int:
    current = _device_mode_data(
        _device_json_get(session, DEVICE_MODE_ENDPOINT, timeout=8.0), "Cannot read device mode"
    )
    mode = args.mode.strip().lower()
    if mode not in current["availableModes"]:
        modes = ", ".join(current["availableModes"])
        raise LooperCliError(f"Mode '{mode}' is unavailable. Available modes: {modes}")
    if current.get("mode") == mode:
        _print_device_mode(current)
        return 0
    if not _confirm_change(args, f"Switch the device to {mode.upper()}? The connection may drop."):
        return 1
    try:
        payload = _device_json_post(session, DEVICE_MODE_ENDPOINT, {"mode": mode}, timeout=95.0)
    except HTTPError:
        raise
    except (OSError, HTTPException, ValueError):
        # The device may be rebuilding its USB interface. Read back the mode
        # without sending a second switch command.
        log("Connection interrupted. Checking the current device mode.")
        for _ in range(20):
            time.sleep(2)
            try:
                current = _device_mode_data(
                    _device_json_get(session, DEVICE_MODE_ENDPOINT, timeout=8.0), "Cannot read device mode"
                )
            except (OSError, HTTPException, ValueError, LooperCliError) as error:
                if isinstance(error, HTTPError):
                    error.close()
                continue
            if current.get("source") == "sw" and current.get("mode") == current.get("running") == mode:
                _print_device_mode(current)
                return 0
        raise LooperCliError("Could not confirm the mode change. Reconnect and run 'device mode show'.")

    current = _device_mode_data(payload, "Cannot switch device mode")
    if current.get("source") != "sw" or current.get("mode") != mode:
        raise LooperCliError("The device did not confirm the selected mode")
    _print_device_mode(current)
    return 0


def ntp_server_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, TIME_SYNC_SETTING_ENDPOINT)
    data = _settings_data(payload, "Cannot read NTP settings")
    if data.get("ntpServerSupported") is not True or not isinstance(data.get("ntpServer"), str):
        raise LooperCliError("This device does not expose an NTP server setting")
    if args.json:
        print_json(payload)
    else:
        _print_key_values("NTP Configuration", [("NTP Server", data["ntpServer"] or "automatic")])
    return 0


def ntp_server_set(args, session: DeviceSession) -> int:
    address = "" if args.automatic else args.address.strip()
    if not args.automatic and not address:
        raise LooperCliError("Provide an IPv4 address or pass --automatic")
    current = _device_json_get(session, TIME_SYNC_SETTING_ENDPOINT)
    if _settings_data(current, "Cannot read NTP settings").get("ntpServerSupported") is not True:
        raise LooperCliError("This device does not expose an NTP server setting")
    if not _confirm_change(args, f"Set NTP server to {address or 'automatic'}?"):
        return 1
    payload = _device_json_post(session, TIME_SYNC_SETTING_ENDPOINT, {"ntpServer": address})
    data = _settings_data(payload, "Cannot save NTP server")
    if not isinstance(data.get("ntpServer"), str) or data["ntpServer"] != address:
        raise LooperCliError("The device did not confirm the NTP server setting")
    log(payload.get("message") or "NTP server saved")
    _print_key_values("NTP Configuration", [("NTP Server", data["ntpServer"] or "automatic")])
    return 0


def insightfull_status(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, INSIGHT_STATUS_ENDPOINT)
    data = _settings_data(payload, "Cannot read Insightfull status")
    if not isinstance(data.get("enabled"), bool):
        raise LooperCliError("Invalid Insightfull status response")
    if args.json:
        print_json(payload)
    else:
        _print_key_values("Device Sleep/Wakeup", [("Insightfull", "running" if data["enabled"] else "stopped")])
    return 0


def compatibility_mode_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, COMPATIBILITY_MODE_ENDPOINT)
    data = _settings_data(payload, "Cannot read compatibility mode")
    if not isinstance(data.get("compatibilityMode"), bool):
        raise LooperCliError("Invalid compatibility mode response")
    if args.json:
        print_json(payload)
    else:
        _print_key_values("RealSense Compatibility", [
            ("Compatibility Mode", "enabled" if data["compatibilityMode"] else "disabled")
        ])
    return 0


def compatibility_mode_set(args, session: DeviceSession) -> int:
    action = args.compatibility_command
    if not _confirm_change(args, f"{action.capitalize()} RealSense compatibility? The camera service will restart."):
        return 1
    payload = _device_json_post(session, COMPATIBILITY_MODE_ENDPOINT, {"action": action})
    if not isinstance(payload, dict) or payload.get("success") is not True:
        message = payload.get("message") if isinstance(payload, dict) else None
        raise LooperCliError(f"Cannot change compatibility mode: {message or 'request rejected'}")
    log(payload.get("message") or "Compatibility mode saved")
    return 0


def _print_quad_format(data: dict) -> None:
    configured = data.get("format")
    if configured not in (*QUAD_FORMATS, "unknown"):
        raise LooperCliError("The device did not report a valid quad video format")
    entries = [
        ("Configured Format", configured),
        ("Active Format", data.get("active_format") or "unconfirmed"),
    ]
    if data.get("switching") is True:
        entries.append(("Status", "switching"))
    elif data.get("applied") is True and data.get("active_format") == configured:
        entries.append(("Status", "applied"))
    elif data.get("saved") is True and data.get("restarted") is True:
        entries.append(("Status", "saved and restarted, awaiting output verification"))
    else:
        entries.append(("Status", "output unconfirmed"))
    _print_key_values("Quad Video Format", entries)


def quad_format_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, QUAD_FORMAT_ENDPOINT, timeout=5.0)
    data = _settings_data(payload, "Cannot read quad video format")
    if args.json:
        print_json(payload)
    else:
        _print_quad_format(data)
    return 0


def quad_format_set(args, session: DeviceSession) -> int:
    if not _confirm_change(args, f"Set quad video format to {args.format}? The camera service will restart."):
        return 1
    try:
        payload = _device_json_post(session, QUAD_FORMAT_ENDPOINT, {"format": args.format}, timeout=90.0)
    except HTTPError:
        raise
    except (OSError, HTTPException, ValueError):
        try:
            payload = _device_json_get(session, QUAD_FORMAT_ENDPOINT, timeout=5.0)
            current = _settings_data(payload, "Cannot read quad video format")
            _print_quad_format(current)
            if current.get("format") == current.get("active_format") == args.format and current.get("applied") is True:
                return 0
        except (OSError, HTTPException, ValueError, LooperCliError) as error:
            if isinstance(error, HTTPError):
                error.close()
        raise LooperCliError("Format change is unconfirmed. Check with 'camera quad show'.")

    current = _settings_data(payload, "Cannot set quad video format")
    if current.get("format") != args.format or current.get("saved") is not True or current.get("restarted") is not True:
        raise LooperCliError("The device did not confirm saving and restarting. Check with 'camera quad show'.")
    _print_quad_format(current)
    return 0


def fan_speed_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, FAN_SPEED_ENDPOINT, timeout=5.0)
    data = _settings_data(payload, "Cannot read fan speed")
    percent, pwm, mode = data.get("percent"), data.get("pwm"), data.get("mode")
    if (
        type(pwm) is not int or not 0 <= pwm <= 255
        or type(percent) is not int or percent != (pwm * 100 + 127) // 255
        or mode not in ("auto", "manual", "full", "disabled", "unknown")
    ):
        raise LooperCliError("Invalid fan speed response")
    if args.json:
        print_json(payload)
    else:
        _print_key_values("Fan Speed", [("Current Speed", f"{percent}%"), ("Mode", mode)])
    return 0


def model_write(args, session: DeviceSession) -> int:
    filename = os.path.basename(args.file)
    if not filename or filename == "." or ".." in filename:
        raise LooperCliError("Provide a valid model filename")
    try:
        with open(args.file, "rb") as model:
            content = model.read(MODEL_FILE_LIMIT + 1)
    except OSError as error:
        raise LooperCliError(f"Cannot read model file: {error.strerror or error}") from error
    if not 0 < len(content) <= MODEL_FILE_LIMIT:
        raise LooperCliError("The model file must contain between 1 byte and 64 MiB")
    target = session.ensure_resolved()
    if not _confirm_change(args, f"Write {filename} to {target}? The camera service will restart."):
        return 1
    metadata = {
        "filename": filename,
        "size": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    if args.customer_id:
        metadata["customerId"] = args.customer_id
    if args.job_id:
        metadata["jobId"] = args.job_id
    try:
        payload = http_json(
            _device_url(session, f"{WRITE_MODEL_ENDPOINT}?{urlencode(metadata)}"),
            method="POST", data=content,
            headers={"Content-Type": "application/octet-stream"}, timeout=120.0,
        )
    except HTTPError:
        raise
    except (OSError, HTTPException, ValueError) as error:
        raise LooperCliError("Model write is unconfirmed. Check 'model-setting show' before retrying.") from error
    if not isinstance(payload, dict) or payload.get("success") is not True:
        message = payload.get("message") if isinstance(payload, dict) else None
        raise LooperCliError(f"Cannot write model: {message or 'request rejected'}")
    log(payload.get("message") or "Model file written successfully")
    return 0


def _read_network_config(session: DeviceSession, interface: Optional[str]) -> dict:
    path = IP_CONFIG_ENDPOINT
    if interface:
        path = f"{path}?{urlencode({'interface': interface})}"
    payload = _device_json_get(session, path)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read IP configuration")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise LooperCliError("Invalid IP configuration response")
    selected = data.get("interface")
    if selected is None and "masterIp" in data and "slaveIp" in data:
        selected = "usb0"
    if selected != (interface or "usb0"):
        raise LooperCliError(
            f"The device did not return IP configuration for {interface or 'usb0'}"
        )
    return data


def network_show(args, session: DeviceSession) -> int:
    data = _read_network_config(session, args.interface)
    if data.get("interface"):
        is_ethernet = data["interface"] == "eth0"
        peer_label, peer_field = ("Gateway", "gateway") if is_ethernet else ("USB Host IP", "hostIp")
        entries = [
            ("Device Endpoint", session.ensure_resolved()),
            ("Interface", data["interface"]),
            ("Device IP", data.get("deviceIp", "unknown")),
            ("Netmask", data.get("netmask", "unknown")),
            (peer_label, data.get(peer_field, "unknown")),
            ("Live Addresses", ", ".join(data.get("liveAddresses") or []) or "none"),
            ("Link Status", data.get("linkStatus", "unknown")),
        ]
        _print_key_values("Network Configuration", entries)
        return 0
    _print_key_values(
        "Network Configuration",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Master IP", data.get("masterIp", "unknown")),
            ("Slave IP", data.get("slaveIp", "unknown")),
        ],
    )
    return 0


def _segment_to_ips(segment: str) -> tuple[str, str]:
    try:
        segment_value = int(segment)
    except ValueError as exc:
        raise LooperCliError(
            "Network segment must be an integer, for example 10 or 20"
        ) from exc
    if segment_value < 10 or segment_value > 250:
        raise LooperCliError("Network segment must be between 10 and 250")
    return f"169.254.{segment_value}.1", f"169.254.{segment_value}.2"


def network_set(args, session: DeviceSession) -> int:
    interface = args.interface or "usb0"
    is_ethernet = interface == "eth0"
    if is_ethernet:
        if not args.device_ip or not args.gateway:
            raise LooperCliError("For eth0, provide both --device-ip and --gateway")
        device_ip, peer_ip = args.device_ip, args.gateway
    elif args.gateway:
        raise LooperCliError("--gateway requires --interface eth0")
    elif args.segment is not None:
        if args.host_ip or args.slave_ip:
            raise LooperCliError("--segment already provides the USB host IP")
        device_ip, peer_ip = _segment_to_ips(args.segment)
    else:
        device_ip = args.device_ip or args.master_ip
        peer_ip = args.host_ip or args.slave_ip
        if not device_ip or not peer_ip:
            raise LooperCliError(
                "For USB, provide --segment or both --device-ip and --host-ip"
            )
    current = _read_network_config(session, args.interface)
    uses_interface_config = current.get("interface") is not None
    peer_field = "gateway" if is_ethernet else "hostIp"
    if uses_interface_config:
        config = {
            "interface": interface,
            "deviceIp": device_ip,
            "netmask": IP_SUBNET_MASK,
            peer_field: peer_ip,
        }
    else:
        config = {"masterIp": device_ip, "slaveIp": peer_ip}
    if not args.yes:
        answer = (
            input(
                f"Apply {interface} configuration deviceIp={device_ip} "
                f"{peer_field}={peer_ip}? [y/N]: "
            )
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    try:
        payload = _device_json_post(session, IP_CONFIG_ENDPOINT, config, timeout=90.0)
    except HTTPError:
        raise
    except (OSError, HTTPException, ValueError) as exc:
        raise LooperCliError(
            f"IP change could not be confirmed. Reconnect at {device_ip} "
            "and verify with network show."
        ) from exc
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"IP configuration update failed: {message}")
    if uses_interface_config and payload.get("applied") is not True:
        raise LooperCliError(
            payload.get("message") or f"IP change could not be confirmed for {interface}"
        )
    log(payload.get("message") or "IP configuration saved successfully")
    return 0


def dds_show(_args, session: DeviceSession) -> int:
    payload = _device_json_get(session, DDS_TYPE_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read DDS type")
    current_dds = (payload.get("data") or {}).get("ddsType", "unknown")
    _print_key_values(
        "DDS Configuration",
        [("Device Endpoint", session.ensure_resolved()), ("DDS Type", current_dds)],
    )
    return 0


def dds_set(args, session: DeviceSession) -> int:
    target = args.type
    if not args.yes:
        answer = (
            input(f"Apply DDS type '{target}'? The device may reboot. [y/N]: ")
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1
    payload = _device_json_post(session, DDS_TYPE_ENDPOINT, {"ddsType": target})
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"DDS type update failed: {message}")
    log(payload.get("message") or f"DDS type updated to {target}")
    return 0


def ros_domain_id_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, ROS_DOMAIN_ID_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read ROS domain ID")
    data = payload.get("data") or {}
    _print_key_values(
        "ROS Domain ID",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("ROS Domain ID", data.get("rosDomainId", "unknown")),
        ],
    )
    return 0


def ros_domain_id_set(args, session: DeviceSession) -> int:
    if args.ros_domain_id is None:
        raise LooperCliError("Provide --ros-domain-id value")
    if not args.yes:
        answer = (
            input(f"Set ROS_DOMAIN_ID to {args.ros_domain_id}? [y/N]: ")
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1
    payload = _device_json_post(
        session,
        ROS_DOMAIN_ID_ENDPOINT,
        {"rosDomainId": args.ros_domain_id},
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"ROS Domain ID update failed: {message}")
    log(payload.get("message") or f"ROS_DOMAIN_ID updated to {args.ros_domain_id}")
    return 0


def ros_topic_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, CAMERA_CONFIG_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read ROS topic config")
    data = payload.get("data") or {}
    _print_key_values(
        "ROS Topic Config",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Node Name", data.get("nodeName", "unknown")),
            ("Camera Namespace", data.get("cameraNamespace", "unknown")),
            ("Camera Name", data.get("cameraName", "unknown")),
        ],
    )
    return 0


def ros_topic_set(args, session: DeviceSession) -> int:
    if not args.node_name or not args.camera_namespace or not args.camera_name:
        raise LooperCliError(
            "Provide --node-name, --camera-namespace and --camera-name"
        )
    if not args.yes:
        answer = (
            input(
                f"Set ROS topic config node_name={args.node_name} "
                f"camera_namespace={args.camera_namespace} camera_name={args.camera_name}? [y/N]: "
            )
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1
    payload = _device_json_post(
        session,
        CAMERA_CONFIG_ENDPOINT,
        {
            "nodeName": args.node_name,
            "cameraNamespace": args.camera_namespace,
            "cameraName": args.camera_name,
        },
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"ROS topic config update failed: {message}")
    log(payload.get("message") or "ROS topic config updated successfully")
    return 0


def monitor_status(args, session: DeviceSession) -> int:
    payload = {
        "cpuMonitor": _device_json_get(session, CPU_MONITOR_ENDPOINT),
        "memoryMonitor": _device_json_get(session, MEMORY_MONITOR_ENDPOINT),
        "systemInfo": _device_json_get(session, SYSTEM_INFO_ENDPOINT),
        "ipConfig": _device_json_get(session, IP_CONFIG_ENDPOINT),
        "timeSyncSetting": _device_json_get(session, TIME_SYNC_SETTING_ENDPOINT),
        "deviceVersions": get_ota_device_versions(session),
    }
    if args.json:
        print_json(payload)
        return 0

    cpu_data = payload["cpuMonitor"] or {}
    memory_data = payload["memoryMonitor"] or {}
    system_data = payload["systemInfo"] or {}
    ip_data = (payload["ipConfig"] or {}).get("data") or {}
    time_sync_data = (payload["timeSyncSetting"] or {}).get("data") or {}
    version_data = payload["deviceVersions"] or {}
    _print_key_values(
        "System Monitor",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Average CPU", f"{cpu_data.get('average', 0):.2f}%"),
            ("Memory Usage", f"{memory_data.get('usage', 0):.2f}%"),
            ("Temperature", f"{system_data.get('temperature', 0):.1f}C"),
            ("Uptime", system_data.get("uptimeStr", "unknown")),
            ("Master IP", ip_data.get("masterIp", "unknown")),
            ("Time Sync", "success" if time_sync_data.get("synced") else "failed"),
            ("Time Sync Enable", "on" if time_sync_data.get("enabled") else "off"),
            ("softwareVersion", _display_version(version_data.get("softwareVersion"))),
            ("firewareVersion", _display_version(version_data.get("firewareVersion"))),
        ],
    )
    return 0


def system_time_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, SYSTEM_TIME_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    _print_key_values(
        "System Time",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Formatted", payload.get("formatted", "unknown")),
            ("Timestamp", payload.get("timestamp", "unknown")),
            ("Timestamp Nanos", payload.get("timestampNanos", "unknown")),
        ],
    )
    return 0


def time_sync_status(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, TIME_SYNC_SETTING_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read time sync status")
    if args.json:
        print_json(payload)
        return 0

    data = payload.get("data") or {}
    _print_key_values(
        "Time Synchronization",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Sync Status", "success" if data.get("synced") else "failed"),
            ("Enable Status", "on" if data.get("enabled") else "off"),
        ],
    )
    return 0


def time_sync_set_enabled(args, session: DeviceSession, enabled: bool) -> int:
    action = "enable" if enabled else "disable"
    if not args.yes:
        answer = (
            input(f"Proceed to {action} NTP time synchronization? [y/N]: ")
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    payload = _device_json_post(
        session,
        TIME_SYNC_SETTING_ENDPOINT,
        {"enabled": enabled},
        timeout=30.0,
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"Time sync setting update failed: {message}")

    data = payload.get("data") or {}
    log(payload.get("message") or "Time sync setting saved")
    _print_key_values(
        "Time Synchronization",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Sync Status", "success" if data.get("synced") else "failed"),
            ("Enable Status", "on" if data.get("enabled") else "off"),
        ],
    )
    return 0


def system_info_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, SYSTEM_INFO_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    _print_key_values(
        "System Info",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Temperature", f"{payload.get('temperature', 0):.1f}C"),
            ("Uptime Hours", payload.get("uptimeHours", "unknown")),
            ("Uptime", payload.get("uptimeStr", "unknown")),
        ],
    )
    return 0


def system_sync_time(args, session: DeviceSession) -> int:
    sample_count = args.samples
    interval_ms = args.interval_ms
    if sample_count < 1 or interval_ms < 0:
        raise LooperCliError(
            "--samples must be positive and --interval-ms must be nonnegative"
        )
    measurements = []
    log(f"Collecting {sample_count} latency samples")
    for measurement_id in range(sample_count):
        client_send_time = time.time_ns() // 1_000_000
        try:
            _device_json_post(
                session,
                TIME_SYNC_PING_ENDPOINT,
                {"clientTime": client_send_time, "measurementId": measurement_id},
                timeout=5.0,
            )
        except HTTPError as exc:
            exc.close()
        except (OSError, HTTPException, ValueError):
            pass
        else:
            client_recv_time = time.time_ns() // 1_000_000
            measurements.append({
                "clientSendTime": client_send_time,
                "clientRecvTime": client_recv_time,
                "rtt": client_recv_time - client_send_time,
            })
        if measurement_id < sample_count - 1:
            time.sleep(interval_ms / 1000.0)

    if not measurements:
        raise LooperCliError("All time synchronization ping requests failed")
    measurements.sort(key=lambda item: item["rtt"])
    selected_count = (len(measurements) + 1) // 2
    selected = measurements[:selected_count]
    rtts = [item["rtt"] for item in selected]
    min_rtt = rtts[0]
    median_rtt = rtts[len(rtts) // 2]
    avg_rtt = sum(rtts) / len(rtts)

    if not args.yes:
        answer = (
            input(
                f"Sync device time using median RTT {median_rtt} ms? [y/N]: "
            )
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    frontend_current_time_ms = time.time_ns() // 1_000_000
    target_time_ms = frontend_current_time_ms + (median_rtt + 1) // 2
    payload = _device_json_post(
        session,
        SET_TIME_V2_ENDPOINT,
        {
            "frontendCurrentTimeMs": frontend_current_time_ms,
            "targetTimeMs": target_time_ms,
            "minRTT": min_rtt,
            "medianRTT": median_rtt,
            "avgRTT": avg_rtt,
            "pingMeasurements": selected,
            "totalMeasurements": len(measurements),
            "qualityMeasurements": len(selected),
            "measurementMethod": "best-rtt-selection",
        },
        timeout=5.0,
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("error") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"Time sync failed: {message}")
    log(
        f"Device time synchronized successfully (min RTT {min_rtt} ms, median RTT {median_rtt:.1f} ms, samples {len(selected)}/{len(measurements)})"
    )
    return 0


def reboot_device(args, session: DeviceSession) -> int:
    if not args.yes:
        answer = input("Proceed with device reboot? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    return _post_control_action(session, REBOOT_ENDPOINT, "reboot the device")


def _post_control_action(session: DeviceSession, endpoint: str, action: str) -> int:
    try:
        payload = _device_json_post(session, endpoint, {})
    except HTTPError:
        raise
    except (OSError, HTTPException, ValueError) as exc:
        raise LooperCliError(
            f"Could not confirm the request to {action}. Check the device state before trying again."
        ) from exc
    if not isinstance(payload, dict) or not payload.get("success"):
        message = payload.get("message") if isinstance(payload, dict) else None
        raise LooperCliError(f"Failed to {action}: {message or 'request rejected'}")
    log(payload.get("message") or f"Device accepted the request to {action}")
    return 0


def insightfull_start(_arg, session: DeviceSession) -> int:
    return _post_control_action(session, INSIGHT_START_ENDPOINT, "start insightfull")


def insightfull_pause(_arg, session: DeviceSession) -> int:
    for endpoint in INSIGHT_PAUSE_ENDPOINT_CANDIDATES:
        try:
            return _post_control_action(session, endpoint, "pause insightfull")
        except HTTPError as exc:
            if exc.code != 404:
                raise
            exc.close()
    raise LooperCliError("The device does not expose a pause endpoint")


def insightfull_stop(_arg, session: DeviceSession) -> int:
    return _post_control_action(session, INSIGHT_STOP_ENDPOINT, "stop insightfull")


def system_recovery(args, session: DeviceSession) -> int:
    mode = str(args.mode or "").strip().lower()
    if mode not in {"shallow", "deep"}:
        raise LooperCliError("Recovery mode must be either 'shallow' or 'deep'")

    if mode == "shallow":
        description = "restore the initial state of the current version"
    else:
        description = "delete all software and require OTA upgrade again"

    if not args.yes:
        answer = (
            input(f"Proceed with {mode} recovery and {description}? [y/N]: ")
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    device_base_url = session.ensure_resolved()
    log(f"Resolved device endpoint: {device_base_url}")
    log(f"Recovery mode: {mode}")

    ws_url = urljoin(device_base_url, "/api/ota/ws").replace("http://", "ws://")
    log_streamer = DeviceLogStreamer(ws_url)
    log_streamer.start()
    try:
        payload = _device_json_post(
            session,
            SYSTEM_RECOVERY_ENDPOINT,
            {"mode": mode},
            timeout=30.0,
        )
        if isinstance(payload, dict) and not payload.get("success", True):
            raise LooperCliError(
                f"{mode} recovery request failed: {payload.get('message') or 'request rejected'}"
            )

        message = payload.get("message") if isinstance(payload, dict) else None
        log(message or f"{mode} recovery started successfully")
        watch_seconds = max(int(getattr(args, "watch_seconds", 6000) or 0), 0)
        if watch_seconds > 0:
            log(f"Watching device logs for {watch_seconds}s")
            time.sleep(watch_seconds)
    finally:
        log_streamer.stop()
    return 0


def calibration_restore(args, session: DeviceSession) -> int:
    if not args.yes:
        answer = input(
            "Proceed with restoring calibration backup files? [y/N]: "
        ).strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    payload = _device_json_post(session, RESTORE_ENDPOINT, {}, timeout=30.0)
    if isinstance(payload, dict) and not payload.get("success", True):
        raise LooperCliError(
            f"Calibration restore failed: {payload.get('message') or 'request rejected'}"
        )

    message = payload.get("message") if isinstance(payload, dict) else None
    log(message or "Calibration restore completed successfully")
    return 0


def _read_stereo_format(session: DeviceSession) -> dict:
    payload = _device_json_get(session, STEREO_FORMAT_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read stereo camera config")
    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("format"), str) or not data["format"]:
        raise LooperCliError("Invalid stereo camera format response")
    return payload


def camera_stereo_show(args, session: DeviceSession) -> int:
    payload = _read_stereo_format(session)
    if args.json:
        print_json(payload)
        return 0

    current = payload["data"]
    entries = [
        ("Device Endpoint", session.ensure_resolved()),
        ("Current Option", current["format"]),
    ]
    if isinstance(current.get("hdr"), bool):
        entries.append(("HDR", "on" if current["hdr"] else "off"))
    _print_key_values("Stereo Camera Config", entries)
    return 0


def _stereo_options(session: DeviceSession) -> tuple[str, list[str]]:
    payload = _device_json_get(session, STEREO_CONFIG_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read stereo camera options")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise LooperCliError("Invalid stereo camera options response")

    options: dict[str, None] = {}
    for source in data.get("input_sources") or []:
        for support in source.get("support_formats") or []:
            codec = (support.get("format") or "").lower()
            for config in support.get("configurations") or []:
                resolution = config.get("output_resolution")
                fps = config.get("fps")
                if codec and resolution and fps:
                    options[f"{codec} {resolution} {fps}fps"] = None
    if not options:
        raise LooperCliError("The device returned no stereo camera formats")
    return data.get("sensor_name", ""), list(options)


def camera_stereo_list(_args, session: DeviceSession) -> int:
    _, options = _stereo_options(session)
    print(PRODUCT_NAME)
    print("Stereo Camera Options")
    for index, option in enumerate(options, 1):
        print(f"{index}. {option}")
    return 0


def camera_stereo_set(args, session: DeviceSession) -> int:
    requested_format = args.option if args.option is not None else args.fps
    if requested_format is None and args.hdr is None:
        raise LooperCliError("Provide --option, --fps or --hdr")
    current = _read_stereo_format(session)["data"]
    sensor, options = _stereo_options(session)

    requested = requested_format if requested_format is not None else current["format"]
    requested = " ".join(requested.lower().split())
    fps_match = re.fullmatch(r"(\d+)\s*(?:fps)?", requested)
    if fps_match:
        fps = fps_match[1]
        matches = [option for option in options if option.endswith(f" {fps}fps")]
        if len(matches) > 1:
            raise LooperCliError(
                f"{fps}fps matches multiple formats. Use --option with one of: {', '.join(matches)}"
            )
        option = matches[0] if matches else None
    else:
        option = next((value for value in options if value.lower() == requested), None)
    if option is None:
        raise LooperCliError("Unknown stereo format. Use a format from 'camera stereo list'")

    config: dict[str, object] = {"format": option}
    if isinstance(current.get("hdr"), bool):
        codec, resolution, rate = option.rsplit(" ", 2)
        hdr_format = f"{codec} {resolution} 30fps"
        hdr_supported = (
            sensor == "sc132gs" and resolution in {"1088x1280", "544x640", "640x480"}
            and hdr_format in options
        )
        if args.hdr == "on":
            if not hdr_supported or (requested_format is not None and rate != "30fps"):
                raise LooperCliError("HDR requires a supported 30fps stereo format")
            config["format"] = hdr_format
            config["hdr"] = True
        elif args.hdr == "off":
            config["hdr"] = False
        else:
            config["hdr"] = current["hdr"] and hdr_supported and rate == "30fps"
    elif args.hdr is not None:
        raise LooperCliError("The device does not expose a stereo HDR setting")

    if not args.yes:
        detail = config["format"]
        if "hdr" in config:
            detail = f"{detail} (HDR {'on' if config['hdr'] else 'off'})"
        answer = input(f"Set stereo camera format to {detail}? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    payload = _device_json_post(
        session,
        STEREO_FORMAT_ENDPOINT,
        config,
        timeout=30.0,
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = payload.get("message") if isinstance(payload, dict) else None
        raise LooperCliError(f"Stereo camera config update failed: {message or 'request rejected'}")
    log(payload.get("message") or f"Stereo camera config set to {config['format']}")
    return 0


def camera_central_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, CAMERA_FORMAT_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success", True):
        raise LooperCliError("Failed to read central camera config")

    data = payload.get("data") or {}
    format_value = data.get("format") or "unknown"

    if args.json:
        print_json(payload)
        return 0

    _print_key_values(
        "Central Camera Config",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Current Option", format_value),
        ],
    )
    return 0


def camera_central_list(_args, session: DeviceSession) -> int:
    payload = _device_json_get(session, CAMERA_FORMAT_OPTIONS_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success", True):
        raise LooperCliError("Failed to read central camera options")

    data = payload.get("data") or {}
    options = data.get("options") or []
    if not isinstance(options, list):
        raise LooperCliError("Central camera options payload is invalid")

    print(PRODUCT_NAME)
    print("Central Camera Options")
    for index, option in enumerate(options, 1):
        print(f"{index}. {option}")
    return 0


def camera_central_set(args, session: DeviceSession) -> int:
    option = normalize_central_camera_option(args.option or "")
    if not option:
        raise LooperCliError("Provide --option")

    options_payload = _device_json_get(session, CAMERA_FORMAT_OPTIONS_ENDPOINT)
    if isinstance(options_payload, dict) and options_payload.get("success"):
        data = options_payload.get("data") or {}
        options = data.get("options") or []
        if isinstance(options, list) and option not in options:
            raise LooperCliError(
                "Invalid central camera option. Use one of the values returned by 'camera central-camera list'"
            )

    if not args.yes:
        answer = input(f"Set central camera format to {option}? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    payload = _device_json_post(
        session,
        CAMERA_FORMAT_ENDPOINT,
        {"format": option},
        timeout=30.0,
    )
    if isinstance(payload, dict) and not payload.get("success", True):
        raise LooperCliError(
            f"Central camera config update failed: {payload.get('message') or 'request rejected'}"
        )
    message = payload.get("message") if isinstance(payload, dict) else None
    log(message or f"Central camera config set to {option}")
    return 0


def camera_fps(args, session: DeviceSession) -> int:
    if args.fps:
        if args.fps not in {"20", "30", "40", "50"}:
            raise LooperCliError("Invalid fps. Supported values are 20, 30, 40, or 50")
        if not args.yes:
            answer = input(
                f"Set camera FPS to {args.fps}? [y/N]: "
            ).strip().lower()
            if answer not in {"y", "yes"}:
                log("Aborted by user")
                return 1

        payload = _device_json_post(
            session,
            CAMERA_FPS_ENDPOINT,
            {"fps": args.fps},
            timeout=30.0,
        )
        if isinstance(payload, dict) and not payload.get("success", True):
            raise LooperCliError(
                f"Camera FPS update failed: {payload.get('message') or 'request rejected'}"
            )
        message = payload.get("message") if isinstance(payload, dict) else None
        log(message or f"Camera FPS set to {args.fps}")
        return 0

    payload = _device_json_get(session, CAMERA_FPS_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success", True):
        raise LooperCliError("Failed to read camera FPS")

    data = payload.get("data") or {}
    fps_value = data.get("fps") or "unknown"

    if args.json:
        print_json(payload)
        return 0

    _print_key_values(
        "Camera FPS",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Current FPS", fps_value),
        ],
    )
    return 0


def deep_flow_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, DEEP_FLOW_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success", True):
        raise LooperCliError("Failed to read deep flow status")

    if args.json:
        print_json(payload)
        return 0

    data = payload.get("data") or {}
    if "enabled" in data:
        state = "on" if data.get("enabled") else "off"
    else:
        # Some firmware returns success without echoing the stored state.
        state = "unknown"

    _print_key_values(
        "Deep Flow",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Deep Flow", state),
        ],
    )
    return 0


def perception_engine_set(args, session: DeviceSession) -> int:
    mode = args.mode
    if not args.yes:
        answer = input(f"Set perception_engine to {mode}? [y/N]: ").strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    def read_mode():
        response = _device_json_get(session, DEEP_FLOW_ENDPOINT)
        if isinstance(response, dict) and response.get("success"):
            data = response.get("data")
            if isinstance(data, dict):
                value = data.get("perception_engine")
                if value in ("none", "depth", "detection", "both"):
                    return value
        raise LooperCliError("Device did not return a recognized perception_engine mode")

    current = read_mode()
    for feature, endpoint in (("detection", MODEL_SETTING_ENDPOINT), ("depth", DEEP_FLOW_ENDPOINT)):
        enabled = mode in (feature, "both")
        if (current in (feature, "both")) == enabled:
            continue
        response = _device_json_post(session, endpoint, {"enabled": enabled}, timeout=30.0)
        if not isinstance(response, dict) or not response.get("success"):
            raise LooperCliError(f"Failed to update {feature} while setting perception_engine to {mode}")

    actual = read_mode()
    if actual != mode:
        raise LooperCliError(f"Requested perception_engine={mode}, device reports {actual}. Check device firmware.")
    log(f"perception_engine={actual}")
    return 0


def deep_flow_set(args, session: DeviceSession, enabled: bool) -> int:
    action = "enable" if enabled else "disable"
    if not args.yes:
        answer = (
            input(f"Proceed to {action} deep flow? [y/N]: ").strip().lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    payload = _device_json_post(
        session,
        DEEP_FLOW_ENDPOINT,
        {"enabled": enabled},
        timeout=30.0,
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"Deep flow update failed: {message}")
    log(payload.get("message") or f"Deep flow {action}d successfully")
    return 0


def hand_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, HAND_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read hand detection configuration")
    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("enable_hand"), bool):
        raise LooperCliError("Invalid hand detection configuration response")
    if args.json:
        print_json(payload)
        return 0
    _print_key_values(
        "Ego Hand Detection Configuration",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("enable_hand", "true" if data["enable_hand"] else "false"),
        ],
    )
    return 0


def hand_set(args, session: DeviceSession, enabled: bool) -> int:
    action = "enable" if enabled else "disable"
    if not args.yes:
        answer = input(
            f"Proceed to {action} hand detection? The camera service will restart. [y/N]: "
        ).strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1
    payload = _device_json_post(
        session, HAND_ENDPOINT, {"enable_hand": enabled}, timeout=60.0
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = payload.get("message") if isinstance(payload, dict) else "request failed"
        raise LooperCliError(f"Hand detection update failed: {message}")
    log(payload.get("message") or "Hand detection configuration updated")
    return 0


def model_setting_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, MODEL_SETTING_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read model settings")

    data = payload.get("data") or {}
    enabled = bool(data.get("enabled"))
    label_name = data.get("labelName") or "object"
    current_model = data.get("currentModel") or "--"

    _print_key_values(
        "Model Settings",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Enabled", "on" if enabled else "off"),
            ("Label Name", label_name),
            ("Current Model", current_model),
        ],
    )
    return 0


def model_setting_set(args, session: DeviceSession) -> int:
    payload: dict[str, object] = {}
    if args.enable:
        payload["enabled"] = True
    elif args.disable:
        payload["enabled"] = False

    if args.label_name is not None:
        payload["labelName"] = args.label_name

    if not payload:
        raise LooperCliError(
            "Provide at least one of --enable, --disable, or --label-name"
        )

    if not args.yes:
        summary = []
        if "enabled" in payload:
            summary.append("enabled" if payload["enabled"] else "disabled")
        if args.label_name is not None:
            summary.append(f"labelName={args.label_name}")
        answer = input(
            f"Apply model setting update ({', '.join(summary)})? [y/N]: "
        ).strip().lower()
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    response = _device_json_post(session, MODEL_SETTING_ENDPOINT, payload, timeout=30.0)
    if not isinstance(response, dict) or not response.get("success"):
        message = response.get("message") if isinstance(response, dict) else "request failed"
        raise LooperCliError(f"Model settings update failed: {message}")

    if args.json:
        print_json(response)
        return 0

    log(response.get("message") or "Model settings updated successfully")
    return 0


def sensor_vio_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, SENSOR_VIO_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    data = _settings_data(payload, "Failed to read VIO setting")
    if data.get("supported") is not True:
        state = "unavailable"
    else:
        enable_vio = data.get("enable_vio")
        if not isinstance(enable_vio, bool):
            raise LooperCliError("Invalid VIO setting response")
        state = "on" if enable_vio else "off"
    _print_key_values(
        "Sensor VIO",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Enable VIO", state),
        ],
    )
    return 0


def sensor_vio_set(args, session: DeviceSession, enabled: bool) -> int:
    action = "enable" if enabled else "disable"
    if not args.yes:
        answer = (
            input(f"Proceed to {action} VIO? [y/N]: ").strip().lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    try:
        payload = _device_json_post(
            session,
            SENSOR_VIO_ENDPOINT,
            {"enable_vio": enabled},
            timeout=30.0,
        )
    except HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        message = None
        if body:
            try:
                error_payload = json.loads(body)
                if isinstance(error_payload, dict):
                    message = error_payload.get("message")
            except json.JSONDecodeError:
                message = body
        exc.close()
        raise LooperCliError(
            f"VIO setting update failed: {message or exc.reason}"
        ) from exc
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"VIO setting update failed: {message}")
    actual = (payload.get("data") or {}).get("enable_vio")
    if isinstance(actual, bool) and actual != enabled:
        raise LooperCliError(f"Requested enable_vio={enabled}, device reports {actual}")
    log(payload.get("message") or f"VIO {action}d successfully")
    return 0


def sensor_pose_cov_show(args, session: DeviceSession) -> int:
    payload = _device_json_get(session, SENSOR_POSE_COV_ENDPOINT)
    if args.json:
        print_json(payload)
        return 0
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read sensor pose covariance setting")
    data = payload.get("data") or {}
    publish_pose_cov = data.get("publish_pose_cov")
    state = "on" if publish_pose_cov else "off"
    _print_key_values(
        "Sensor Pose Covariance",
        [
            ("Device Endpoint", session.ensure_resolved()),
            ("Publish Pose Cov", state),
        ],
    )
    return 0


def sensor_pose_cov_set(args, session: DeviceSession, enabled: bool) -> int:
    action = "enable" if enabled else "disable"
    if not args.yes:
        answer = (
            input(f"Proceed to {action} sensor pose covariance? [y/N]: ")
            .strip()
            .lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1

    payload = _device_json_post(
        session,
        SENSOR_POSE_COV_ENDPOINT,
        {"publish_pose_cov": enabled},
        timeout=30.0,
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"Sensor pose covariance update failed: {message}")
    log(payload.get("message") or f"Sensor pose covariance {action}d successfully")
    return 0


def calibration_status(_args, session: DeviceSession) -> int:
    payload = _device_json_get(session, CALIBRATION_MODE_ENDPOINT)
    if not isinstance(payload, dict) or not payload.get("success"):
        raise LooperCliError("Failed to read calibration mode status")
    current_mode = bool((payload.get("data") or {}).get("calibrationMode", False))
    print(PRODUCT_NAME)
    print(f"Device Endpoint   : {session.ensure_resolved()}")
    print(f"Calibration Mode : {'enabled' if current_mode else 'disabled'}")
    return 0


def calibration_set_mode(args, session: DeviceSession, enabled: bool) -> int:
    mode_name = "enable" if enabled else "disable"
    if not args.yes:
        answer = (
            input(f"Proceed with calibration mode {mode_name}? [y/N]: ").strip().lower()
        )
        if answer not in {"y", "yes"}:
            log("Aborted by user")
            return 1
    payload = _device_json_post(
        session, CALIBRATION_MODE_ENDPOINT, {"action": mode_name}
    )
    if not isinstance(payload, dict) or not payload.get("success"):
        message = (
            payload.get("message") if isinstance(payload, dict) else "request failed"
        )
        raise LooperCliError(f"Calibration mode update failed: {message}")
    log(payload.get("message") or f"Calibration mode {mode_name}d successfully")
    return 0


def _build_multipart_body(file_path: str, field_name: str = "file"):
    boundary = f"----LooperCliBoundary{os.getpid()}"
    file_name = os.path.basename(file_path)
    with open(file_path, "rb") as handle:
        file_bytes = handle.read()
    parts = [
        f"--{boundary}\r\n".encode("utf-8"),
        (
            f'Content-Disposition: form-data; name="{field_name}"; filename="{file_name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8"),
        file_bytes,
        b"\r\n",
        f"--{boundary}--\r\n".encode("utf-8"),
    ]
    return boundary, b"".join(parts)


def calibration_upload(args, session: DeviceSession) -> int:
    if not os.path.exists(args.file):
        raise LooperCliError(f"Calibration file not found: {args.file}")

    path = CALIBRATION_UPLOAD_ENDPOINT if args.endpoint is None else args.endpoint
    if not path.startswith("/") or path.startswith("//"):
        raise LooperCliError("--endpoint must be an absolute API path on the device")
    boundary, body = _build_multipart_body(args.file)
    request = Request(
        _device_url(session, path),
        data=body,
        headers=build_headers(
            {"Content-Type": f"multipart/form-data; boundary={boundary}"}
        ),
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            raw = response.read().decode("utf-8", "replace")
    except HTTPError:
        raise
    except (OSError, HTTPException) as exc:
        raise LooperCliError(
            "Could not confirm the calibration upload. Check the device before uploading again."
        ) from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = raw
    if isinstance(payload, dict):
        message = payload.get("message")
        if not payload.get("success", True):
            raise LooperCliError(f"Calibration upload failed: {message or 'request rejected'}")
    else:
        message = raw
    log(message or f"Calibration file uploaded successfully via {path}")
    return 0


def _build_system_snapshot(session: DeviceSession) -> dict:
    return {
        "deviceEndpoint": session.ensure_resolved(),
        "version": session.ensure_version(),
        "systemTime": _device_json_get(session, "/api/system-time"),
        "timeSyncSetting": _device_json_get(session, TIME_SYNC_SETTING_ENDPOINT),
        "ipConfig": _device_json_get(session, "/api/ip-config"),
        "ddsType": _device_json_get(session, "/api/dds-type"),
        "calibrationMode": _device_json_get(session, CALIBRATION_MODE_ENDPOINT),
        "cpuMonitor": _device_json_get(session, "/api/cpu-monitor"),
        "memoryMonitor": _device_json_get(session, "/api/memory-monitor"),
        "systemInfo": _device_json_get(session, "/api/system-info"),
    }


def fetch_logs(args, session: DeviceSession) -> int:
    errors = []
    custom_candidates = [args.endpoint] if args.endpoint else []
    candidates = [path for path in custom_candidates + LOG_DOWNLOAD_CANDIDATES if path]
    for path in candidates:
        try:
            data = http_get_bytes(_device_url(session, path), timeout=120)
            if data:
                if args.output:
                    with open(args.output, "wb") as handle:
                        handle.write(data)
                    log(f"System logs written to {args.output}")
                else:
                    try:
                        print(data.decode("utf-8"), end="")
                    except UnicodeDecodeError:
                        raise LooperCliError(
                            "Binary log content received. Re-run with --output to save the file."
                        )
                return 0
        except HTTPError as exc:
            if exc.code == 404:
                continue
            message = exc.read().decode("utf-8", "replace")
            errors.append(f"{path}: HTTP {exc.code} {message or exc.reason}")
        except (URLError, OSError, TimeoutError) as exc:
            errors.append(f"{path}: {exc}")

    snapshot = _build_system_snapshot(session)
    output = json.dumps(snapshot, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(output + "\n")
        log(
            f"No native log download endpoint was detected; wrote diagnostic snapshot to {args.output}"
        )
    else:
        print(output)
        log(
            "No native log download endpoint was detected; emitted a diagnostic system snapshot instead"
        )
    return 0
