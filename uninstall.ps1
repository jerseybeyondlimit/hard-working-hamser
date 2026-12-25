$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'install.ps1') uninstall @args
exit $LASTEXITCODE
