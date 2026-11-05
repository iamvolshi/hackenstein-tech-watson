from __future__ import annotations

import html.parser
import json
import os
import re
import subprocess
from pathlib import Path

EXTENSION_DIR = Path(__file__).resolve().parent.parent / "browser_extension"
EXTENSION_FILES = [
    "manifest.json",
    "background.js",
    "options.html",
    "options.js",
    "options.css",
    "result.html",
    "result.js",
    "result.css",
    "pair.html",
    "pair.js",
    "pair.css",
]

CANONICAL_BUILDERS = [
    ("OpenCode", "opencode"),
    ("Codex", "codex"),
    ("Claude Code", "claude"),
    ("Gemini CLI", "gemini"),
    ("Cursor", "cursor"),
    ("Aider", "aider"),
    ("Amp", "amp"),
]

NATIVE_HOST_NAME = "com.archetron.peep"

ADAPTER_FILES = [
    f"src/peep/{name}"
    for name in [
        "aider_adapter.py",
        "amp_adapter.py",
        "aws_adapter.py",
        "azure_adapter.py",
        "bash.py",
        "cargo_adapter.py",
        "claude_code_adapter.py",
        "cmake_adapter.py",
        "cmd_adapter.py",
        "codex_adapter.py",
        "cursor_adapter.py",
        "docker_adapter.py",
        "docker_compose_adapter.py",
        "dotnet_adapter.py",
        "gcloud_adapter.py",
        "gemini_cli_adapter.py",
        "git_adapter.py",
        "go_adapter.py",
        "gradle_adapter.py",
        "helm_adapter.py",
        "java_adapter.py",
        "just_adapter.py",
        "kubectl_adapter.py",
        "make_adapter.py",
        "maven_adapter.py",
        "npm_adapter.py",
        "opencode_adapter.py",
        "pip_adapter.py",
        "pnpm_adapter.py",
        "podman_adapter.py",
        "powershell.py",
        "python_adapter.py",
        "ssh_adapter.py",
        "task_adapter.py",
        "uv_adapter.py",
        "vercel_adapter.py",
        "vscode_terminal.py",
        "wrangler_adapter.py",
        "yarn_adapter.py",
    ]
] + [
    f"tests/test_{name}.py"
    for name in [
        "aider_adapter",
        "amp_adapter",
        "aws_adapter",
        "azure_adapter",
        "bash",
        "cargo_adapter",
        "claude_code_adapter",
        "cmake_adapter",
        "cmd_adapter",
        "codex_adapter",
        "cursor_adapter",
        "docker_adapter",
        "docker_compose_adapter",
        "dotnet_adapter",
        "gcloud_adapter",
        "gemini_cli_adapter",
        "git_adapter",
        "go_adapter",
        "gradle_adapter",
        "helm_adapter",
        "java_adapter",
        "just_adapter",
        "kubectl_adapter",
        "make_adapter",
        "maven_adapter",
        "npm_adapter",
        "opencode_adapter",
        "pip_adapter",
        "pnpm_adapter",
        "podman_adapter",
        "powershell",
        "python_adapter",
        "ssh_adapter",
        "task_adapter",
        "uv_adapter",
        "vercel_adapter",
        "vscode_terminal",
        "wrangler_adapter",
        "yarn_adapter",
    ]
]

FORBIDDEN_PERMISSIONS = [
    "tabs",
    "clipboardRead",
    "clipboardWrite",
    "notifications",
    "webRequest",
    "downloads",
    "history",
    "bookmarks",
    "cookies",
    "management",
]

DOM_WALK_MARKERS = [
    "document.querySelector",
    "document.querySelectorAll",
    "document.getElementsByTagName",
    "document.getElementsByClassName",
    "document.getElementById",
    "document.all",
]


def _read(name: str) -> str:
    path = EXTENSION_DIR / name
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


manifest = _read("manifest.json")
background = _read("background.js")
options_html = _read("options.html")
options_js = _read("options.js")
options_css = _read("options.css")
result_html = _read("result.html")
result_js = _read("result.js")
result_css = _read("result.css")
pair_html = _read("pair.html")
pair_js = _read("pair.js")
pair_css = _read("pair.css")

try:
    MANIFEST = json.loads(manifest)
except json.JSONDecodeError:
    MANIFEST = {}


class _HTMLParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[list[object]] = []
        self._stack: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        index = len(self.records)
        self.records.append([tag, dict(attrs), ""])
        self._stack.append(index)

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self.records.append([tag, dict(attrs), ""])

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._stack) - 1, -1, -1):
            if self.records[self._stack[i]][0] == tag:
                del self._stack[i]
                break

    def handle_data(self, data: str) -> None:
        if self._stack:
            record = self.records[self._stack[-1]]
            record[2] += data


