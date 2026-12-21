from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


class SandboxError(RuntimeError):
    """Base exception for sandbox runtime failures."""


class SandboxTimeoutError(SandboxError):
    """Raised when a sandbox command exceeds its execution timeout."""


@dataclass(frozen=True)
class SecurityPolicy:
    """Immutable sandbox hardening policy enforced on every container/VM."""

    uid: int = 10001
    gid: int = 10001
    read_only_rootfs: bool = True
    no_new_privileges: bool = True
    drop_all_capabilities: bool = True
    network_mode: str = "none"
    tmpfs_size_mb: int = 64
    pids_limit: int = 64
    cpus: float = 0.5
    memory_mb: int = 512
    command_timeout_seconds: int = 30
    oci_runtime: str | None = None  # e.g. "runsc" for gVisor on Linux

    def __post_init__(self) -> None:
        if self.uid == 0 or self.gid == 0:
            raise ValueError("Root UID/GID (0) is forbidden in sandbox policy")
        if self.pids_limit <= 0 or self.pids_limit > 256:
            raise ValueError("pids_limit must be between 1 and 256")
        if self.memory_mb < 64 or self.memory_mb > 2048:
            raise ValueError("memory_mb must be between 64 and 2048")
        if self.cpus <= 0 or self.cpus > 4.0:
            raise ValueError("cpus must be between 0 and 4.0")


@dataclass(frozen=True)
class SandboxSpec:
    workspace_id: str
    image: str
    host_workspace_dir: Path
    container_workdir: str = "/workspace"
    policy: SecurityPolicy = field(default_factory=SecurityPolicy)
    env: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SandboxHandle:
    sandbox_id: str
    workspace_id: str
    runtime_name: str


@dataclass(frozen=True)
class ExecResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


@dataclass(frozen=True)
class SandboxStats:
    cpu_percent: float | None = None
    memory_mb: float | None = None
    pids: int | None = None


class SandboxPtySession(Protocol):
    """Interactive PTY session attached to a sandbox."""

    async def write(self, data: bytes) -> None: ...

    async def read(self, nbytes: int = 4096) -> bytes: ...

    async def resize(self, cols: int, rows: int) -> None: ...

    async def close(self) -> None: ...


class SandboxRuntime(Protocol):
    """Abstract runtime interface supporting OCI/gVisor now and Firecracker later."""

    async def provision(self, spec: SandboxSpec) -> SandboxHandle: ...

    async def exec_command(
        self,
        handle: SandboxHandle,
        command: list[str],
        timeout_seconds: int | None = None,
    ) -> ExecResult: ...

    async def open_pty(
        self,
        handle: SandboxHandle,
        cols: int = 80,
        rows: int = 24,
    ) -> SandboxPtySession: ...

    async def get_stats(self, handle: SandboxHandle) -> SandboxStats: ...

    async def destroy(self, handle: SandboxHandle) -> None: ...
