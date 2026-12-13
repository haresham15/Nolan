<#
.SYNOPSIS
Deprecated compatibility shim forwarding to .\nolan.ps1.
#>

param(
    [Parameter(Position=0)]
    [ValidateSet("start", "status", "test", "set-key", "tile", "stop", "mcps", "siri", "launch", "shortcut", "install-service", "uninstall-service", "tunnel", "call-test", "hooks", "budget")]
    [string]$Action = "status",

    [Parameter(Position=1)]
    [string]$KeyName = "",

    [Parameter(Position=2)]
    [string]$KeyValue = ""
)

Write-Warning "jarvis.ps1 is deprecated; forwarding to nolan.ps1. Please use .\nolan.ps1 going forward."
& (Join-Path $PSScriptRoot "nolan.ps1") @PSBoundParameters
