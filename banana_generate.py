#!/usr/bin/env python3
"""Generate images with Banana Pro / Nano Banana 2 through OpenRouter."""

from __future__ import annotations

import argparse
import base64
import getpass
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "google/gemini-3.1-flash-image-preview"
DEFAULT_ASPECT_RATIO = "16:9"
DEFAULT_IMAGE_SIZE = "2K"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"


class BananaError(RuntimeError):
    """Raised when generation or response parsing fails."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate an image with Banana Pro via OpenRouter.",
    )
    parser.add_argument("prompt", help="Image prompt / visual description.")
    parser.add_argument(
        "--aspect-ratio",
        default=DEFAULT_ASPECT_RATIO,
        help=f"Image aspect ratio. Default: {DEFAULT_ASPECT_RATIO}",
    )
    parser.add_argument(
        "--image-size",
        default=DEFAULT_IMAGE_SIZE,
        choices=["0.5K", "1K", "2K", "4K"],
        help=f"Image size. Default: {DEFAULT_IMAGE_SIZE}",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output image path. Default: outputs/banana-<timestamp>.png",
    )
    parser.add_argument(
        "--referer",
        help="Optional OpenRouter HTTP-Referer header.",
    )
    parser.add_argument(
        "--title",
        default="Codex Banana Pro",
        help="Optional OpenRouter X-Title header.",
    )
    parser.add_argument(
        "--response-json",
        type=Path,
        help="Optional path to save the raw OpenRouter JSON response for debugging.",
    )
    return parser.parse_args()


def read_api_key() -> str:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if api_key:
        return api_key

    try:
        api_key = getpass.getpass("OpenRouter API key: ").strip()
    except (EOFError, KeyboardInterrupt) as exc:
        raise BananaError("No API key was provided.") from exc

    if not api_key:
        raise BananaError("No API key was provided.")
    return api_key


def default_output_path() -> Path:
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    return DEFAULT_OUTPUT_DIR / f"banana-{timestamp}.png"


def request_json(payload: dict[str, Any], api_key: str, referer: str | None, title: str) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if referer:
        headers["HTTP-Referer"] = referer
    if title:
        headers["X-Title"] = title

    request = urllib.request.Request(ENDPOINT, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return json.loads(response.read().decode(charset))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise BananaError(f"OpenRouter returned HTTP {exc.code}: {summarize_error(detail)}") from exc
    except urllib.error.URLError as exc:
        raise BananaError(f"Network error calling OpenRouter: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise BananaError("OpenRouter returned a non-JSON response.") from exc


def summarize_error(raw: str) -> str:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return raw.strip()[:1000]

    error = data.get("error")
    if isinstance(error, dict):
        message = error.get("message") or error.get("code") or error
        return str(message)[:1000]
    return json.dumps(data, ensure_ascii=False)[:1000]


def extract_image_url(response: dict[str, Any]) -> str:
    try:
        message = response["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise BananaError("OpenRouter response did not include choices[0].message.") from exc

    images = message.get("images")
    if isinstance(images, list):
        for image in images:
            url = image.get("image_url", {}).get("url") if isinstance(image, dict) else None
            if isinstance(url, str) and url:
                return url

    # Be lenient for providers that put data URLs in message content.
    content = message.get("content")
    if isinstance(content, str):
        match = re.search(r"data:image/[^;]+;base64,[A-Za-z0-9+/=\s]+", content)
        if match:
            return match.group(0).replace("\n", "")
    if isinstance(content, list):
        for item in content:
            if not isinstance(item, dict):
                continue
            image_url = item.get("image_url")
            if isinstance(image_url, dict) and isinstance(image_url.get("url"), str):
                return image_url["url"]

    raise BananaError("OpenRouter response did not include a generated image URL.")


def save_image(image_url: str, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if image_url.startswith("data:image/"):
        header, encoded = image_url.split(",", 1)
        match = re.match(r"data:(image/[^;]+);base64", header)
        if not match:
            raise BananaError("Generated image data URL is malformed.")
        extension = mimetypes.guess_extension(match.group(1)) or ".png"
        output_path = output_path.with_suffix(extension)
        output_path.write_bytes(base64.b64decode(encoded))
        return output_path

    if image_url.startswith(("http://", "https://")):
        with urllib.request.urlopen(image_url, timeout=180) as response:
            content_type = response.headers.get_content_type()
            extension = mimetypes.guess_extension(content_type) or output_path.suffix or ".png"
            output_path = output_path.with_suffix(extension)
            output_path.write_bytes(response.read())
            return output_path

    raise BananaError("Generated image URL is neither a data URL nor an HTTP(S) URL.")


def build_payload(prompt: str, aspect_ratio: str, image_size: str) -> dict[str, Any]:
    return {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "modalities": ["image", "text"],
        "stream": False,
        "image_config": {
            "aspect_ratio": aspect_ratio,
            "image_size": image_size,
        },
    }


def main() -> int:
    args = parse_args()
    output_path = args.output or default_output_path()
    payload = build_payload(args.prompt, args.aspect_ratio, args.image_size)

    try:
        api_key = read_api_key()
        response = request_json(payload, api_key, args.referer, args.title)
        if args.response_json:
            args.response_json.parent.mkdir(parents=True, exist_ok=True)
            args.response_json.write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8")
        image_url = extract_image_url(response)
        saved_path = save_image(image_url, output_path.resolve())
    except BananaError as exc:
        print(f"banana_generate: {exc}", file=sys.stderr)
        return 1

    print(str(saved_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
