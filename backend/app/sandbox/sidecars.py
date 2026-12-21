import asyncio
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SidecarSpec:
    alias: str
    image: str
    env: dict[str, str] = field(default_factory=dict)
    readiness_cmd: tuple[str, ...] = ()
    memory_mb: int = 256
    cpus: float = 0.5


SUPPORTED_SIDECARS: dict[str, SidecarSpec] = {
    "postgres": SidecarSpec(
        alias="postgres",
        image="postgres:17-alpine",
        env={
            "POSTGRES_USER": "eval_user",
            "POSTGRES_PASSWORD": "eval_password",
            "POSTGRES_DB": "eval_db",
        },
        readiness_cmd=("pg_isready", "-U", "eval_user", "-d", "eval_db"),
        memory_mb=256,
        cpus=0.5,
    ),
    "redis": SidecarSpec(
        alias="redis",
        image="redis:latest",
        readiness_cmd=("redis-cli", "ping"),
        memory_mb=128,
        cpus=0.25,
    ),
}


def build_sidecar_run_args(
    eval_id: str,
    network_name: str,
    spec: SidecarSpec,
) -> list[str]:
    args = [
        "run",
        "-d",
        "--name",
        f"sp-sidecar-{eval_id}-{spec.alias}",
        "--network",
        network_name,
        "--network-alias",
        spec.alias,
        "--cpus",
        str(spec.cpus),
        "--memory",
        f"{spec.memory_mb}m",
        "--memory-swap",
        f"{spec.memory_mb}m",
        "--pids-limit",
        "64",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
    ]
    for k, v in spec.env.items():
        args.extend(["-e", f"{k}={v}"])
    args.append(spec.image)
    return args


class SidecarGroup:
    """Manages an isolated `--internal` Docker network and ephemeral sidecars."""

    def __init__(self, eval_id: str, docker_bin: str = "docker") -> None:
        self.eval_id = eval_id
        self.network_name = f"sp-net-{eval_id}"
        self._docker = docker_bin
        self._container_ids: list[str] = []
        self._network_created = False

    async def _run(self, args: list[str], timeout_s: int = 20) -> tuple[int, str, str]:
        proc = await asyncio.create_subprocess_exec(
            self._docker,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
            return (
                proc.returncode or 0,
                out.decode("utf-8", errors="replace"),
                err.decode("utf-8", errors="replace"),
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return (-1, "", "Timed out")

    async def start(self, service_names: list[str]) -> dict[str, str]:
        code, _out, err = await self._run(
            ["network", "create", "--internal", self.network_name]
        )
        if code != 0:
            raise RuntimeError(f"Failed to create internal network: {err.strip()}")
        self._network_created = True

        env_vars: dict[str, str] = {}
        try:
            for name in service_names:
                key = name.split(":")[0].lower()
                spec = SUPPORTED_SIDECARS.get(key)
                if spec is None:
                    raise ValueError(f"Unsupported sidecar service: {name}")

                args = build_sidecar_run_args(self.eval_id, self.network_name, spec)
                c_code, c_out, c_err = await self._run(args, timeout_s=30)
                if c_code != 0:
                    raise RuntimeError(
                        f"Failed to start sidecar {spec.alias}: {c_err.strip()}"
                    )
                cid = c_out.strip()
                self._container_ids.append(cid)

                if spec.readiness_cmd:
                    await self._wait_ready(cid, spec.readiness_cmd)

                if spec.alias == "postgres":
                    env_vars["DATABASE_URL"] = (
                        "postgresql+asyncpg://eval_user:eval_password@postgres:5432/eval_db"
                    )
                elif spec.alias == "redis":
                    env_vars["REDIS_URL"] = "redis://redis:6379/0"
            return env_vars
        except Exception:
            await self.teardown()
            raise

    async def _wait_ready(
        self, container_id: str, cmd: tuple[str, ...], retries: int = 20
    ) -> None:
        for _ in range(retries):
            code, _out, _err = await self._run(["exec", container_id, *cmd], timeout_s=5)
            if code == 0:
                return
            await asyncio.sleep(0.3)
        raise TimeoutError(f"Sidecar {container_id} failed readiness check")

    async def teardown(self) -> None:
        for cid in self._container_ids:
            await self._run(["rm", "-f", cid], timeout_s=10)
        self._container_ids.clear()
        if self._network_created:
            await self._run(["network", "rm", self.network_name], timeout_s=10)
            self._network_created = False
