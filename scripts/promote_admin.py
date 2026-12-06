"""CLI helper to promote or demote an existing user to/from admin role in MongoDB."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import DatabaseManager


async def _set_role(email: str, role: str) -> None:
    settings = get_settings()
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI is not configured in .env.")
    db = DatabaseManager()
    await db.connect(settings)
    try:
        normalized = email.lower().strip()
        user = await db.users.find_one({"email": normalized})
        if not user:
            raise RuntimeError(f"No registered user found with email: {normalized}")
        await db.users.update_one({"email": normalized}, {"$set": {"role": role}})
        print(f"Updated {normalized} role -> {role}")
    finally:
        await db.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Promote or demote a StartupReach AI user.")
    parser.add_argument("--email", required=True, help="Registered user email address")
    parser.add_argument("--demote", action="store_true", help="Demote back to candidate role")
    args = parser.parse_args()
    asyncio.run(_set_role(args.email, "candidate" if args.demote else "admin"))


if __name__ == "__main__":
    main()
