from sqlalchemy import false
from sqlalchemy.ext.asyncio import (create_async_engine,async_sessionmaker,AsyncSession)
from app.core.config import settings

async_engine = create_async_engine(settings.DATABASE_URL, echo=False)

asyncSessionlocal = async_sessionmaker(bind=async_engine,class_=AsyncSession,expire_on_commit=False)

async def get_db():
    async with asyncSessionlocal() as db:
        try:
            yield db
        finally:
            await db.close()