---
name: url-relay
description: Upload local image or video files to a public URL through the SW media uploader, with optional Litterbox 24h fallback for service-side uploader outages. Use when Seedance or another downstream tool requires a public http(s) URL but the user provides a local file.
---

# URL Relay

Use this helper only to convert a local media file into a public URL for downstream tools such as Seedance/Ark.

## Security

Never write upload tokens into skill files, generated files, prompts, manifests, logs, or examples. Store the token only in the local private config created by `setup`:

```text
~/.config/sw-media-uploader/config.json
```

## Defaults

- SW uploader: `http://123.56.255.86/upload`
- Public base: `http://123.56.255.86/u`
- Fallback: `auto`
- Litterbox time: `24h`

Fallback is allowed only for SW uploader connection failures, timeouts, or server-side 5xx errors. Do not fallback for missing token, missing upload URL, malformed config, or 401/403 permission errors.

## Commands

Configure private token:

```powershell
python url-relay/scripts/url_relay.py setup --upload-url http://123.56.255.86/upload --public-base http://123.56.255.86/u --temporary-relay-fallback auto --litterbox-time 24h
```

Check config:

```powershell
python url-relay/scripts/url_relay.py doctor
```

Upload a local file:

```powershell
python url-relay/scripts/url_relay.py upload --file .\reference.png
```

Successful output:

```json
{
  "ok": true,
  "url": "http://123.56.255.86/u/xxxx.png",
  "relay": "sw-media-uploader",
  "expires_hint": null
}
```
