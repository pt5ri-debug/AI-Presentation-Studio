param(
    [string]$Version = "0.3.38"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Run 'npm run backend:install' before installing the native engine."
}

$wheel = "llama_cpp_python-$Version-py3-none-win_amd64.whl"
$url = "https://github.com/abetlen/llama-cpp-python/releases/download/v$Version/$wheel"
$target = Join-Path $env:TEMP $wheel

Write-Host "Downloading $url"
Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $target
try {
    & $python -m pip install $target
    if ($LASTEXITCODE -ne 0) {
        throw "llama-cpp-python installation failed."
    }
} finally {
    Remove-Item $target -ErrorAction SilentlyContinue
}
Write-Host "llama-cpp-python $Version installed. Restart the app and scan your GGUF folder."
