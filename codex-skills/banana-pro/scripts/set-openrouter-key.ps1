param(
  [string] $KeyPath = ""
)

$ErrorActionPreference = "Stop"

$skillRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
if (-not $KeyPath) {
  $KeyPath = Join-Path $skillRoot "openrouter.key"
}

$secure = Read-Host -Prompt "OpenRouter API key" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
  $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
} finally {
  if ($bstr -ne [IntPtr]::Zero) {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
  }
}

if (-not $plain -or -not $plain.Trim()) {
  throw "No OpenRouter API key was provided."
}

$directory = Split-Path -Parent $KeyPath
if ($directory -and -not (Test-Path -LiteralPath $directory -PathType Container)) {
  New-Item -ItemType Directory -Force -Path $directory | Out-Null
}

Set-Content -LiteralPath $KeyPath -Value $plain.Trim() -NoNewline -Encoding utf8

[pscustomobject]@{
  KeyFile = (Resolve-Path -LiteralPath $KeyPath).Path
  Status = "saved"
}
