import shutil
from pathlib import Path

MAX_FILE_BYTES = 1_048_576  # 1 MB per file
MAX_WORKSPACE_BYTES = 26_214_400  # 25 MB total workspace quota
IGNORED_NAMES = {"__pycache__", ".git", "node_modules", ".pytest_cache"}


class FileAccessError(ValueError):
    """Raised on invalid path, traversal, or quota violation."""


class FileNotFoundInWorkspaceError(FileNotFoundError):
    """Raised when a requested file does not exist in the workspace."""


def _resolve_safe_path(ws_dir: Path, rel_path: str) -> Path:
    cleaned = rel_path.strip()
    if not cleaned or cleaned.startswith("/") or cleaned.startswith("\\"):
        raise FileAccessError("Path must be a non-empty relative path")

    base = ws_dir.resolve()
    candidate = (base / cleaned).resolve()
    if candidate == base:
        raise FileAccessError("Cannot operate on workspace root directory")
    if not candidate.is_relative_to(base):
        raise FileAccessError("Path traversal outside workspace is forbidden")

    return candidate


def _workspace_size_bytes(ws_dir: Path) -> int:
    total = 0
    for item in ws_dir.rglob("*"):
        if item.is_file() and not item.is_symlink():
            total += item.stat().st_size
    return total


def list_workspace_files(ws_dir: Path) -> list[dict]:
    base = ws_dir.resolve()
    if not base.exists():
        return []

    entries: list[dict] = []
    for item in base.rglob("*"):
        if item.is_symlink():
            continue
        rel = item.relative_to(base)
        if any(part in IGNORED_NAMES for part in rel.parts):
            continue
        entries.append(
            {
                "name": item.name,
                "path": rel.as_posix(),
                "is_dir": item.is_dir(),
                "size_bytes": None if item.is_dir() else item.stat().st_size,
            }
        )

    entries.sort(key=lambda e: (not e["is_dir"], e["path"]))
    return entries


def read_workspace_file(ws_dir: Path, rel_path: str) -> str:
    target = _resolve_safe_path(ws_dir, rel_path)
    if not target.exists():
        raise FileNotFoundInWorkspaceError(f"File not found: {rel_path}")
    if target.is_dir():
        raise FileAccessError("Cannot read a directory as text")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise FileAccessError("File exceeds maximum readable size (1 MB)")

    try:
        return target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise FileAccessError("Binary files cannot be opened in text editor") from exc


def write_workspace_file(
    ws_dir: Path,
    rel_path: str,
    content: str,
    max_workspace_bytes: int = MAX_WORKSPACE_BYTES,
) -> None:
    target = _resolve_safe_path(ws_dir, rel_path)
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_FILE_BYTES:
        raise FileAccessError("File exceeds maximum allowed size (1 MB)")

    if target.exists() and target.is_dir():
        raise FileAccessError("Target path is a directory")

    old_size = target.stat().st_size if target.exists() else 0
    projected = _workspace_size_bytes(ws_dir) - old_size + len(encoded)
    if projected > max_workspace_bytes:
        raise FileAccessError("Workspace disk quota exceeded")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encoded)


def rename_workspace_file(ws_dir: Path, old_path: str, new_path: str) -> None:
    src = _resolve_safe_path(ws_dir, old_path)
    dst = _resolve_safe_path(ws_dir, new_path)

    if not src.exists():
        raise FileNotFoundInWorkspaceError(f"Source not found: {old_path}")
    if dst.exists():
        raise FileAccessError(f"Destination already exists: {new_path}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    src.rename(dst)


def delete_workspace_file(ws_dir: Path, rel_path: str) -> None:
    target = _resolve_safe_path(ws_dir, rel_path)
    if not target.exists():
        raise FileNotFoundInWorkspaceError(f"Path not found: {rel_path}")
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()


def create_workspace_dir(ws_dir: Path, rel_path: str) -> None:
    target = _resolve_safe_path(ws_dir, rel_path)
    if target.exists() and not target.is_dir():
        raise FileAccessError(f"A file already exists at: {rel_path}")
    target.mkdir(parents=True, exist_ok=True)
    try:
        target.chmod(0o777)
    except OSError:
        pass
