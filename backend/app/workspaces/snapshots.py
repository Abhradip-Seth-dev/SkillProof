import hashlib
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

IGNORED_DIRS = {"__pycache__", ".git", "node_modules", ".pytest_cache"}
MAX_SNAPSHOT_BYTES = 26_214_400  # 25 MB
MAX_SNAPSHOT_FILES = 500
CHUNK_SIZE = 65_536


class UnsafeSnapshotError(ValueError):
    """Raised when a snapshot archive violates path, symlink, or size limits."""


@dataclass(frozen=True)
class SnapshotArtifact:
    archive_path: Path
    sha256: str
    size_bytes: int


def create_workspace_snapshot(
    ws_dir: Path,
    snapshot_dir: Path,
    submission_id: UUID,
    max_bytes: int = MAX_SNAPSHOT_BYTES,
) -> SnapshotArtifact:
    base = ws_dir.resolve()
    if not base.exists():
        raise UnsafeSnapshotError("Workspace directory does not exist")

    snapshot_dir.mkdir(parents=True, exist_ok=True)
    archive_path = (snapshot_dir / f"{submission_id}.zip").resolve()

    total_raw = 0
    file_count = 0
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(base.rglob("*")):
            if item.is_symlink() or item.is_dir():
                continue
            rel = item.relative_to(base)
            if any(part in IGNORED_DIRS for part in rel.parts):
                continue
            file_count += 1
            if file_count > MAX_SNAPSHOT_FILES:
                raise UnsafeSnapshotError("Workspace exceeds max file count for snapshot")
            total_raw += item.stat().st_size
            if total_raw > max_bytes:
                raise UnsafeSnapshotError("Workspace exceeds max snapshot size (25 MB)")
            zf.write(item, arcname=rel.as_posix())

    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    return SnapshotArtifact(
        archive_path=archive_path,
        sha256=digest,
        size_bytes=archive_path.stat().st_size,
    )


def safe_extract_snapshot(
    archive_path: Path,
    dest_dir: Path,
    max_bytes: int = MAX_SNAPSHOT_BYTES,
    max_files: int = MAX_SNAPSHOT_FILES,
) -> None:
    dest_base = dest_dir.resolve()
    dest_base.mkdir(parents=True, exist_ok=True)

    total_written = 0
    file_count = 0

    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            # Reject symlinks (POSIX mode 0120000)
            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise UnsafeSnapshotError(f"Symlink not allowed in snapshot: {info.filename}")

            if info.is_dir():
                continue

            file_count += 1
            if file_count > max_files:
                raise UnsafeSnapshotError("Snapshot exceeds max file count")

            target = (dest_base / info.filename).resolve()
            if not target.is_relative_to(dest_base) or target == dest_base:
                raise UnsafeSnapshotError(f"Unsafe path in snapshot: {info.filename}")

            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                while True:
                    chunk = src.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total_written += len(chunk)
                    if total_written > max_bytes:
                        raise UnsafeSnapshotError("Snapshot exceeds uncompressed byte limit")
                    dst.write(chunk)