def _parse_html(text: str) -> _HTMLParser:
    parser = _HTMLParser()
    parser.feed(text)
    return parser


def _text_of(parser: _HTMLParser, tag: str) -> str:
    for record in parser.records:
        if record[0] == tag:
            return str(record[2]).strip()
    return ""


def _element_ids(parser: _HTMLParser) -> set[str]:
    return {
        str(record[1]["id"])
        for record in parser.records
        if isinstance(record[1], dict) and "id" in record[1]
    }


def _by_id(parser: _HTMLParser, element_id: str) -> list[object] | None:
    for record in parser.records:
        if isinstance(record[1], dict) and record[1].get("id") == element_id:
            return record
    return None


def _select_options(parser: _HTMLParser) -> list[tuple[str, str]]:
    options: list[tuple[str, str]] = []
    for record in parser.records:
        if record[0] == "option":
            label = str(record[2]).strip()
            value = ""
            if isinstance(record[1], dict):
                value = str(record[1].get("value", ""))
            options.append((label, value))
    return options


def _script_srcs(parser: _HTMLParser) -> list[str]:
    srcs: list[str] = []
    for record in parser.records:
        if record[0] == "script":
            if isinstance(record[1], dict):
                srcs.append(str(record[1].get("src", "")))
    return srcs


def _javascript_files() -> list[str]:
    return ["background.js", "options.js", "result.js", "pair.js"]


def _porcelain() -> list[str]:
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
        cwd=EXTENSION_DIR.parent,
    )
    return result.stdout.splitlines()


def _changed_paths() -> list[str]:
    paths: list[str] = []
    for line in _porcelain():
        fields = line.split()
        if len(fields) >= 2:
            paths.append(fields[-1])
    return paths


def _native_message_fields() -> list[str]:
    match = re.search(
        r"sendNativeMessage\(\s*[^,]+,\s*\{([^}]*)\}\s*\)",
        background,
        re.DOTALL,
    )
    assert match is not None
    fields: list[str] = []
    for part in match.group(1).split(","):
        if ":" in part:
            fields.append(part.split(":", 1)[0].strip())
    return fields


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


def test_manifest_is_valid_json() -> None:
    try:
        parsed = json.loads(manifest)
    except json.JSONDecodeError as exc:
        raise AssertionError("manifest is not valid JSON") from exc
    assert isinstance(parsed, dict)


def test_manifest_version_exact() -> None:
    assert MANIFEST.get("manifest_version") == 3


def test_manifest_name_exact() -> None:
    assert MANIFEST.get("name") == "PEEP — Bring Your Own Builder"


def test_manifest_version_string_exact() -> None:
    assert MANIFEST.get("version") == "0.1.0"


def test_manifest_permissions_exact() -> None:
    assert MANIFEST.get("permissions") == [
        "activeTab",
        "scripting",
        "storage",
        "nativeMessaging",
    ]


def test_manifest_native_messaging_permission_exists() -> None:
    assert "nativeMessaging" in MANIFEST.get("permissions", [])


def test_manifest_localhost_host_permission_removed() -> None:
    assert "host_permissions" not in MANIFEST


def test_manifest_no_localhost_url() -> None:
    assert "127.0.0.1" not in manifest
    assert "8765" not in manifest


def test_manifest_background_worker_exact() -> None:
    assert MANIFEST.get("background", {}).get("service_worker") == "background.js"


def test_manifest_background_type_module() -> None:
    assert MANIFEST.get("background", {}).get("type") == "module"


def test_manifest_action_title_exact() -> None:
    assert MANIFEST.get("action", {}).get("default_title") == "Activate PEEP"


def test_manifest_no_popup() -> None:
    assert "popup" not in MANIFEST.get("action", {})


def test_manifest_options_page_exact() -> None:
    assert MANIFEST.get("options_page") == "options.html"


def test_manifest_content_security_policy_exact() -> None:
    assert MANIFEST.get("content_security_policy") == {
        "extension_pages": "script-src 'self'; object-src 'self'"
    }


def test_manifest_no_content_scripts() -> None:
    assert "content_scripts" not in MANIFEST


def test_manifest_no_optional_permissions() -> None:
    assert "optional_permissions" not in MANIFEST


def test_manifest_no_forbidden_sensitive_permission() -> None:
    permissions = set(MANIFEST.get("permissions", []))
    assert permissions.isdisjoint(FORBIDDEN_PERMISSIONS)


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------


