from __future__ import annotations

import re
from pathlib import Path

INSTALLER_DIR = Path(__file__).resolve().parent.parent / "installer"
ASSETS_DIR = INSTALLER_DIR / "assets"

EXPECTED_FILES = [
    "build_installer.ps1",
    "build_native_bundle.ps1",
    "peep.wxs",
    "LICENSE.rtf",
]

EXPECTED_ASSETS = [
    "banner.bmp",
    "dialog.bmp",
    "icon.ico",
]

EXPECTED_BUNDLE_ARTIFACTS = [
    "peep.exe",
    "peep-native-host.exe",
    "com.archetron.peep.json",
    "peep-internal",
    "peep-native-host-internal",
]

EXPECTED_MANIFEST_FRAGMENTS = [
    '"name": "com.archetron.peep"',
    '"description": "PEEP Chrome Native Messaging Host"',
    '"path": "C:\\\\Program Files\\\\PEEP\\\\peep-native-host.exe"',
    '"type": "stdio"',
    '"allowed_origins"',
    '"chrome-extension://__EXTENSION_ID__/"',
]

FORBIDDEN_BROWSER_KEYS = [
    "Mozilla",
    "Firefox",
    "Microsoft\\Edge",
    "BraveSoftware",
    "Chromium",
]

FORBIDDEN_PACKAGE_REFERENCES = [
    "ServiceInstall",
    "TaskScheduler",
    "ScheduledTask",
]

HOST_MANIFEST = "com.archetron.peep.json"
NATIVE_MESSAGING_KEY = (
    "Software\\Google\\Chrome\\NativeMessagingHosts\\com.archetron.peep"
)

CANONICAL_WORKSPACE_ROOT = r"D:\ARCHETemp"
CANONICAL_WORKSPACE = r"D:\ARCHETemp\PEEP"


