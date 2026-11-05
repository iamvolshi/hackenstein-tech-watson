__version__ = "0.1.0"

from peep.adapter import ExecutionAdapter
from peep.aider_adapter import AiderAdapter
from peep.amp_adapter import AmpAdapter
from peep.api import run_builder_contract, run_builder_file
from peep.aws_adapter import AwsAdapter
from peep.azure_adapter import AzureAdapter
from peep.bash import BashAdapter
from peep.boundary import (
    COMMAND_END_PREFIX,
    COMMAND_START_PREFIX,
    CommandEndBoundary,
    CommandStartBoundary,
    decode_command_end,
    decode_command_start,
    encode_command_end,
    encode_command_start,
)
from peep.bridge import (
    BRIDGE_HOST,
    DEFAULT_BRIDGE_PORT,
    MAX_REQUEST_BYTES,
    PAIRING_CODE_HEADER,
    TOKEN_HEADER,
    BridgeResponse,
    create_bridge_handler,
    create_bridge_server,
    encode_bridge_payload,
    execute_bridge_request,
    serialize_builder_result,
    serve_bridge,
)
from peep.bridge_identity import (
    BridgeIdentity,
    PairingState,
    default_bridge_identity_path,
    generate_bridge_token,
    generate_pairing_code,
    load_bridge_identity,
    load_or_create_bridge_identity,
    save_bridge_identity,
)
from peep.builder import BuilderSession
from peep.builders import (
    BUILDERS,
    BuilderDefinition,
    default_preference_path,
    get_builder,
    installed_builders,
    is_builder_installed,
    load_preferred_builder,
    save_preferred_builder,
)
from peep.cargo_adapter import CargoAdapter
from peep.claude_code_adapter import ClaudeCodeAdapter
from peep.cli import ADAPTERS, main
from peep.cmake_adapter import CMakeAdapter
from peep.cmd_adapter import CommandPromptAdapter
from peep.codex_adapter import CodexAdapter
from peep.command import (
    COMMAND_STATE_COMPLETED,
    COMMAND_STATE_CREATED,
    COMMAND_STATE_FAILED,
    COMMAND_STATE_RUNNING,
    PeepCommand,
    validate_command,
)
from peep.cursor_adapter import CursorAdapter
from peep.docker_adapter import DockerAdapter
from peep.docker_compose_adapter import DockerComposeAdapter
from peep.dotnet_adapter import DotnetAdapter
from peep.events import (
    COMMAND_COMPLETED,
    COMMAND_OBSERVED,
    EXECUTION_ERROR,
    EXECUTION_INTERRUPTED,
    EXECUTION_WARNING,
    OUTPUT_STDERR,
    OUTPUT_STDOUT,
    PEEP_ADAPTER_FAILED,
    PEEP_EVENT_DROPPED,
    PEEP_OUTPUT_TRUNCATED,
    PROCESS_EXITED,
    PROCESS_STARTED,
    SESSION_ENDED,
    SESSION_STARTED,
    PeepEvent,
    validate_event,
)
from peep.factory import EventFactory
from peep.gcloud_adapter import GCloudAdapter
from peep.gemini_cli_adapter import GeminiCLIAdapter
from peep.git_adapter import GitAdapter
from peep.go_adapter import GoAdapter
from peep.gradle_adapter import GradleAdapter
from peep.helm_adapter import HelmAdapter
from peep.host import ExecutionHost
from peep.java_adapter import JavaAdapter
from peep.just_adapter import JustAdapter
from peep.kubectl_adapter import KubectlAdapter
from peep.make_adapter import MakeAdapter
from peep.maven_adapter import MavenAdapter
from peep.native_host import (
    MAX_NATIVE_MESSAGE_BYTES,
    NativeMessagingError,
    encode_native_message,
    execute_native_request,
    read_native_message,
    run_native_host,
    serve_native_host,
    write_native_message,
)
from peep.npm_adapter import NpmAdapter
from peep.opencode_adapter import OpenCodeAdapter
from peep.pip_adapter import PipAdapter
from peep.pnpm_adapter import PnpmAdapter
from peep.podman_adapter import PodmanAdapter
from peep.powershell import PowerShellAdapter
from peep.python_adapter import PythonAdapter
from peep.replay import EventReplay
from peep.result import BuilderResult
from peep.session import (
    SESSION_STATE_ACTIVE,
    SESSION_STATE_CREATED,
    SESSION_STATE_ENDED,
    SESSION_STATE_FAILED,
    PeepSession,
    validate_session,
)
from peep.ssh_adapter import SSHAdapter
from peep.store import EventStore
from peep.subscription import EventSubscription
from peep.task_adapter import TaskAdapter
from peep.uv_adapter import UvAdapter
from peep.vercel_adapter import VercelAdapter
from peep.vscode_terminal import VSCodeTerminalAdapter
from peep.watch import EventWatch
from peep.wrangler_adapter import WranglerAdapter
from peep.yarn_adapter import YarnAdapter