def test_all_authorized_extension_files_exist() -> None:
    for name in EXTENSION_FILES:
        assert (EXTENSION_DIR / name).exists(), name


def test_no_unexpected_file_under_extension() -> None:
    assert sorted(os.listdir(EXTENSION_DIR)) == sorted(EXTENSION_FILES)


def test_html_files_contain_no_inline_scripts() -> None:
    for name in ("options.html", "result.html", "pair.html"):
        assert not re.search(r"<script(?![^>]*\bsrc=)", _read(name))


def test_html_references_only_canonical_scripts() -> None:
    assert _script_srcs(_parse_html(options_html)) == ["options.js"]
    assert _script_srcs(_parse_html(result_html)) == ["result.js"]
    assert _script_srcs(_parse_html(pair_html)) == []


def test_css_files_have_no_remote_imports() -> None:
    for name in ("options.css", "result.css", "pair.css"):
        text = _read(name)
        assert "@import" not in text
        assert "url(" not in text


def test_javascript_no_remote_script_loading() -> None:
    for name in _javascript_files():
        text = _read(name)
        assert "importScripts(" not in text
        assert 'createElement("script")' not in text
        assert "createElement('script')" not in text


def test_javascript_no_eval() -> None:
    for name in _javascript_files():
        assert not re.search(r"\beval\s*\(", _read(name))


def test_javascript_no_new_function() -> None:
    for name in _javascript_files():
        assert "new Function" not in _read(name)


def test_javascript_no_clipboard_api() -> None:
    for name in _javascript_files():
        assert "navigator.clipboard" not in _read(name)


def test_javascript_no_document_body_extraction() -> None:
    for name in _javascript_files():
        assert "document.body" not in _read(name)


def test_javascript_no_wildcard_urls() -> None:
    for name in _javascript_files():
        text = _read(name)
        assert "<all_urls>" not in text
        assert "*://" not in text


# ---------------------------------------------------------------------------
# Background transport
# ---------------------------------------------------------------------------


def test_background_one_action_listener() -> None:
    assert background.count("chrome.action.onClicked.addListener") == 1


def test_background_reads_builder_from_local_storage() -> None:
    assert 'chrome.storage.local.get(["builder"])' in background


def test_background_opens_options_when_unconfigured() -> None:
    assert "chrome.runtime.openOptionsPage()" in background
    assert 'chrome.runtime.getURL("pair.html")' not in background


def test_background_one_selection_injection() -> None:
    assert background.count("chrome.scripting.executeScript") == 1


def test_background_selection_uses_getSelection() -> None:
    assert "getSelection" in background


def test_background_selection_does_not_walk_dom() -> None:
    for marker in DOM_WALK_MARKERS:
        assert marker not in background


def test_background_empty_selection_badge_none() -> None:
    assert 'setBadge("NONE")' in background


def test_background_empty_selection_skips_send() -> None:
    assert background.index('setBadge("NONE")') < background.index(
        "const result = await sendToNativeHost("
    )


def test_background_uses_send_native_message() -> None:
    assert "chrome.runtime.sendNativeMessage(" in background


def test_background_native_host_name_exact() -> None:
    assert '"com.archetron.peep"' in background
    assert NATIVE_HOST_NAME not in options_js


def test_background_native_host_name_not_configurable() -> None:
    assert background.count('"com.archetron.peep"') == 1
    assert "NATIVE_HOST_NAME" in background
    assert "com.archetron.peep" not in options_js
    assert "com.archetron.peep" not in manifest


def test_background_message_contains_only_builder_and_contract() -> None:
    assert _native_message_fields() == ["builder", "contract"]


def test_background_contract_not_trimmed() -> None:
    assert ".trim()" not in background


def test_background_builder_passed_unchanged() -> None:
    match = re.search(
        r"sendNativeMessage\(\s*[^,]+,\s*\{([^}]*)\}\s*\)",
        background,
        re.DOTALL,
    )
    assert match is not None
    assert "builder: builder" in match.group(1)


def test_background_contract_passed_unchanged() -> None:
    match = re.search(
        r"sendNativeMessage\(\s*[^,]+,\s*\{([^}]*)\}\s*\)",
        background,
        re.DOTALL,
    )
    assert match is not None
    assert "contract: contract" in match.group(1)


def test_background_no_fetch_transport() -> None:
    assert "fetch(" not in background
    assert "XMLHttpRequest" not in background


def test_background_no_http_urls() -> None:
    assert "http://" not in background
    assert "https://" not in background
    assert "127.0.0.1" not in background
    assert "8765" not in background