def _read(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _read_binary(path: Path) -> bytes:
    if not path.exists():
        return b""
    return path.read_bytes()


bundle_script = _read(INSTALLER_DIR / "build_native_bundle.ps1")
install_script = _read(INSTALLER_DIR / "build_installer.ps1")
wxs = _read(INSTALLER_DIR / "peep.wxs")
license_rtf = _read(INSTALLER_DIR / "LICENSE.rtf")
pyproject = _read(Path(__file__).resolve().parent.parent / "pyproject.toml")


def test_all_installer_files_exist() -> None:
    for name in EXPECTED_FILES:
        assert (INSTALLER_DIR / name).is_file(), f"missing installer file: {name}"
    for name in EXPECTED_ASSETS:
        assert (ASSETS_DIR / name).is_file(), f"missing installer asset: {name}"


def test_assets_are_non_empty_binaries() -> None:
    for name in EXPECTED_ASSETS:
        data = _read_binary(ASSETS_DIR / name)
        assert len(data) > 0, f"empty installer asset: {name}"


def test_license_rtf_is_valid_rtf() -> None:
    assert license_rtf.startswith("{\\rtf")


def test_license_rtf_mentions_apache() -> None:
    assert "Apache License" in license_rtf


def test_bundle_script_uses_pyinstaller() -> None:
    assert "PyInstaller" in bundle_script


def test_bundle_script_uses_onedir() -> None:
    assert "--onedir" in bundle_script


def test_bundle_script_never_uses_onefile() -> None:
    assert "--onefile" not in bundle_script


def test_bundle_script_sets_distpath_to_peep_bundle() -> None:
    assert "dist\\PEEP" in bundle_script


def test_bundle_script_builds_both_executables() -> None:
    assert '"peep"' in bundle_script
    assert '"peep-native-host"' in bundle_script


def test_bundle_script_uses_contents_directories() -> None:
    assert '"peep-internal"' in bundle_script
    assert '"peep-native-host-internal"' in bundle_script


def test_bundle_script_writes_host_manifest() -> None:
    assert HOST_MANIFEST in bundle_script


def test_bundle_script_manifest_has_exact_fields() -> None:
    for fragment in EXPECTED_MANIFEST_FRAGMENTS:
        assert fragment in bundle_script, f"manifest missing: {fragment}"


def test_bundle_script_keeps_extension_id_placeholder() -> None:
    assert "__EXTENSION_ID__" in bundle_script


def test_bundle_script_verifies_every_artifact() -> None:
    for artifact in EXPECTED_BUNDLE_ARTIFACTS:
        assert artifact in bundle_script, f"bundle verification missing: {artifact}"


def test_bundle_script_exits_non_zero_on_failure() -> None:
    assert re.search(r"exit\s+1", bundle_script, re.IGNORECASE)


def test_install_script_invokes_bundle_builder() -> None:
    assert "build_native_bundle.ps1" in install_script


def test_install_script_uses_candle_and_light() -> None:
    assert "$candle" in install_script
    assert "$light" in install_script


def test_install_script_harvests_internal_directories() -> None:
    assert "$heat" in install_script
    assert "peep-internal" in install_script
    assert "peep-native-host-internal" in install_script


def test_install_script_produces_setup_exe() -> None:
    assert "Setup.exe" in install_script


def test_install_script_exits_non_zero_on_failure() -> None:
    assert re.search(r"exit\s+1", install_script, re.IGNORECASE)


def test_wxs_contains_major_upgrade() -> None:
    assert "MajorUpgrade" in wxs


def test_wxs_installs_to_program_files_peep() -> None:
    assert "ProgramFiles64Folder" in wxs
    assert 'Name="PEEP"' in wxs


def test_wxs_installs_engine_and_host_executables() -> None:
    assert "peep.exe" in wxs
    assert "peep-native-host.exe" in wxs


def test_wxs_installs_host_manifest() -> None:
    assert HOST_MANIFEST in wxs


def test_wxs_registers_chrome_native_messaging_in_hkcu() -> None:
    assert "HKCU" in wxs
    assert NATIVE_MESSAGING_KEY in wxs
    assert 'Value="C:\\Program Files\\PEEP\\com.archetron.peep.json"' in wxs


def test_wxs_never_uses_hklm() -> None:
    assert "HKLM" not in wxs


def test_wxs_registers_no_other_browsers() -> None:
    for key in FORBIDDEN_BROWSER_KEYS:
        assert key not in wxs, f"wxs registers unexpected browser key: {key}"


def test_wxs_creates_start_menu_shortcuts() -> None:
    assert "ProgramMenuFolder" in wxs
    assert 'Name="PEEP"' in wxs
    assert 'Name="Uninstall PEEP"' in wxs


def test_wxs_never_creates_desktop_shortcut() -> None:
    assert "DesktopFolder" not in wxs


def test_wxs_finish_dialog_text_is_exact() -> None:
    assert "PEEP has been installed successfully." in wxs


def test_wxs_extension_checkbox_is_checked_by_default() -> None:
    assert "INSTALLEXTENSION" in wxs
    assert '<Property Id="INSTALLEXTENSION" Value="1" />' in wxs
    assert "Install the PEEP Browser Extension" in wxs


def test_wxs_launches_chrome_web_store_from_finish_dialog() -> None:
    assert "LaunchChromeWebStore" in wxs
    assert "https://chromewebstore.google.com/" in wxs


def test_wxs_installs_no_services_or_scheduled_tasks() -> None:
    for reference in FORBIDDEN_PACKAGE_REFERENCES:
        assert reference not in wxs, f"wxs references {reference}"


def test_pyproject_defines_native_host_entry_point() -> None:
    assert "peep-native-host = \"peep.native_host:run_native_host\"" in pyproject


def test_canonical_workspace_root_is_exact() -> None:
    assert CANONICAL_WORKSPACE_ROOT in bundle_script
    assert CANONICAL_WORKSPACE_ROOT in install_script


def test_peep_workspace_subdirectory_is_exact() -> None:
    assert CANONICAL_WORKSPACE in bundle_script
    assert CANONICAL_WORKSPACE in install_script


def test_bundle_script_stages_pyinstaller_in_workspace() -> None:
    assert 'Join-Path $Workspace "build"' in bundle_script
    assert 'Join-Path $Workspace "entries"' in bundle_script
    assert 'Join-Path $Workspace "dist\\PEEP"' in bundle_script
    assert "--workpath" in bundle_script
    assert "--specpath" in bundle_script


def test_install_script_stages_wix_in_workspace() -> None:
    assert 'Join-Path $Workspace "wix"' in install_script
    assert 'Join-Path $Workspace "dist\\PEEP"' in install_script
    assert "-pdbout" in install_script


def test_cleanup_removes_only_peep_workspace() -> None:
    assert "Remove-Item -Recurse -Force $Workspace" in bundle_script
    assert "Remove-Item -Recurse -Force $WorkspaceRoot" not in bundle_script


def test_cleanup_recreates_peep_workspace() -> None:
    assert (
        "New-Item -ItemType Directory -Force -Path $Workspace" in bundle_script
    )


def test_setup_exe_output_is_unchanged() -> None:
    assert 'Join-Path $InstallerDir "Output"' in install_script
    assert "Setup.exe" in install_script


def test_no_temp_environment_variables_in_scripts() -> None:
    for script in (bundle_script, install_script):
        assert "%TEMP%" not in script
        assert "%TMP%" not in script
        assert "$env:TEMP" not in script
        assert "$env:TMP" not in script


def test_no_c_drive_staging_paths_in_scripts() -> None:
    for script in (bundle_script, install_script):
        assert "C:\\Program" not in script
        assert "C:\\Windows" not in script
        assert "C:\\Users" not in script
        assert "C:\\Temp" not in script
        assert "C:\\temp" not in script
