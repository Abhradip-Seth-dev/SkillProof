import asyncio
import fcntl
import json
import os
import pty
import struct
import termios

from app.sandbox.runtime import (
    ExecResult,
    SandboxError,
    SandboxHandle,
    SandboxPtySession,
    SandboxSpec,
    SandboxStats,
)


def build_docker_run_args(spec: SandboxSpec) -> list[str]:
    """Build hardened `docker run -d` arguments from a SandboxSpec."""
    policy = spec.policy
    host_dir = spec.host_workspace_dir.resolve()

    if "docker.sock" in str(host_dir):
        raise ValueError("Refusing to mount docker.sock into sandbox")

    args = [
        "run",
        "-d",
        "--name",
        f"sp-ws-{spec.workspace_id}",
        "--label",
        "skillproof.sandbox=true",
        "--label",
        f"skillproof.workspace_id={spec.workspace_id}",
        "--user",
        f"{policy.uid}:{policy.gid}",
        "--workdir",
        spec.container_workdir,
        "--cpus",
        str(policy.cpus),
        "--memory",
        f"{policy.memory_mb}m",
        "--memory-swap",
        f"{policy.memory_mb}m",
        "--pids-limit",
        str(policy.pids_limit),
        "--network",
        policy.network_mode,
        "--tmpfs",
        f"/tmp:rw,noexec,nosuid,nodev,size={policy.tmpfs_size_mb}m",
        "-v",
        f"{host_dir}:{spec.container_workdir}:rw",
    ]

    if policy.read_only_rootfs:
        args.append("--read-only")
    if policy.drop_all_capabilities:
        args.extend(["--cap-drop", "ALL"])
    if policy.no_new_privileges:
        args.extend(["--security-opt", "no-new-privileges:true"])
    if policy.oci_runtime:
        args.extend(["--runtime", policy.oci_runtime])

    for key, value in spec.env.items():
        args.extend(["-e", f"{key}={value}"])

    # Keep container alive without shell; commands run via `docker exec`
    args.extend([spec.image, "sleep", "infinity"])
    return args


class DockerSandboxRuntime:
    """OCI container runtime (Docker / rootless Docker / gVisor runsc)."""

    def __init__(self, docker_bin: str = "docker") -> None:
        self._docker = docker_bin

    async def _run_cli(
        self,
        args: list[str],
        timeout_seconds: int = 30,
    ) -> tuple[int, str, str, bool]:
        proc = await asyncio.create_subprocess_exec(
            self._docker,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(
                proc.communicate(),
                timeout=timeout_seconds,
            )
            return (
                proc.returncode or 0,
                stdout_b.decode("utf-8", errors="replace"),
                stderr_b.decode("utf-8", errors="replace"),
                False,
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return (-1, "", f"Command timed out after {timeout_seconds}s", True)

    async def provision(self, spec: SandboxSpec) -> SandboxHandle:
        spec.host_workspace_dir.mkdir(parents=True, exist_ok=True)
        args = build_docker_run_args(spec)
        code, stdout, stderr, timed_out = await self._run_cli(args, timeout_seconds=60)
        if timed_out or code != 0:
            raise SandboxError(
                f"Failed to provision sandbox for {spec.workspace_id}: {stderr.strip()}"
            )
        container_id = stdout.strip()
        return SandboxHandle(
            sandbox_id=container_id,
            workspace_id=spec.workspace_id,
            runtime_name=spec.policy.oci_runtime or "docker-oci",
        )

    async def exec_command(
        self,
        handle: SandboxHandle,
        command: list[str],
        timeout_seconds: int | None = None,
    ) -> ExecResult:
        if not command:
            raise ValueError("Command must not be empty")
        timeout = timeout_seconds or 30
        args = ["exec", handle.sandbox_id, *command]
        code, stdout, stderr, timed_out = await self._run_cli(
            args, timeout_seconds=timeout
        )
        return ExecResult(
            exit_code=code,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
        )

    async def get_stats(self, handle: SandboxHandle) -> SandboxStats:
        code, stdout, _stderr, timed_out = await self._run_cli(
            ["stats", "--no-stream", "--format", "{{json .}}", handle.sandbox_id],
            timeout_seconds=10,
        )
        if timed_out or code != 0 or not stdout.strip():
            return SandboxStats()
        try:
            raw = json.loads(stdout.strip().splitlines()[0])
            cpu_str = str(raw.get("CPUPerc", "")).rstrip("%")
            pids_str = str(raw.get("PIDs", ""))
            return SandboxStats(
                cpu_percent=float(cpu_str) if cpu_str else None,
                pids=int(pids_str) if pids_str.isdigit() else None,
            )
        except (ValueError, json.JSONDecodeError):
            return SandboxStats()

    async def destroy(self, handle: SandboxHandle) -> None:
        await self._run_cli(["rm", "-f", handle.sandbox_id], timeout_seconds=15)

    async def open_pty(
        self,
        handle: SandboxHandle,
        cols: int = 80,
        rows: int = 24,
    ) -> SandboxPtySession:
        master_fd, slave_fd = pty.openpty()
        _set_pty_winsize(master_fd, cols=cols, rows=rows)
        try:
            proc = await asyncio.create_subprocess_exec(
                self._docker,
                "exec",
                "-i",
                "-t",
                "-e",
                "TERM=xterm-256color",
                "-e",
                "PS1=skillproof:/workspace$ ",
                handle.sandbox_id,
                "/bin/sh",
                "-c",
                "if command -v bash >/dev/null 2>&1; then exec bash; else exec sh; fi",
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                close_fds=True,
            )
        except Exception:
            os.close(master_fd)
            os.close(slave_fd)
            raise

        os.close(slave_fd)
        os.set_blocking(master_fd, False)
        return DockerPtySession(master_fd=master_fd, proc=proc)


def _set_pty_winsize(fd: int, cols: int, rows: int) -> None:
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)


class DockerPtySession:
    """Async PTY bridge over a `docker exec -it` subprocess."""

    def __init__(self, master_fd: int, proc: asyncio.subprocess.Process) -> None:
        self._fd = master_fd
        self._proc = proc
        self._closed = False

    async def write(self, data: bytes) -> None:
        if self._closed or not data:
            return
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, os.write, self._fd, data)

    async def read(self, nbytes: int = 4096) -> bytes:
        if self._closed:
            return b""
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[bytes] = loop.create_future()

        def _on_readable() -> None:
            loop.remove_reader(self._fd)
            try:
                chunk = os.read(self._fd, nbytes)
            except OSError:
                chunk = b""
            if not fut.done():
                fut.set_result(chunk)

        loop.add_reader(self._fd, _on_readable)
        try:
            return await fut
        except asyncio.CancelledError:
            loop.remove_reader(self._fd)
            raise

    async def resize(self, cols: int, rows: int) -> None:
        if self._closed:
            return
        clamped_cols = max(20, min(300, cols))
        clamped_rows = max(5, min(120, rows))
        _set_pty_winsize(self._fd, cols=clamped_cols, rows=clamped_rows)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        loop = asyncio.get_running_loop()
        try:
            loop.remove_reader(self._fd)
        except Exception:
            pass
        try:
            os.close(self._fd)
        except OSError:
            pass
        if self._proc.returncode is None:
            self._proc.terminate()
            try:
                await asyncio.wait_for(self._proc.wait(), timeout=2)
            except asyncio.TimeoutError:
                self._proc.kill()
                await self._proc.wait()