def test_background_no_bridge_references() -> None:
    assert "bridge" not in background.lower()


def test_background_running_badge_exact() -> None:
    assert 'setBadge("RUN")' in background


def test_background_completed_badge_exact() -> None:
    assert 'setBadge("DONE")' in background


def test_background_blocked_badge_exact() -> None:
    assert 'setBadge("BLOCK")' in background


def test_background_unknown_badge_exact() -> None:
    assert 'setBadge("?")' in background


def test_background_error_badge_exact() -> None:
    assert 'setBadge("ERR")' in background


def test_background_result_uses_session_storage() -> None:
    assert "chrome.storage.session.set" in background


def test_background_result_not_in_local_storage() -> None:
    assert "chrome.storage.local.set" not in background


def test_background_result_page_url_canonical() -> None:
    assert 'chrome.runtime.getURL("result.html")' in background


def test_background_creates_only_result_tab() -> None:
    assert background.count("chrome.tabs.create") == 1
    assert background.count('chrome.runtime.getURL("result.html")') == 1


# ---------------------------------------------------------------------------
# Background result normalization
# ---------------------------------------------------------------------------


def test_background_requires_canonical_result_fields() -> None:
    for field in ("completed", "blocked", "exit_code", "report"):
        assert field in background


def test_background_preserves_status_derivation() -> None:
    for status in ("completed", "blocked", "unknown", "error"):
        assert status in background


def test_background_malformed_response_message_exact() -> None:
    assert '"Invalid response from PEEP native host"' in background


def test_background_native_host_unavailable_message_exact() -> None:
    assert '"PEEP native host unavailable"' in background


def test_background_checks_runtime_last_error() -> None:
    assert "chrome.runtime.lastError" in background


def test_background_last_error_maps_to_unavailable() -> None:
    segment = background[background.index("lastError") :]
    assert '"PEEP native host unavailable"' in segment


def test_background_builder_error_message_preserved() -> None:
    assert "typeof payload.error === \"string\"" in background


# ---------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------


def test_options_title_exact() -> None:
    assert _text_of(_parse_html(options_html), "title") == "PEEP Settings"


def test_options_heading_exact() -> None:
    assert _text_of(_parse_html(options_html), "h1") == "PEEP"


def test_options_byob_text_present() -> None:
    assert "Bring Your Own Builder" in options_html


def test_options_control_ids_exact() -> None:
    ids = _element_ids(_parse_html(options_html))
    assert ids == {"builder", "save", "status"}


def test_options_no_pair_again_button() -> None:
    assert "pair-again" not in options_html
    assert "Pair Again" not in options_html


def test_options_page_contains_no_token_input() -> None:
    record = _by_id(_parse_html(options_html), "token")
    assert record is None
    assert "token" not in options_html


def test_options_builder_order_exact() -> None:
    assert _select_options(_parse_html(options_html)) == CANONICAL_BUILDERS


def test_options_loads_builder_only() -> None:
    assert 'chrome.storage.local.get(["builder"])' in options_js


def test_options_saves_builder_only() -> None:
    assert "chrome.storage.local.set({ builder: builder })" in options_js
    assert "token" not in options_js


def test_options_success_message_exact() -> None:
    assert '"Saved"' in options_js


def test_options_missing_builder_message_exact() -> None:
    assert "Builder is required" in options_js


def test_options_no_pair_again_behavior() -> None:
    assert "pair" not in options_js.lower()
    assert "openPairPage" not in options_js


def test_options_no_transport() -> None:
    assert "fetch(" not in options_js
    assert "http://" not in options_js
    assert "127.0.0.1" not in options_js
    assert "sendNativeMessage" not in options_js


# ---------------------------------------------------------------------------
# Result page
# ---------------------------------------------------------------------------


def test_result_title_exact() -> None:
    assert _text_of(_parse_html(result_html), "title") == "PEEP Result"


def test_result_heading_exact() -> None:
    assert _text_of(_parse_html(result_html), "h1") == "PEEP Result"


def test_result_required_ids_exist() -> None:
    ids = _element_ids(_parse_html(result_html))
    assert ids == {"state", "exit-code", "report", "error"}


def test_result_report_element_is_pre() -> None:
    record = _by_id(_parse_html(result_html), "report")
    assert record is not None
    assert record[0] == "pre"


def test_result_reads_session_storage() -> None:
    assert "chrome.storage.session.get" in result_js


def test_result_does_not_read_local_storage() -> None:
    assert "chrome.storage.local" not in result_js


def test_result_report_uses_text_content() -> None:
    assert "reportElement.textContent" in result_js


