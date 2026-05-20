#!/usr/bin/env python3
"""SW media uploader URL relay with optional Litterbox fallback."""

from __future__ import annotations

import argparse
import getpass
import json
import mimetypes
import os
from pathlib import Path
import secrets
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


DEFAULT_CONFIG_FILE = "~/.config/sw-media-uploader/config.json"
DEFAULT_UPLOAD_URL = "http://123.56.255.86/upload"
DEFAULT_PUBLIC_BASE = "http://123.56.255.86/u"
DEFAULT_MAX_BYTES = 209_715_200
DEFAULT_FALLBACK = "auto"
DEFAULT_LITTERBOX_TIME = "24h"
LITTERBOX_URL = "https://litterbox.catbox.moe/resources/internals/api.php"


class RelayError(RuntimeError):
    def __init__(self, message: str, *, fallback_allowed: bool = False):
        super().__init__(message)
        self.fallback_allowed = fallback_allowed


def config_path(raw: str | None = None) -> Path:
    return Path(raw or os.environ.get("SW_MEDIA_UPLOADER_CONFIG") or DEFAULT_CONFIG_FILE).expanduser()


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_private(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def redact(value: str | None) -> str:
    return "present" if value else "missing"


def load_config(args: argparse.Namespace | None = None) -> tuple[dict[str, Any], Path]:
    path = config_path(getattr(args, "config", None) if args else None)
    config = read_json(path)
    return config, path


def merged_config(args: argparse.Namespace) -> tuple[dict[str, Any], Path]:
    config, path = load_config(args)
    merged = {
        "upload_url": config.get("upload_url") or DEFAULT_UPLOAD_URL,
        "public_base": config.get("public_base") or DEFAULT_PUBLIC_BASE,
        "token": config.get("token") or "",
        "max_bytes": int(config.get("max_bytes") or DEFAULT_MAX_BYTES),
        "temporary_fallback": (
            getattr(args, "temporary_relay_fallback", None)
            or config.get("temporary_fallback")
            or DEFAULT_FALLBACK
        ),
        "litterbox_time": (
            getattr(args, "litterbox_time", None)
            or config.get("litterbox_time")
            or DEFAULT_LITTERBOX_TIME
        ),
    }
    return merged, path


def multipart_body(fields: dict[str, str], file_field: str, file_path: Path) -> tuple[bytes, str]:
    boundary = "----codexrelay" + secrets.token_hex(12)
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")

    mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.append(f"--{boundary}\r\n".encode("utf-8"))
    chunks.append(
        (
            f'Content-Disposition: form-data; name="{file_field}"; '
            f'filename="{file_path.name}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode("utf-8")
    )
    chunks.append(file_path.read_bytes())
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), boundary


def parse_url_from_response(raw: bytes, public_base: str) -> str:
    text = raw.decode("utf-8", errors="replace").strip()
    if text.startswith(("http://", "https://")):
        return text
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RelayError(f"upload response did not contain a URL: {text[:300]}") from exc

    def find_url(value: Any) -> str | None:
        if isinstance(value, str):
            if value.startswith(("http://", "https://")):
                return value
            return None
        if isinstance(value, list):
            for item in value:
                found = find_url(item)
                if found:
                    return found
        if isinstance(value, dict):
            for key in ("url", "public_url", "publicUrl", "download_url", "downloadUrl"):
                found = find_url(value.get(key))
                if found:
                    return found
            for key in ("path", "file", "filename", "name", "key"):
                item = value.get(key)
                if isinstance(item, str) and item:
                    return f"{public_base.rstrip('/')}/{item.lstrip('/')}"
            for item in value.values():
                found = find_url(item)
                if found:
                    return found
        return None

    url = find_url(data)
    if not url:
        raise RelayError(f"upload response did not contain a URL: {text[:500]}")
    return url


def upload_sw(file_path: Path, config: dict[str, Any]) -> str:
    upload_url = str(config.get("upload_url") or "").strip()
    public_base = str(config.get("public_base") or "").strip()
    token = str(config.get("token") or "").strip()
    if not upload_url:
        raise RelayError("SW upload_url is missing")
    if not public_base:
        raise RelayError("SW public_base is missing")
    if not token:
        raise RelayError("SW uploader token is missing. Run url_relay.py setup.")

    body, boundary = multipart_body({"token": token}, "file", file_path)
    headers = {
        "Accept": "application/json,text/plain,*/*",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Authorization": f"Bearer {token}",
        "x-api-key": token,
        "x-upload-token": token,
    }
    request = urllib.request.Request(upload_url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120, context=ssl_context()) as response:
            return parse_url_from_response(response.read(), public_base)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        if exc.code in {401, 403}:
            raise RelayError(f"SW uploader permission error HTTP {exc.code}: {detail}") from exc
        if exc.code >= 500:
            raise RelayError(f"SW media uploader unavailable: HTTP {exc.code}: {detail}", fallback_allowed=True) from exc
        raise RelayError(f"SW upload failed HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RelayError(f"SW media uploader unavailable: {exc.reason}", fallback_allowed=True) from exc
    except TimeoutError as exc:
        raise RelayError(f"SW media uploader unavailable: timeout", fallback_allowed=True) from exc


def upload_litterbox(file_path: Path, litterbox_time: str) -> str:
    fields = {"reqtype": "fileupload", "time": litterbox_time}
    body, boundary = multipart_body(fields, "fileToUpload", file_path)
    request = urllib.request.Request(
        LITTERBOX_URL,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180, context=ssl_context()) as response:
            text = response.read().decode("utf-8", errors="replace").strip()
    except Exception as exc:  # noqa: BLE001 - summarize fallback failure.
        raise RelayError(f"Litterbox fallback upload failed: {exc}") from exc
    if not text.startswith(("http://", "https://")):
        raise RelayError(f"Litterbox fallback did not return a URL: {text[:300]}")
    return text


def ssl_context():
    if os.environ.get("SW_RELAY_ALLOW_INSECURE_TLS") == "1":
        return ssl._create_unverified_context()
    return None


def command_setup(args: argparse.Namespace) -> int:
    path = config_path(args.config)
    existing = read_json(path)
    token = args.token or getpass.getpass("Paste SW media uploader token (input hidden): ").strip()
    if not token:
        raise RelayError("empty token; nothing saved")
    data = {
        "upload_url": args.upload_url or existing.get("upload_url") or DEFAULT_UPLOAD_URL,
        "public_base": args.public_base or existing.get("public_base") or DEFAULT_PUBLIC_BASE,
        "token": token,
        "max_bytes": args.max_bytes,
        "temporary_fallback": args.temporary_relay_fallback,
        "litterbox_time": args.litterbox_time,
    }
    write_json_private(path, data)
    print(json.dumps(
        {
            "ok": True,
            "config_file": str(path),
            "upload_url": data["upload_url"],
            "public_base": data["public_base"],
            "token": redact(token),
            "temporary_fallback": data["temporary_fallback"],
            "litterbox_time": data["litterbox_time"],
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


def command_doctor(args: argparse.Namespace) -> int:
    config, path = merged_config(args)
    problems: list[str] = []
    if not path.exists():
        problems.append("config file is missing; run setup")
    if not config.get("upload_url"):
        problems.append("upload_url is missing")
    if not config.get("public_base"):
        problems.append("public_base is missing")
    if not config.get("token"):
        problems.append("token is missing")
    report = {
        "ok": not problems,
        "config_file": str(path),
        "upload_url": config.get("upload_url"),
        "public_base": config.get("public_base"),
        "token": redact(config.get("token")),
        "max_bytes": config.get("max_bytes"),
        "temporary_fallback": config.get("temporary_fallback"),
        "litterbox_time": config.get("litterbox_time"),
        "problems": problems,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


def command_upload(args: argparse.Namespace) -> int:
    config, _path = merged_config(args)
    file_path = Path(args.file).expanduser().resolve()
    if not file_path.exists() or not file_path.is_file():
        raise RelayError(f"file does not exist: {file_path}")
    if file_path.stat().st_size > int(config["max_bytes"]):
        raise RelayError(f"file is too large: {file_path.stat().st_size} bytes > {config['max_bytes']}")

    try:
        url = upload_sw(file_path, config)
        result = {"ok": True, "url": url, "relay": "sw-media-uploader", "expires_hint": None}
    except RelayError as exc:
        fallback = str(config.get("temporary_fallback") or "off").lower()
        if not exc.fallback_allowed or fallback not in {"auto", "litterbox", "on", "true"}:
            raise
        url = upload_litterbox(file_path, str(config.get("litterbox_time") or DEFAULT_LITTERBOX_TIME))
        result = {
            "ok": True,
            "url": url,
            "relay": "litterbox",
            "expires_hint": str(config.get("litterbox_time") or DEFAULT_LITTERBOX_TIME),
            "warning": "SW media uploader unavailable; temporary relay fallback used: litterbox.",
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Upload local files to a public URL for Seedance/Ark.")
    sub = parser.add_subparsers(dest="command", required=True)

    setup = sub.add_parser("setup", help="Save private SW media uploader config")
    setup.add_argument("--config", default=None)
    setup.add_argument("--upload-url", default=DEFAULT_UPLOAD_URL)
    setup.add_argument("--public-base", default=DEFAULT_PUBLIC_BASE)
    setup.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    setup.add_argument("--temporary-relay-fallback", default=DEFAULT_FALLBACK, choices=["auto", "off", "litterbox"])
    setup.add_argument("--litterbox-time", default=DEFAULT_LITTERBOX_TIME)
    setup.add_argument("--token", default=None, help="Optional token for automation. Prefer hidden prompt.")
    setup.set_defaults(func=command_setup)

    doctor = sub.add_parser("doctor", help="Check private relay config")
    doctor.add_argument("--config", default=None)
    doctor.add_argument("--temporary-relay-fallback", default=None)
    doctor.add_argument("--litterbox-time", default=None)
    doctor.set_defaults(func=command_doctor)

    upload = sub.add_parser("upload", help="Upload a local file and print a public URL JSON")
    upload.add_argument("--config", default=None)
    upload.add_argument("--file", required=True)
    upload.add_argument("--temporary-relay-fallback", default=None, choices=["auto", "off", "litterbox"])
    upload.add_argument("--litterbox-time", default=None)
    upload.set_defaults(func=command_upload)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except RelayError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
