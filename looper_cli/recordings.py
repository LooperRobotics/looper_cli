"""Client for the device export and cloud APIs used by Data Upload."""

import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
import time
from contextlib import contextmanager
from getpass import getpass
from http.client import HTTPException
from pathlib import Path
from threading import Event, Thread
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from looper_cli.device import DeviceSession, print_json
from looper_cli.errors import LooperCliError
from looper_cli.http import build_headers
from looper_cli.output import log

PART_LIMIT = 16 * 1024 * 1024
EXPORT_PATH = "/api/export/v1"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _SignedUploadRequest(Request):
    def add_unredirected_header(self, key, value):
        # urllib adds a form content type to binary bodies unless one was supplied.
        # Preserve the headers returned by the signing API.
        if key.lower() != "content-type":
            super().add_unredirected_header(key, value)


_DEVICE_HTTP = build_opener(ProxyHandler({}), _NoRedirect())
_CLOUD_HTTP = build_opener(_NoRedirect())


def _request(opener, url, label, *, method="GET", headers=None, body=None, limit=PART_LIMIT, timeout=60):
    try:
        request_type = _SignedUploadRequest if method == "PUT" else Request
        request = request_type(url, headers=build_headers(headers), data=body, method=method)
        with opener.open(request, timeout=timeout) as response:
            content = response.read(limit + 1)
            if len(content) > limit:
                raise LooperCliError(f"{label} response exceeds the size limit")
            return response.status, response.headers, content
    except HTTPError as error:
        # Error bodies can contain credentials or a signed object URL.
        error.close()
        raise LooperCliError(f"{label} failed (HTTP {error.code})") from None
    except (OSError, HTTPException, ValueError):
        raise LooperCliError(f"{label} did not return a usable response") from None


def _json_result(content: bytes, label: str) -> dict:
    try:
        data = json.loads(content)
    except (UnicodeError, ValueError):
        raise LooperCliError(f"{label} returned invalid JSON") from None
    if not isinstance(data, dict):
        raise LooperCliError(f"{label} returned invalid data")
    return data


def _json_request(opener, url, label, *, headers=None, values=None, timeout=60) -> dict:
    headers = dict(headers or {})
    method, body = "GET", None
    if values is not None:
        method, body = "POST", json.dumps(values).encode("utf-8")
        headers["Content-Type"] = "application/json"
    _, _, response = _request(opener, url, label, method=method, headers=headers, body=body, timeout=timeout)
    return _json_result(response, label)


def _url(value: str, label: str, *, loopback_http=False):
    try:
        url = urlsplit(value)
        if (
            not url.hostname or url.username is not None or url.password is not None or url.fragment
            or (url.scheme != "https" and not (loopback_http and url.scheme == "http" and url.hostname == "127.0.0.1"))
            or any(ord(character) < 33 or ord(character) == 127 for character in value)
        ):
            raise ValueError
        _ = url.port
    except (AttributeError, TypeError, ValueError):
        raise LooperCliError(f"{label} must be a valid HTTPS URL") from None
    return url


def _safe_component(value) -> bool:
    return (
        isinstance(value, str) and bool(value) and value not in {".", ".."}
        and not any(character in "/\\" or ord(character) < 32 or ord(character) == 127 for character in value)
    )