def test_result_report_no_inner_html() -> None:
    assert "innerHTML" not in result_js


def test_result_canonical_state_labels_present() -> None:
    for label in ("Complete", "Blocked", "Unknown", "Error"):
        assert label in result_js


def test_result_missing_result_error_present() -> None:
    assert "No PEEP result is available" in result_js


def test_result_page_no_transport() -> None:
    assert "fetch(" not in result_js
    assert "sendNativeMessage" not in result_js
    assert "http://" not in result_js
    assert "XMLHttpRequest" not in result_js


# ---------------------------------------------------------------------------
# Pair page
# ---------------------------------------------------------------------------


def test_pair_files_exist() -> None:
    for name in ("pair.html", "pair.js", "pair.css"):
        assert (EXTENSION_DIR / name).exists(), name


def test_pair_title_exact() -> None:
    assert _text_of(_parse_html(pair_html), "title") == "PEEP"


def test_pair_heading_exact() -> None:
    assert _text_of(_parse_html(pair_html), "h1") == "PEEP"


def test_pair_message_exact() -> None:
    assert "Native messaging is configured during PEEP installation." in pair_html


def test_pair_page_has_no_form_controls() -> None:
    ids = _element_ids(_parse_html(pair_html))
    assert ids == set()


def test_pair_page_has_no_inline_script() -> None:
    assert not re.search(r"<script(?![^>]*\bsrc=)", pair_html)


def test_pair_js_no_transport() -> None:
    assert "fetch(" not in pair_js
    assert "http://" not in pair_js
    assert "127.0.0.1" not in pair_js
    assert "sendNativeMessage" not in pair_js


def test_pair_no_token() -> None:
    assert "token" not in pair_html.lower()
    assert "token" not in pair_js.lower()


def test_pair_no_pairing_behavior() -> None:
    assert "pairing" not in pair_html.lower()
    assert "pairing" not in pair_js.lower()
    assert "storage" not in pair_js


# ---------------------------------------------------------------------------
# Cross-cutting constraints
# ---------------------------------------------------------------------------


def test_absent_configuration_does_not_inspect_page() -> None:
    activate_start = background.index("async function activate(tab) {")
    activate_end = background.index("chrome.action.onClicked.addListener")
    activate_body = background[activate_start:activate_end]
    assert "chrome.runtime.openOptionsPage()" in activate_body
    assert activate_body.index("chrome.runtime.openOptionsPage()") < (
        activate_body.index("readSelectedContract(")
    )


def test_no_http_urls_remain_anywhere() -> None:
    for name in EXTENSION_FILES:
        text = _read(name)
        assert "http://" not in text
        assert "https://" not in text
        assert "127.0.0.1" not in text
        assert "8765" not in text


def test_no_bridge_or_token_anywhere() -> None:
    for name in EXTENSION_FILES:
        text = _read(name).lower()
        assert "bridge" not in text
        assert "token" not in text
        assert "x-peep-" not in text


def test_extension_uses_native_messaging() -> None:
    assert "nativeMessaging" in MANIFEST.get("permissions", [])
    assert "sendNativeMessage" in background
    assert "connectNative" not in background


def test_contracts_and_reports_absent_from_local_storage() -> None:
    assert "chrome.storage.local.set" not in background


def test_only_authorized_files_changed() -> None:
    authorized = {
        "src/peep/bridge_identity.py",
        "src/peep/bridge.py",
        "src/peep/cli.py",
        "src/peep/__init__.py",
        "src/peep/native_host.py",
        "tests/test_bridge_identity.py",
        "tests/test_bridge.py",
        "tests/test_cli.py",
        "tests/test_browser_extension.py",
        "tests/test_native_host.py",
        "src/peep/process_io.py",
        "tests/test_process_io.py",
    }
    for name in EXTENSION_FILES:
        authorized.add(f"browser_extension/{name}")
    for name in ADAPTER_FILES:
        authorized.add(name)
    for path in _changed_paths():
        assert path in authorized, path


def test_pyproject_toml_unchanged() -> None:
    result = subprocess.run(
        ["git", "diff", "--quiet", "--", "pyproject.toml"],
        cwd=EXTENSION_DIR.parent,
    )
    assert result.returncode == 0


def test_extension_imports_no_peep_python_module() -> None:
    for name in EXTENSION_FILES:
        text = _read(name)
        assert "from peep" not in text
        assert "import peep" not in text


def test_extension_no_subprocess_invocation() -> None:
    for name in EXTENSION_FILES:
        assert "subprocess" not in _read(name)
