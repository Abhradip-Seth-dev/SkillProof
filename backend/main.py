import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import CLERK_AUTHORIZED_PARTIES

from app.routers.challanges import router as challange_router
from app.routers.dashboard import router as dashboard_router
from app.routers.evidence_reports import router as evidence_reports_router
from app.routers.skill_analytics import router as skill_analytics_router
from app.routers.skills import router as skills_router
from app.routers.submissons import router as submissions_router
from app.routers.terminal import router as terminal_router
from app.routers.users import router as user_router
from app.routers.workspaces import router as workspaces_router
from app.core.rabbitmq import connect_rabbitmq, disconnect_rabbitmq
from app.workspaces.reaper import run_workspace_reaper

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_rabbitmq()
    reaper_task = asyncio.create_task(run_workspace_reaper())
    try:
        yield
    finally:
        reaper_task.cancel()
        try:
            await reaper_task
        except asyncio.CancelledError:
            pass
        await disconnect_rabbitmq()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CLERK_AUTHORIZED_PARTIES or ["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_router)
app.include_router(challange_router)
app.include_router(skills_router)
app.include_router(submissions_router)
app.include_router(evidence_reports_router)
app.include_router(dashboard_router)
app.include_router(skill_analytics_router)
app.include_router(workspaces_router)
app.include_router(terminal_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