class _Cloud:
    def __init__(self, device):
        label = "Data Upload configuration"
        config = _json_request(_DEVICE_HTTP, device.base + "/data-upload/device-config.json", label, timeout=15)
        self.allow_loopback = urlsplit(device.base).hostname == "127.0.0.1"
        origin = _url(config.get("cloudOrigin", ""), label, loopback_http=self.allow_loopback)
        prefix = config.get("apiPrefix", "")
        if origin.path not in ("", "/") or origin.query or not isinstance(prefix, str) or not re.fullmatch(r"(/[A-Za-z0-9_-]+)*", prefix):
            raise LooperCliError("Invalid Data Upload cloud address or API prefix")
        self.base = f"{origin.scheme}://{origin.netloc}{prefix}"
        self.token = None

    def request(self, path, values=None, *, timeout=20):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else None
        return _json_request(_CLOUD_HTTP, self.base + path, f"Cloud {path}", headers=headers, values=values, timeout=timeout)

    def authorize(self):
        grant = self.request("/api/auth/device/start", {})
        device_code, user_code = grant.get("device_code"), grant.get("user_code")
        interval, duration = grant.get("interval"), grant.get("expires_in")
        if (
            not isinstance(device_code, str) or not device_code or not isinstance(user_code, str)
            or not re.fullmatch(r"[A-Za-z0-9-]+", user_code)
            or type(interval) is not int or type(duration) is not int or not 0 < interval < duration
        ):
            raise LooperCliError("The cloud returned an invalid authorization request")
        link = grant.get("verification_uri_complete", "")
        _url(link, "Authorization page", loopback_http=self.allow_loopback)
        print(f"Open the authorization page: {link}\nDevice code: {user_code}", file=sys.stderr, flush=True)
        deadline = time.monotonic() + duration
        while time.monotonic() + interval < deadline:
            time.sleep(interval)
            result = self.request("/api/auth/device/token", {"device_code": device_code}, timeout=15)
            if result.get("status") != "authorized":
                continue
            token = result.get("access_token")
            if not isinstance(token, str) or not token or any(ord(character) < 33 or ord(character) == 127 for character in token):
                raise LooperCliError("The cloud returned an invalid access token")
            self.token = token
            permissions = self.request("/api/config").get("permissions")
            if not isinstance(permissions, dict) or permissions.get("upload") is not True:
                raise LooperCliError("Data Upload is not enabled for the authorized Looper account")
            return
        raise LooperCliError("Authorization expired. Run the command again to request a new code.")

    def upload_part(self, signed: dict, data: bytes):
        target = signed.get("url", "")
        _url(target, "Upload destination", loopback_http=self.allow_loopback)
        headers = signed.get("headers", {})
        if not isinstance(headers, dict) or not all(isinstance(name, str) and isinstance(value, str) for name, value in headers.items()):
            raise LooperCliError("The cloud returned invalid upload headers")
        # Only the signed headers go to storage. The Looper bearer token stays on the cloud API.
        _request(_CLOUD_HTTP, target, "Upload part", method="PUT", headers=headers, body=data, timeout=120)


