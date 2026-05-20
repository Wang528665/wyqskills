---
name: midjourney
description: Generate real Midjourney images through a standalone Legnext API workflow, and prepare polished Midjourney prompts, parameter suffixes, reference-image roles, style/omni reference setups, version choices, and QA checklists. Use when Codex is asked to generate with Midjourney, submit Midjourney jobs, package reusable Midjourney prompt workflows for teammates, create prompt packs, use V7/V8.1/Niji, style references, omni references, image prompts, tiles, product shots, character sheets, cinematic frames, storyboard frames, or Midjourney video prompts.
---

# Midjourney

## Operating Principle

Default to real generation through the standalone Legnext API when the user asks to generate a Midjourney image. This skill is intentionally independent of LunaLab's local canvas and backend so it can be shared with teammates.

Only fall back to a prompt-only handoff when the user asks for prompts or Legnext is not configured. Do not silently use generic image tools and do not claim a result came from Midjourney unless it was submitted through Legnext, Midjourney web, Discord, or another explicit Midjourney workflow.

Use the user's language for prompt content. For Chinese briefs, write Chinese prompts unless the user asks for English.

## Version Defaults

Use conservative defaults unless the user specifies otherwise:

- Image prompts: `--v 7` as the stable default, because current Midjourney docs still identify V7 as the default.
- Experimental/faster jobs: offer `--v 8.1` when the user explicitly wants the newest/fastest model or HD/SD behavior.
- Anime/eastern illustration: use `--niji 7` when the user asks for Niji, anime, manga, or illustration aesthetics.
- Literal prompting: add `--raw` when prompt adherence, product fidelity, UI fidelity, or reduced house style matters.

If the user asks for "latest" Midjourney behavior, check official Midjourney docs before answering because model and parameter support changes frequently.

## Setup

Require one environment variable:

```powershell
setx LEGNEXT_API_KEY "..."
```

Optional:

```powershell
setx LEGNEXT_BASE_URL "https://api.legnext.ai"
setx LEGNEXT_CALLBACK_URL "https://example.com/webhook"
```

Never print API keys or include them in final answers.

## Legnext API Contract

Use the Legnext endpoints shown in the user's API examples:

- Generate: `POST https://api.legnext.ai/api/v1/diffusion`
- Fetch job: `GET https://api.legnext.ai/api/v1/job/{job_id}`
- Auth header: `x-api-key: <LEGNEXT_API_KEY>`
- JSON body for generation:

```json
{
  "text": "A beautiful sunset over the snow mountains --v 7 --draft",
  "callback": "https://webhook.site/your-webhook-url"
}
```

Only include `callback` when the user provides one or `LEGNEXT_CALLBACK_URL` is configured.

## Real Generation Workflow

1. Prepare the final Midjourney prompt.
   - Follow the prompt workflow below.
   - Include Midjourney parameters directly in the prompt suffix.

2. Submit through the bundled helper:

```bash
python "$env:USERPROFILE\.codex\skills\midjourney\scripts\submit_midjourney.py" \
  "final prompt --ar 16:9 --v 7 --s 180 --c 5"
```

Add `--callback "https://..."` or `LEGNEXT_CALLBACK_URL` when the user wants Legnext webhook delivery.

3. Poll until completion.
   - The helper prints `submitted`, progress `status`, and final `completed.imageUrls`.
   - If the helper reports `LEGNEXT_API_KEY is required`, say Legnext is not configured and do not retry with another image provider.
   - If the helper reports authentication, balance, rate limit, or upstream errors, report that exact category concisely.

4. Return the generated image URL and the final prompt.
   - Prefer the four single-image results from `completed.localPaths` for Codex display, using absolute-path Markdown image syntax.
   - If Legnext also returns a grid/preview image, do not show it first; show the four individual images first.
   - Include remote `completed.imageUrls` as fallback links when useful.
   - Mention that it was generated through Midjourney via Legnext.
   - Include concise failure details if generation did not complete.

## Visual QA And Retry

For style-sensitive image requests, especially when the user asks for 新民俗, 复古年画, 儿童绘本, 插画, or explicitly rejects photos, use this QA loop instead of returning the first completed job:

1. Generate one Midjourney job, which usually returns four candidates.
2. Open every downloaded local image with visual inspection before replying.
3. Accept a candidate only when it matches the requested style and composition.
4. Reject and regenerate when all candidates fail. Retry at most three jobs unless the user allows more.

Use these acceptance criteria for the user's reference style:

