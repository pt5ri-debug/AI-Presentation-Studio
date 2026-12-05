param(
    # 0.3.38 Windows wheels are built with AVX-512 instructions on the release
    # runner. CPUs without AVX-512, including some Intel Core Ultra parts that
    # report AVX-512 through CPUID, crash with Windows error 0xc000001d.
    # 0.3.36 is the newest Windows wheel built without AVX-512.
    [string]$Version = "0.3.36"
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
    # Force the downgrade when a newer, CPU-incompatible wheel is already present.
    & $python -m pip install --force-reinstall $target
    if ($LASTEXITCODE -ne 0) {
        throw "llama-cpp-python installation failed."
    }
} finally {
    Remove-Item $target -ErrorAction SilentlyContinue
}
Write-Host "llama-cpp-python $Version installed. Restart the app and scan your GGUF folder."
