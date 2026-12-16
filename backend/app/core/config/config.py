import os
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

_ROOT_ENV = Path(__file__).resolve().parents[4] / ".env"
load_dotenv(_ROOT_ENV if _ROOT_ENV.exists() else None)
load_dotenv()

CLERK_SECRET_KEY = os.environ["CLERK_SECRET_KEY"]
CLERK_JWT_KEY = os.getenv("CLERK_JWT_KEY")
DATABASE_URL = os.environ["DATABASE_URL"]

CLERK_AUTHORIZED_PARTIES = [
    origin.strip()
    for origin in os.getenv(
        "CLERK_AUTHORIZED_PARTIES",
        "http://localhost:5173",
    ).split(",")
    if origin.strip()
]

settings = SimpleNamespace(
    CLERK_SECRET_KEY=CLERK_SECRET_KEY,
    CLERK_JWT_KEY=CLERK_JWT_KEY,
    CLERK_AUTHORIZED_PARTIES=CLERK_AUTHORIZED_PARTIES,
    DATABASE_URL=DATABASE_URL,
)