- Flat or lightly shaded 2D illustration, clean visible line art, soft gouache or watercolor-like color blocks.
- Retro Chinese folk poster / new folk painting feeling, warm domestic life, simple readable objects.
- Character faces should look illustrated, not photographic; skin should be stylized and smooth.
- Reject photorealistic portraits, realistic skin pores, DSLR/lens/cinematic lighting, oil painting texture, heavy impasto, random text, watermarks, modern objects, wrong person count, or wrong action.

For this reference style, strengthen prompts with:

```text
flat 2D illustration, retro Chinese folk poster, Chinese new folk painting, children's picture book style, clean line art, soft gouache colors, illustrated faces, smooth stylized skin, no photographic realism
```

Use this negative suffix and do not add `--raw`:

```text
--no photo, photorealistic, realistic skin, skin pores, DSLR, lens, cinematic lighting, oil painting, impasto, 3D render, text, watermark, logo
```

If one or more candidates pass, show only the passing candidates first. If all attempts fail, show the closest result and state why it is still imperfect.

## Prompt Workflow

1. Clarify only blocking intent.
   - If subject, output type, platform use, or aspect ratio is missing, make a reasonable assumption and state it briefly.
   - Ask one concise question only when the missing detail would change the prompt materially.
   - Capture: subject, output type, aspect ratio, style, reference images, consistency constraints, version/model, and must-avoid artifacts.

2. Choose the task pattern.
   - Text-to-image: no reference image.
   - Image prompt: use uploaded/hosted image URLs to influence content, composition, and color.
   - Style reference: use `--sref` for visual language, palette, medium, lighting, or texture.
   - Omni reference: use `--oref` for a person, character, object, vehicle, or prop identity in V7.
   - Tile: use `--tile` for seamless patterns.
   - Video: use video-specific parameters only.
   - Read `references/prompt-patterns.md` for reusable prompt structures.

3. Build the prompt body before parameters.
   - Lead with the subject and output type.
   - Specify composition, camera/framing, lighting, material, environment, mood, and style.
   - State continuity anchors for characters, products, logos, colors, proportions, outfits, and UI layout.
   - Prefer positive visual instructions over long negative lists.
   - Keep parameter flags at the very end, with no punctuation after them.

4. Select parameters.
   - Read `references/parameter-guide.md` when the task needs exact ranges, compatibility notes, or video parameters.
   - Default to `--ar 16:9` for cinematic frames, storyboard frames, UI references, and video first frames.
   - Default to `--ar 1:1` only for square assets, icons, profile images, or when unspecified and square is useful.
   - Use `--s 50-150` for controlled commercial/product/UI work; raise stylize for more artistic exploration.
   - Use `--c 0-20` for controlled outputs; raise chaos for exploration.
   - Add `--no text, watermark, logo, qr code` only when random text or marks would be harmful.
   - For non-photographic folk illustration, avoid `--raw`, use `--s 180-350`, and include the anti-photo negative suffix above.

5. Produce or submit.
   - For generation requests, run the real generation workflow.
   - For prompt-only requests, include the final Midjourney prompt in one clean block.
   - List reference roles when images are involved.
   - Include a short QA checklist for subject fidelity, aspect ratio, reference handling, text/logo risk, and unwanted artifacts.

## Output Contract

Use this shape after successful real generation:

```markdown
Generated through Midjourney via Legnext:

![result 1](/absolute/local/path-0.png)
![result 2](/absolute/local/path-1.png)
![result 3](/absolute/local/path-2.png)
![result 4](/absolute/local/path-3.png)

Prompt:
[final prompt]
```

Use this shape for prompt-only Midjourney handoffs:

```markdown
## Midjourney Prompt
[prompt body] --ar 16:9 --v 7

## Reference Roles
[only when images are provided]

## Notes
[1-3 concise parameter/version notes when useful]

## QA Checklist
[3-5 concise checks]
```

For prompt packs, make each prompt self-contained and include its intended use, aspect ratio, and any reference role assumptions.

## Resource Guide

- Read `references/parameter-guide.md` for current parameter ranges, compatibility notes, version guidance, and official source links.
- Read `references/prompt-patterns.md` for task-specific prompt templates and examples.
- Use `scripts/submit_midjourney.py` to submit and poll real standalone Legnext Midjourney image-generation tasks.
- Use `scripts/build_style_prompt.py` to build a stricter non-photographic folk illustration prompt for the user's reference style.
- By default, completed images are downloaded to `~/.codex/generated_images/midjourney`; show those local paths in Codex responses so users can see images inline.
