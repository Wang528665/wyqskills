param(
  [Parameter(Mandatory = $true, Position = 0)]
  [string] $Prompt,

  [string] $Output = "",

  [ValidateSet("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1")]
  [string] $AspectRatio = "16:9",

  [ValidateSet("0.5K", "1K", "2K", "4K")]
  [string] $ImageSize = "2K",

  [string[]] $ReferenceImage = @(),

  [string] $Model = "google/gemini-3.1-flash-image-preview"
)

$ErrorActionPreference = "Stop"

function Get-OpenRouterApiKey {
  $key = [Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "Process")
  if (-not $key) { $key = [Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "User") }
  if (-not $key) { $key = [Environment]::GetEnvironmentVariable("OPENROUTER_API_KEY", "Machine") }
  if (-not $key) {
    $skillRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
    $envFile = Join-Path $skillRoot ".env"
    if (Test-Path -LiteralPath $envFile -PathType Leaf) {
      $line = Get-Content -LiteralPath $envFile | Where-Object { $_ -match "^\s*OPENROUTER_API_KEY\s*=" } | Select-Object -First 1
      if ($line) { $key = ($line -replace "^\s*OPENROUTER_API_KEY\s*=\s*", "").Trim().Trim('"').Trim("'") }
    }
  }
  if (-not $key) {
    $skillRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
    $keyFile = Join-Path $skillRoot "openrouter.key"
    if (Test-Path -LiteralPath $keyFile -PathType Leaf) {
      $key = (Get-Content -LiteralPath $keyFile -Raw).Trim()
    }
  }
  if (-not $key) {
    $skillRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
    $setupScript = Join-Path $skillRoot "scripts\set-openrouter-key.ps1"
    throw "OPENROUTER_API_KEY is not set. Run `"$setupScript`" to save it locally, or set OPENROUTER_API_KEY as an environment variable."
  }
  return $key
}

function Convert-ImageToDataUrl {
  param([string] $Path)

  $resolved = Resolve-Path -LiteralPath $Path
  $extension = [System.IO.Path]::GetExtension($resolved.Path).TrimStart(".").ToLowerInvariant()
  $mime = switch ($extension) {
    "jpg" { "image/jpeg" }
    "jpeg" { "image/jpeg" }
    "png" { "image/png" }
    "webp" { "image/webp" }
    default { throw "Unsupported reference image type: .$extension. Use png, jpg, jpeg, or webp." }
  }

  $bytes = [System.IO.File]::ReadAllBytes($resolved.Path)
  return "data:$mime;base64,$([Convert]::ToBase64String($bytes))"
}

function Get-ImageUrlFromResponse {
  param($Response)

  $message = $Response.choices[0].message
  if ($message.images -and $message.images.Count -gt 0) {
    $image = $message.images[0]
    if ($image.image_url -and $image.image_url.url) { return $image.image_url.url }
    if ($image.imageUrl -and $image.imageUrl.url) { return $image.imageUrl.url }
  }

  throw "OpenRouter response did not include an image URL."
}

if (-not $Output) {
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $Output = Join-Path (Get-Location) "yingshichutu-$stamp.png"
}

$outputDirectory = Split-Path -Parent $Output
if (-not $outputDirectory) {
  $Output = Join-Path (Get-Location) $Output
  $outputDirectory = Split-Path -Parent $Output
}
if (-not (Test-Path -LiteralPath $outputDirectory -PathType Container)) {
  New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
}

$content = $Prompt
if ($ReferenceImage.Count -gt 0) {
  $parts = @(
    [ordered]@{
      type = "text"
      text = $Prompt
    }
  )
  foreach ($path in $ReferenceImage) {
    $parts += [ordered]@{
      type = "image_url"
      image_url = [ordered]@{
        url = Convert-ImageToDataUrl -Path $path
      }
    }
  }
  $content = $parts
}

$payload = [ordered]@{
  model = $Model
  messages = @(
    [ordered]@{
      role = "user"
      content = $content
    }
  )
  modalities = @("image", "text")
  stream = $false
  image_config = [ordered]@{
    aspect_ratio = $AspectRatio
    image_size = $ImageSize
  }
}

$headers = @{
  Authorization = "Bearer $(Get-OpenRouterApiKey)"
  "Content-Type" = "application/json"
  "HTTP-Referer" = "https://codex.local/yingshichutu"
  "X-Title" = "Codex yingshichutu"
}

$json = $payload | ConvertTo-Json -Depth 20
$response = Invoke-RestMethod -Method Post -Uri "https://openrouter.ai/api/v1/chat/completions" -Headers $headers -Body $json
$imageUrl = Get-ImageUrlFromResponse -Response $response

if ($imageUrl.StartsWith("data:")) {
  $base64 = $imageUrl -replace "^data:image/[^;]+;base64,", ""
  [System.IO.File]::WriteAllBytes($Output, [Convert]::FromBase64String($base64))
} else {
  Invoke-WebRequest -Uri $imageUrl -OutFile $Output
}

[pscustomobject]@{
  Output = (Resolve-Path -LiteralPath $Output).Path
  Model = $Model
  AspectRatio = $AspectRatio
  ImageSize = $ImageSize
}
