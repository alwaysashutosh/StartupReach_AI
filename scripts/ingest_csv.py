"""CLI script to validate or run Openings_Sheet.csv ingestion into MongoDB."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import DatabaseManager
from app.services.csv_ingestion import ingest_csv_to_db, prepare_ingestion_records


async def _commit_to_db(csv_path: str) -> None:
    settings = get_settings()
    if not settings.mongodb_uri:
        raise RuntimeError(
            "MONGODB_URI is not set in environment/.env. Run without --commit for dry-run or configure MONGODB_URI."
        )
    db = DatabaseManager()
    await db.connect(settings)
    try:
        summary = await ingest_csv_to_db(csv_path=csv_path, db=db, dry_run=False)
        print(json.dumps(summary.model_dump(), indent=2))
    finally:
        await db.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Openings_Sheet.csv into MongoDB.")
    parser.add_argument(
        "--csv",
        default=str(ROOT_DIR / "Openings_Sheet.csv"),
        help="Path to Openings_Sheet.csv (default: repo root Openings_Sheet.csv)",
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Persist records to MongoDB. Without --commit, runs in dry-run mode.",
    )
    args = parser.parse_args()

    if not args.commit:
        _, _, _, summary = prepare_ingestion_records(args.csv)
        print(json.dumps(summary.model_dump(), indent=2))
    else:
        asyncio.run(_commit_to_db(args.csv))


if __name__ == "__main__":
    main()
