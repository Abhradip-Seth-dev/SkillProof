from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.routers.challanges import router as challange_router
from app.routers.skills import router as skills_router
from app.routers.submissons import router as submissions_router
from app.routers.users import router as user_router
from app.core.rabbitmq import connect_rabbitmq,disconnect_rabbitmq

@asynccontextmanager
async def lifespan(app:FastAPI):
    await connect_rabbitmq()
    yield
    await disconnect_rabbitmq()


app = FastAPI(lifespan=lifespan)

app.include_router(user_router)
app.include_router(challange_router)
app.include_router(skills_router)
app.include_router(submissions_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
