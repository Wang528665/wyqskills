#!/usr/bin/env python3
"""Build stricter Midjourney prompts for the user's reference folk-illustration style."""

from __future__ import annotations

import argparse


STYLE_PACKS = {
    "folk-illustration": {
        "positive": (
            "flat 2D illustration, retro Chinese folk poster, Chinese new folk painting, "
            "children's picture book style, clean line art, soft gouache colors, warm domestic life, "
            "illustrated faces, smooth stylized skin, gentle hand-drawn shading, simple readable objects, "
            "not photographic"
        ),
        "negative": (
            "photo, photorealistic, realistic skin, skin pores, DSLR, lens, cinematic lighting, "
            "oil painting, impasto, 3D render, text, watermark, logo"
        ),
        "params": "--ar {aspect_ratio} --v 7 --s {stylize} --c {chaos}",
    }
}


def strip_midjourney_params(prompt: str) -> str:
    parts = prompt.split()
    cleaned: list[str] = []
    skip_next = False
    for part in parts:
        if skip_next:
            skip_next = False
            continue
        if part.startswith("--"):
            if part not in {"--tile"}:
                skip_next = True
            continue
        cleaned.append(part)
    return " ".join(cleaned).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a strict non-photographic Midjourney prompt.")
    parser.add_argument("prompt", help="Base visual prompt.")
    parser.add_argument("--style", default="folk-illustration", choices=sorted(STYLE_PACKS))
    parser.add_argument("--aspect-ratio", default="16:9")
    parser.add_argument("--stylize", type=int, default=260)
    parser.add_argument("--chaos", type=int, default=4)
    args = parser.parse_args()

    style = STYLE_PACKS[args.style]
    base = strip_midjourney_params(args.prompt)
    final = (
        f"{base}, {style['positive']} "
        f"{style['params'].format(aspect_ratio=args.aspect_ratio, stylize=args.stylize, chaos=args.chaos)} "
        f"--no {style['negative']}"
    )
    print(final)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
