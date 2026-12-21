from dataclasses import dataclass, field


@dataclass(frozen=True)
class TemplateSpec:
    id: str
    name: str
    base_image: str
    workdir: str = "/workspace"
    default_cpus: float = 0.5
    default_memory_mb: int = 512
    default_pids_limit: int = 64
    network_enabled: bool = True
    setup_commands: tuple[str, ...] = ()
    test_command: str = "pytest"
    sidecar_services: tuple[str, ...] = ()
    starter_files: dict[str, str] = field(default_factory=dict)


class TemplateNotFoundError(KeyError):
    """Raised when a requested workspace template ID does not exist."""


class TemplateRegistry:
    """In-memory registry of declarative workspace environment templates."""

    def __init__(self, templates: list[TemplateSpec] | None = None) -> None:
        items = templates if templates is not None else _DEFAULT_TEMPLATES
        self._templates: dict[str, TemplateSpec] = {t.id: t for t in items}

    def get(self, template_id: str) -> TemplateSpec:
        if template_id not in self._templates:
            raise TemplateNotFoundError(f"Unknown template: {template_id}")
        return self._templates[template_id]

    def list_all(self) -> list[TemplateSpec]:
        return list(self._templates.values())

    def register(self, template: TemplateSpec) -> None:
        self._templates[template.id] = template


# Interactive workspaces start EMPTY with network enabled and a universal
# polyglot Linux image (python3/pip, node/npm, pnpm, bun, git, curl) so
# developers can choose any stack and install packages from the terminal.
_DEFAULT_TEMPLATES: list[TemplateSpec] = [
    TemplateSpec(
        id="python-fastapi",
        name="Linux Sandbox (Polyglot)",
        base_image="skillproof-sandbox:latest",
        default_cpus=0.5,
        default_memory_mb=512,
        default_pids_limit=128,
        network_enabled=True,
        test_command="pytest -q",
        starter_files={},
    ),
    TemplateSpec(
        id="node-typescript",
        name="Linux Sandbox (Polyglot)",
        base_image="skillproof-sandbox:latest",
        default_cpus=0.5,
        default_memory_mb=512,
        default_pids_limit=128,
        network_enabled=True,
        test_command="npm test",
        starter_files={},
    ),
    TemplateSpec(
        id="react-node",
        name="Linux Sandbox (Polyglot)",
        base_image="skillproof-sandbox:latest",
        default_cpus=1.0,
        default_memory_mb=768,
        default_pids_limit=128,
        network_enabled=True,
        test_command="npm test",
        starter_files={},
    ),
    TemplateSpec(
        id="postgres-sandbox",
        name="Linux Sandbox (Polyglot + PostgreSQL)",
        base_image="skillproof-sandbox:latest",
        default_cpus=0.75,
        default_memory_mb=768,
        default_pids_limit=128,
        network_enabled=True,
        sidecar_services=("postgres:17",),
        test_command="pytest -q",
        starter_files={},
    ),
]
