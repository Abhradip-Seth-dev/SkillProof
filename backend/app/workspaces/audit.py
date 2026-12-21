from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import ExecutionAudit


async def record_execution_audit(
    db: AsyncSession,
    action: str,
    user_id: UUID | None = None,
    workspace_id: UUID | None = None,
    command_redacted: str | None = None,
    exit_code: int | None = None,
    duration_ms: int | None = None,
) -> None:
    db.add(
        ExecutionAudit(
            user_id=user_id,
            workspace_id=workspace_id,
            action=action,
            command_redacted=command_redacted,
            exit_code=exit_code,
            duration_ms=duration_ms,
        )
    )