class _RecordingDevice:
    def __init__(self, session: DeviceSession):
        if not session.configured_base_url:
            raise LooperCliError("Specify the recording device with --device-base-url")
        self.base = session.ensure_resolved()
        url = urlsplit(self.base)
        if url.path or url.username is not None or url.password is not None:
            raise LooperCliError("Use the device origin without a path or credentials for recordings")
        self.headers = {"X-Looper-Client": "upload", "Origin": self.base}
        self.transfer_id = secrets.token_hex(16)
        self.device_id = None

    def pair(self, prompt_code: bool):
        info = _json_request(_DEVICE_HTTP, self.base + EXPORT_PATH + "/info", "Device export", headers=self.headers, timeout=15)
        device_id = info.get("deviceId")
        if info.get("protocol") != 1 or info.get("local") is not True or not isinstance(device_id, str) or not device_id:
            raise LooperCliError("This device does not expose the local recording export protocol")
        code = getpass("Device pairing code: ").strip() if prompt_code else ""
        auth = _json_request(
            _DEVICE_HTTP, self.base + EXPORT_PATH + "/pair", "Device pairing",
            headers=self.headers, values={"code": code}, timeout=15,
        )
        token = auth.get("token")
        if auth.get("deviceId") != device_id or not isinstance(token, str) or not token or any(ord(character) < 33 or ord(character) == 127 for character in token):
            raise LooperCliError("The device returned an invalid pairing response")
        self.device_id = device_id
        self.headers["Authorization"] = f"Bearer {token}"
        if info.get("leaseOwners") is True:
            self.headers["X-Looper-Transfer"] = self.transfer_id

    def recordings(self) -> dict:
        result = _json_request(_DEVICE_HTTP, self.base + EXPORT_PATH + "/recordings", "Recording list", headers=self.headers)
        sessions = result.get("sessions")
        if not isinstance(sessions, list):
            raise LooperCliError("The device returned an invalid recording list")
        for session in sessions:
            if (
                not isinstance(session, dict) or session.get("deviceId") != self.device_id
                or not _safe_component(session.get("id")) or not _safe_component(session.get("revision"))
                or '"' in session["revision"] or not isinstance(session.get("files"), list)
            ):
                raise LooperCliError("The device returned an invalid recording manifest")
            names = set()
            for file in session["files"]:
                if (
                    not isinstance(file, dict) or not _safe_component(file.get("name"))
                    or type(file.get("bytes")) is not int or file["bytes"] < 0 or file["name"] in names
                ):
                    raise LooperCliError("The device returned an invalid recording file")
                names.add(file["name"])
        return result

    def recording(self, recording_id: str) -> dict:
        for session in self.recordings()["sessions"]:
            if session["id"] == recording_id:
                return session
        raise LooperCliError("Recording was not found. Refresh with 'recordings list'.")

    def _lease(self, action: str, timeout: float):
        _request(
            _DEVICE_HTTP, self.base + EXPORT_PATH + "/lease", f"Device transfer lease ({action})",
            method="POST", headers={**self.headers, "Content-Type": "application/json"},
            body=json.dumps({"action": action}).encode("utf-8"), timeout=timeout,
        )

    @contextmanager
    def transfer(self):
        self._lease("acquire", 60)
        stop = Event()

        def renew():
            while not stop.wait(20):
                try:
                    self._lease("renew", 5)
                except LooperCliError:
                    # The next read checks the lease on the device.
                    continue

        worker = Thread(target=renew, daemon=True)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()
            try:
                self._lease("release", 2)
            except LooperCliError:
                pass  # The lease also expires on the device.

    def read_part(self, session: dict, file: dict, offset: int, length: int) -> bytes:
        end = offset + length - 1
        revision = f'"{session["revision"]}"'
        path = f"/recordings/{quote(session['id'], safe='')}/files/{quote(file['name'], safe='')}"
        status, headers, content = _request(
            _DEVICE_HTTP, self.base + EXPORT_PATH + path, "Recording file",
            headers={**self.headers, "Range": f"bytes={offset}-{end}", "If-Match": revision},
            limit=length,
        )
        if (
            status != 206 or headers.get("ETag") != revision or len(content) != length
            or headers.get("Content-Range") != f"bytes {offset}-{end}/{file['bytes']}"
            or hashlib.sha256(content).hexdigest() != headers.get("X-Chunk-SHA256")
        ):
            raise LooperCliError("Recording changed or part verification failed. Refresh and retry.")
        return content


@contextmanager
def _connect(device, cloud, prompt_code):
    try:
        cloud.authorize()
        device.pair(prompt_code)
        yield
    finally:
        if cloud.token:
            try:
                cloud.request("/api/logout", {}, timeout=3)
            except LooperCliError:
                pass  # The authorization is short-lived and stored only in memory.


def recording_list(args, session: DeviceSession) -> int:
    device = _RecordingDevice(session)
    with _connect(device, _Cloud(device), args.prompt_pair_code):
        result = device.recordings()
    if args.json:
        print_json(result)
    else:
        for recording in result["sessions"]:
            print(recording["id"])
            for file in recording["files"]:
                print(f"  {file['name']} ({file['bytes']} bytes)")
        if not result["sessions"]:
            print("No recordings found")
    return 0


