import asyncio
import pytest

from app.db.connection import async_engine


@pytest.fixture(autouse=True)
def _dispose_engine_between_tests():
    yield
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is None:
        asyncio.run(async_engine.dispose())
