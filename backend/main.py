from fastapi import FastAPI

from app.routers.challanges import router as challange_router
from app.routers.skills import router as skills_router
from app.routers.users import router as user_router

app = FastAPI()

app.include_router(user_router)
app.include_router(challange_router)
app.include_router(skills_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