def recording_download(args, session: DeviceSession) -> int:
    target = Path(args.output).expanduser()
    if os.path.lexists(target):
        raise LooperCliError(f"Output already exists: {target}")
    device = _RecordingDevice(session)
    with _connect(device, _Cloud(device), args.prompt_pair_code):
        recording = device.recording(args.recording_id)
        file = next((item for item in recording["files"] if item["name"] == args.file), None)
        if file is None:
            raise LooperCliError("File was not found in the recording. Refresh with 'recordings list'.")
        try:
            with tempfile.TemporaryDirectory(prefix=".looper-recording-", dir=target.parent) as directory:
                partial = Path(directory) / "download"
                with partial.open("wb") as output, device.transfer():
                    for offset in range(0, file["bytes"], PART_LIMIT):
                        output.write(device.read_part(recording, file, offset, min(PART_LIMIT, file["bytes"] - offset)))
                # Publish the verified file atomically without overwriting a concurrent download.
                os.link(partial, target)
        except OSError as error:
            raise LooperCliError(f"Could not save {target}: {error.strerror or error}") from error
    log(f"Recording file saved to {target}")
    return 0


def _upload_recording(device: _RecordingDevice, cloud: _Cloud, recording: dict):
    endpoint = f"/api/uploads/{quote(recording['id'], safe='')}"
    plan = cloud.request("/api/uploads", recording, timeout=120)
    part_size, planned_files = plan.get("partSize"), plan.get("files")
    if type(part_size) is not int or not 0 < part_size <= PART_LIMIT or not isinstance(planned_files, list):
        raise LooperCliError("The cloud returned an invalid upload plan")
    source_files = {file["name"]: file["bytes"] for file in recording["files"]}
    planned_names = set()
    for file in planned_files:
        if (
            not isinstance(file, dict) or not _safe_component(file.get("name"))
            or type(file.get("bytes")) is not int or file["bytes"] != source_files.get(file["name"])
            or file["name"] in planned_names
        ):
            raise LooperCliError("The cloud upload plan does not match the device recording")
        planned_names.add(file["name"])
        if file.get("complete") is True:
            continue
        parts = file.get("parts")
        if not isinstance(parts, list) or any(not isinstance(part, dict) or type(part.get("number")) is not int for part in parts):
            raise LooperCliError("The cloud returned invalid uploaded parts")
        done = {part["number"] for part in parts}
        for number, offset in enumerate(range(0, source_files[file["name"]], part_size), start=1):
            if number in done:
                continue
            length = min(part_size, source_files[file["name"]] - offset)
            content = device.read_part(recording, file, offset, length)
            signed = cloud.request(endpoint + "/sign", {"file": file["name"], "partNumber": number}, timeout=120)
            cloud.upload_part(signed, content)
            log(f"Uploaded {file['name']} part {number}")
        cloud.request(endpoint + "/complete-file", {"file": file["name"]}, timeout=120)
    fresh = device.recording(recording["id"])
    if fresh["revision"] != recording["revision"]:
        raise LooperCliError("Recording changed. Processing was not submitted.")
    try:
        cloud.request(endpoint + "/complete", {}, timeout=120)
    except LooperCliError as error:
        raise LooperCliError(f"{error}. Check Data Upload in Web before submitting again.") from error


def recording_upload(args, session: DeviceSession) -> int:
    device = _RecordingDevice(session)
    cloud = _Cloud(device)
    if not _safe_component(args.recording_id):
        raise LooperCliError("Provide a valid recording ID")
    with _connect(device, cloud, args.prompt_pair_code):
        recording = device.recording(args.recording_id)
        if not args.yes and input(f"Upload {recording['id']} to {cloud.base}? [y/N]: ").strip().lower() not in {"y", "yes"}:
            log("Aborted by user")
            return 1
        with device.transfer():
            _upload_recording(device, cloud, recording)
    log("Upload complete. Processing queued.")
    return 0
