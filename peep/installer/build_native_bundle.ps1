# PEEP native bundle builder.
# Builds the PyInstaller --onedir bundle for the engine and the Chrome
# Native Messaging host, plus the host manifest, inside the canonical
# ARCHETRON workspace (D:\ARCHETemp\PEEP).

$ErrorActionPreference = "Stop"

$InstallerDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $InstallerDir
$SrcDir = Join-Path $RepoRoot "src"
$WorkspaceRoot = "D:\ARCHETemp"
$Workspace = Join-Path $WorkspaceRoot "PEEP"
$BuildDir = Join-Path $Workspace "build"
$EntriesDir = Join-Path $Workspace "entries"
$BundleDir = Join-Path $Workspace "dist\PEEP"

function Fail([string]$message) {
    Write-Error $message
    exit 1
}

try {
    if (-not (Test-Path $SrcDir)) {
        Fail "source directory not found: $SrcDir"
    }

    # 1. Reset the canonical build workspace. Only the PEEP subdirectory is
    #    removed and recreated; the workspace root and unrelated folders are
    #    left untouched.
    if (Test-Path $Workspace) {
        Remove-Item -Recurse -Force $Workspace
    }
    if (-not (Test-Path $WorkspaceRoot)) {
        New-Item -ItemType Directory -Force -Path $WorkspaceRoot | Out-Null
    }
    New-Item -ItemType Directory -Force -Path $Workspace | Out-Null
    New-Item -ItemType Directory -Force -Path $BundleDir | Out-Null
    New-Item -ItemType Directory -Force -Path $EntriesDir | Out-Null

    # 2. Generate PyInstaller entry scripts (workspace staging only).
    $peepEntry = "from peep.cli import main`r`nraise SystemExit(main())`r`n"
    $hostEntry = "from peep.native_host import run_native_host`r`nraise SystemExit(run_native_host())`r`n"
    [System.IO.File]::WriteAllText(
        (Join-Path $EntriesDir "peep.py"),
        $peepEntry,
        (New-Object System.Text.UTF8Encoding($false))
    )
    [System.IO.File]::WriteAllText(
        (Join-Path $EntriesDir "peep_native_host.py"),
        $hostEntry,
        (New-Object System.Text.UTF8Encoding($false))
    )

    # 3. Build the executables with PyInstaller. The bundle is a flat
    #    --onedir layout: peep.exe and peep-native-host.exe sit directly in
    #    the bundle with their support files in per-app contents directories.
    #    Every PyInstaller artifact (build, dist, spec and intermediate
    #    files) stays under the canonical workspace.
    $env:PYTHONPATH = $SrcDir
    try {
        & python -m PyInstaller --noconfirm --clean --onedir `
            --distpath $BundleDir --paths $SrcDir `
            --name "peep" `
            --workpath (Join-Path $BuildDir "pyinstaller\peep") `
            --specpath (Join-Path $BuildDir "pyinstaller\peep") `
            --contents-directory "peep-internal" `
            (Join-Path $EntriesDir "peep.py")
        if ($LASTEXITCODE -ne 0) {
            Fail "PyInstaller failed to build peep.exe"
        }
        & python -m PyInstaller --noconfirm --clean --onedir `
            --distpath $BundleDir --paths $SrcDir `
            --name "peep-native-host" `
            --workpath (Join-Path $BuildDir "pyinstaller\peep-native-host") `
            --specpath (Join-Path $BuildDir "pyinstaller\peep-native-host") `
            --contents-directory "peep-native-host-internal" `
            (Join-Path $EntriesDir "peep_native_host.py")
        if ($LASTEXITCODE -ne 0) {
            Fail "PyInstaller failed to build peep-native-host.exe"
        }
    }
    finally {
        Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    }

    # 4. Write the Chrome Native Messaging host manifest. The extension id is
    #    resolved at packaging time and intentionally left as a placeholder.
    $manifest = @'
{
  "name": "com.archetron.peep",
  "description": "PEEP Chrome Native Messaging Host",
  "path": "C:\\Program Files\\PEEP\\peep-native-host.exe",
  "type": "stdio",
  "allowed_origins": [
    "chrome-extension://__EXTENSION_ID__/"
  ]
}
'@
    [System.IO.File]::WriteAllText(
        (Join-Path $BundleDir "com.archetron.peep.json"),
        $manifest,
        (New-Object System.Text.UTF8Encoding($false))
    )

    # 5. Verify that every required bundle artifact exists.
    $required = @(
        "peep.exe",
        "peep-native-host.exe",
        "com.archetron.peep.json",
        "peep-internal",
        "peep-native-host-internal"
    )
    foreach ($item in $required) {
        if (-not (Test-Path (Join-Path $BundleDir $item))) {
            Fail "bundle is missing: $item"
        }
    }

    Write-Host "Native bundle created in $BundleDir"
}
catch {
    Write-Error $_
    exit 1
}
