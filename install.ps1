# Hard-working Hamster current-user installer. Forward CLI options to the shared Python helper.
$ErrorActionPreference = 'Stop'
$helper = Join-Path $PSScriptRoot 'tools\install.py'
foreach ($python in @('py', 'python')) {
    if (Get-Command $python -ErrorAction SilentlyContinue) {
        $prefix = @()
        if ($python -eq 'py') { $prefix = @('-3') }
        & $python @prefix -I -c 'import sys; sys.exit(sys.version_info < (3, 9))'
        if ($LASTEXITCODE -eq 0) {
            & $python @prefix -B $helper @args
            exit $LASTEXITCODE
        }
    }
}
if (Get-Command 'uv' -ErrorAction SilentlyContinue) {
    & uv run --no-project --python 3.12 python -B $helper @args
    exit $LASTEXITCODE
}
throw 'Use Python 3.9+ or uv for the installer, or follow AI_INSTALL.md to verify and extract a portable release.'