__all__ = [
    "__version__",
    "main",
    "ADAPTERS",
    "PeepEvent",
    "validate_event",
    "EventStore",
    "PeepSession",
    "validate_session",
    "ExecutionHost",
    "ExecutionAdapter",
    "BuilderSession",
    "BuilderResult",
    "BUILDERS",
    "BuilderDefinition",
    "get_builder",
    "is_builder_installed",
    "installed_builders",
    "default_preference_path",
    "save_preferred_builder",
    "load_preferred_builder",
    "BRIDGE_HOST",
    "DEFAULT_BRIDGE_PORT",
    "MAX_REQUEST_BYTES",
    "TOKEN_HEADER",
    "PAIRING_CODE_HEADER",
    "BridgeResponse",
    "serialize_builder_result",
    "execute_bridge_request",
    "encode_bridge_payload",
    "create_bridge_handler",
    "create_bridge_server",
    "serve_bridge",
    "BridgeIdentity",
    "PairingState",
    "default_bridge_identity_path",
    "generate_bridge_token",
    "save_bridge_identity",
    "load_bridge_identity",
    "load_or_create_bridge_identity",
    "generate_pairing_code",
    "MAX_NATIVE_MESSAGE_BYTES",
    "NativeMessagingError",
    "encode_native_message",
    "read_native_message",
    "write_native_message",
    "execute_native_request",
    "serve_native_host",
    "run_native_host",
    "PowerShellAdapter",
    "BashAdapter",
    "CommandPromptAdapter",
    "PythonAdapter",
    "GitAdapter",
    "DockerAdapter",
    "DockerComposeAdapter",
    "OpenCodeAdapter",
    "SSHAdapter",
    "VSCodeTerminalAdapter",
    "ClaudeCodeAdapter",
    "CodexAdapter",
    "GeminiCLIAdapter",
    "CursorAdapter",
    "AiderAdapter",
    "AmpAdapter",
    "run_builder_contract",
    "run_builder_file",
    "AwsAdapter",
    "AzureAdapter",
    "GCloudAdapter",
    "WranglerAdapter",
    "VercelAdapter",
    "NpmAdapter",
    "PnpmAdapter",
    "YarnAdapter",
    "PipAdapter",
    "UvAdapter",
    "CargoAdapter",
    "MakeAdapter",
    "CMakeAdapter",
    "JustAdapter",
    "TaskAdapter",
    "GoAdapter",
    "DotnetAdapter",
    "JavaAdapter",
    "MavenAdapter",
    "GradleAdapter",
    "KubectlAdapter",
    "HelmAdapter",
    "PodmanAdapter",
    "EventReplay",
    "EventSubscription",
    "EventWatch",
    "EventFactory",
    "PeepCommand",
    "validate_command",
    "COMMAND_START_PREFIX",
    "COMMAND_END_PREFIX",
    "CommandStartBoundary",
    "CommandEndBoundary",
    "encode_command_start",
    "encode_command_end",
    "decode_command_start",
    "decode_command_end",
    "COMMAND_STATE_CREATED",
    "COMMAND_STATE_RUNNING",
    "COMMAND_STATE_COMPLETED",
    "COMMAND_STATE_FAILED",
    "SESSION_STATE_CREATED",
    "SESSION_STATE_ACTIVE",
    "SESSION_STATE_ENDED",
    "SESSION_STATE_FAILED",
    "SESSION_STARTED",
    "SESSION_ENDED",
    "PROCESS_STARTED",
    "PROCESS_EXITED",
    "COMMAND_OBSERVED",
    "COMMAND_COMPLETED",
    "OUTPUT_STDOUT",
    "OUTPUT_STDERR",
    "EXECUTION_WARNING",
    "EXECUTION_ERROR",
    "EXECUTION_INTERRUPTED",
    "PEEP_OUTPUT_TRUNCATED",
    "PEEP_EVENT_DROPPED",
    "PEEP_ADAPTER_FAILED",
]
