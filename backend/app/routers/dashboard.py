from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.permissons import get_current_db_user
from app.db.connection import get_db
from app.models.models import user as User
from app.schemas.dashboard import DeveloperDashboardResponse
from app.services.dashboard.dashboard_service import get_developer_dashboard

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get("/me", response_model=DeveloperDashboardResponse)
async def get_my_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_db_user),
):
    return await get_developer_dashboard(db=db, user_id=current_user.id)
