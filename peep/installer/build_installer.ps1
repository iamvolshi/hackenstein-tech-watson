# PEEP Windows installer builder.
# Builds the native bundle first, then compiles the WiX sources into
# installer\Output\Setup.exe. Every WiX staging artifact (heat output,
# wixobj, wixpdb and intermediate harvest) lives in the canonical
# ARCHETRON workspace (D:\ARCHETemp\PEEP).

$ErrorActionPreference = "Stop"

$InstallerDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $InstallerDir
$AssetsDir = Join-Path $InstallerDir "assets"
$WorkspaceRoot = "D:\ARCHETemp"
$Workspace = Join-Path $WorkspaceRoot "PEEP"
$BundleDir = Join-Path $Workspace "dist\PEEP"
$WorkDir = Join-Path $Workspace "wix"
$OutputDir = Join-Path $InstallerDir "Output"
$Version = "0.1.0"

function Fail([string]$message) {
    Write-Error $message
    exit 1
}

try {
    # 1. Build the native bundle first; the installer embeds its outputs.
    & (Join-Path $InstallerDir "build_native_bundle.ps1")
    if ($LASTEXITCODE -ne 0) {
        Fail "build_native_bundle.ps1 failed"
    }

    # 2. Locate the WiX v3 toolset on PATH (candle, light, heat).
    $wixDir = $null
    foreach ($tool in @("candle.exe", "light.exe", "heat.exe")) {
        $found = Get-Command $tool -ErrorAction SilentlyContinue
        if ($found) {
            $wixDir = Split-Path -Parent $found.Source
            break
        }
    }
    if (-not $wixDir) {
        Fail "WiX toolset not found (candle.exe, light.exe and heat.exe must be on PATH)"
    }
    $candle = Join-Path $wixDir "candle.exe"
    $light = Join-Path $wixDir "light.exe"
    $heat = Join-Path $wixDir "heat.exe"

    # 3. Harvest the PyInstaller contents directories into WiX fragments so
    #    every support file is installed without authoring it by hand. The
    #    harvest output is workspace staging only.
    New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
    & $heat "dir" (Join-Path $BundleDir "peep-internal") `
        -cg "PeepInternalFiles" -gg -srd -dr "PeepInternal" `
        -var "var.BundleDir" `
        -out (Join-Path $WorkDir "peep_internal.wxs")
    if ($LASTEXITCODE -ne 0) {
        Fail "heat failed for peep-internal"
    }
    & $heat "dir" (Join-Path $BundleDir "peep-native-host-internal") `
        -cg "NativeHostInternalFiles" -gg -srd -dr "NativeHostInternal" `
        -var "var.BundleDir" `
        -out (Join-Path $WorkDir "native_host_internal.wxs")
    if ($LASTEXITCODE -ne 0) {
        Fail "heat failed for peep-native-host-internal"
    }

    # 4. Compile the WiX sources into workspace staging wixobj files.
    & $candle `
        "-dBundleDir=$BundleDir" `
        "-dAssetsDir=$AssetsDir" `
        "-dProductVersion=$Version" `
        "-out $WorkDir\" `
        (Join-Path $InstallerDir "peep.wxs") `
        (Join-Path $WorkDir "peep_internal.wxs") `
        (Join-Path $WorkDir "native_host_internal.wxs")
    if ($LASTEXITCODE -ne 0) {
        Fail "candle failed"
    }

    # 5. Link the installer. The final Setup.exe stays in installer\Output;
    #    the wixpdb is kept as workspace staging.
    $setup = Join-Path $OutputDir "Setup.exe"
    & $light -pdbout (Join-Path $WorkDir "peep.wixpdb") -out $setup `
        (Join-Path $WorkDir "peep.wixobj") `
        (Join-Path $WorkDir "peep_internal.wixobj") `
        (Join-Path $WorkDir "native_host_internal.wixobj")
    if ($LASTEXITCODE -ne 0) {
        Fail "light failed"
    }
    if (-not (Test-Path $setup)) {
        Fail "Setup.exe was not produced"
    }

    Write-Host "Installer created: $setup"
}
catch {
    Write-Error $_
    exit 1
}
