---
name: seedance-2-video
description: "Call Seedance 2.0 directly through Volcano Ark to generate videos from Chinese prompts and public image URLs. Use when Codex needs only the Seedance 2.0 video generation capability, outside the full IP Video Factory planning flow: submit Ark video tasks, poll slow queues, download final.mp4, and write run_manifest.json without using Luna."
---

# Seedance 2.0 Video

## Operating Principle

Use this skill when the user already has a Seedance-ready prompt and one or more public image URLs or local reference files, and wants to generate a video through Ark/Seedance directly.

This skill is a narrow generation module, not a story planner. It does not create IP profiles, titles, story candidates, covers, subtitles, or publish packs. For full IP planning, use `$ip-video-factory`; for direct Seedance generation, use this skill.

## Security Rule

Never write a real API key into this skill, generated files, prompts, manifests, logs, or examples. Read the key from `ARK_API_KEY` first, then from the local private key file created by `setup-key`.

If the user asks to package a key inside the shareable skill, explain that the shareable skill can contain the key-reading wrapper and setup instructions, but not the real key. Each user can either set an environment variable:

```bash
export ARK_API_KEY="your_ark_api_key"
```

Or run a one-time local setup command:

```bash
python3 scripts/seedance_task.py setup-key
```

`setup-key` saves the key to `~/.config/codex-seedance-2-video/secrets.json` with private file permissions. This file is outside the shareable skill folder.

For employee distribution, prefer the wrapper:

```bash
scripts/install_employee_key.sh
```

It hides key input, writes the same local private file, and runs `doctor` after installation.

Optional:

```bash
export ARK_BASE_URL="https://ark.cn-beijing.volces.com"
```

For local image or video references, configure the SW URL Relay token separately. The relay token is stored outside this skill:

```powershell
python url-relay/scripts/url_relay.py setup --upload-url http://123.56.255.86/upload --public-base http://123.56.255.86/u --temporary-relay-fallback auto --litterbox-time 24h
```

The private relay config is saved to `~/.config/sw-media-uploader/config.json`. Do not commit that file.

## Default Contract

- Provider: Volcano Ark direct API.
- Model: `doubao-seedance-2-0-260128`.
- Submit endpoint: `POST /api/v3/contents/generations/tasks`.
- Poll endpoint: `GET /api/v3/contents/generations/tasks/{task_id}`.
- Auth: `Authorization: Bearer <local key>`, loaded from `ARK_API_KEY` or the private `setup-key` file.
- Input images: 1-9 public `http` or `https` URLs, or local files provided explicitly with `--image-file`.
- Local file flow: `local file -> SW media uploader -> public URL -> Seedance/Ark`.
- URL Relay priority: use SW media uploader first; if it is unavailable and fallback is `auto`, use Litterbox 24h. Do not fallback for missing token, missing config, or 401/403 permission errors.
- Default video settings: `ratio=9:16`, `duration=15`, `resolution=720p`, `watermark=false`, `seed=-1`.
- Output: `final.mp4` and `run_manifest.json` in the selected output directory.

## Workflow

1. Read `references/ark-seedance-api.md` when you need exact payload shape, status parsing, or troubleshooting details.
2. For first-time setup on a new machine, save the key locally:

   ```bash
   scripts/install_employee_key.sh
   ```

3. Run a dry payload check before spending credits when prompt or image URLs are new:

   ```bash
   python3 scripts/seedance_task.py dry-run \
     --prompt-file video_prompt.txt \
     --image-url https://example.com/source.png
   ```

4. Check environment and optional image URLs:

   ```bash
   python3 scripts/seedance_task.py doctor \
     --image-url https://example.com/source.png
   ```

   Check URL Relay:

   ```powershell
   python url-relay/scripts/url_relay.py doctor
   ```

5. Submit, poll, download, and write the manifest:

   ```bash
   python3 scripts/seedance_task.py run \
     --prompt-file video_prompt.txt \
     --image-url https://example.com/source.png \
     --output-dir outputs/seedance-demo
   ```

   With a local reference file, run a dry-run first. This uploads the local file to a public URL but does not submit an Ark generation task:

   ```powershell
   python scripts/seedance_task.py dry-run --prompt-file video_prompt.txt --image-file .\reference.png
   ```

   After confirming the dry-run payload, submit:

   ```powershell
   python scripts/seedance_task.py run --prompt-file video_prompt.txt --image-file .\reference.png --output-dir outputs/seedance-demo
   ```

   Real Seedance generation consumes Ark credits; confirm before running `run` unless the user has explicitly asked to generate.

6. If the task is queued for a long time or a session is interrupted, continue with:

   ```bash
   python3 scripts/seedance_task.py poll \
     --output-dir outputs/seedance-demo
   ```

## IP Video Factory Compatibility

When called from an `$ip-video-factory` story directory, prefer:

```bash
python3 scripts/seedance_task.py run --run-dir <story-dir>
```

The script reads `<story-dir>/video_prompt.txt` and the prepared `luna_public_url` from `<story-dir>/run_manifest.json` or the parent `batch_manifest.json`. It still calls Ark directly; the Luna URL is only used as the already-public image URL.

## Slow Queue Behavior

Seedance video generation can queue for hours. The script uses slow adaptive polling:

- 0-2 minutes: every 15 seconds.
- 2-15 minutes: every 45 seconds.
- After 15 minutes: every 120 seconds.
- If the provider returns queue or estimated wait fields, record them in `run_manifest.json`; do not fail when those fields are absent.

## Resource Guide

- `scripts/seedance_task.py --help`: commands and arguments, including `setup-key`.
- `scripts/install_employee_key.sh --help`: one-command employee key setup wrapper.
- `url-relay/scripts/url_relay.py --help`: local media URL relay setup, doctor, and upload commands.
- `references/ark-seedance-api.md`: Ark endpoint, payload, response parsing, and image URL rules.
