"""MongoDB Atlas connection manager using PyMongo Async."""

from __future__ import annotations

from typing import Any
from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings


class DatabaseManager:
    """Manages lifecycle and collection access for PyMongo Async."""

    def __init__(self) -> None:
        self.client: AsyncMongoClient | None = None
        self.db: AsyncDatabase | None = None

    async def connect(self, settings: Settings) -> None:
        """Connect to MongoDB if MONGODB_URI is configured."""
        if not settings.mongodb_uri:
            self.client = None
            self.db = None
            return

        self.client = AsyncMongoClient(
            settings.mongodb_uri,
            serverSelectionTimeoutMS=5000,
        )
        self.db = self.client[settings.mongodb_db_name]
        await self.ensure_indexes()

    async def disconnect(self) -> None:
        """Close the async MongoDB client."""
        if self.client is not None:
            await self.client.close()
            self.client = None
            self.db = None

    async def ping(self) -> bool:
        """Return True if database connection is healthy."""
        if self.client is None:
            return False
        try:
            await self.client.admin.command("ping")
            return True
        except Exception:
            return False

    def is_connected(self) -> bool:
        return self.db is not None

    def collection(self, name: str) -> AsyncCollection[dict[str, Any]]:
        if self.db is None:
            raise RuntimeError("Database is not configured or not connected.")
        return self.db[name]

    @property
    def users(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("users")

    @property
    def candidate_profiles(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("candidate_profiles")

    @property
    def companies(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("companies")

    @property
    def opportunities(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("opportunities")

    @property
    def contacts(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("contacts")

    @property
    def saved_contacts(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("saved_contacts")

    @property
    def saved_opportunities(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("saved_opportunities")

    @property
    def candidate_matches(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("candidate_matches")

    @property
    def founders(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("founders")

    @property
    def outreach_emails(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("outreach_emails")

    @property
    def email_drafts(self) -> AsyncCollection[dict[str, Any]]:
        return self.collection("email_drafts")

    async def ensure_indexes(self) -> None:
        """Create idempotent indexes across core collections."""
        if self.db is None:
            return
        await self.users.create_index([("id", ASCENDING)], unique=True)
        await self.users.create_index([("email", ASCENDING)], unique=True)
        await self.candidate_profiles.create_index([("user_id", ASCENDING)], unique=True)

        await self.companies.create_index([("id", ASCENDING)], unique=True)
        await self.companies.create_index([("company_key", ASCENDING)], unique=True)
        await self.companies.create_index([("normalized_name", ASCENDING)])
        await self.companies.create_index([("company_name", ASCENDING)])
        await self.companies.create_index([("location", ASCENDING)])

        await self.opportunities.create_index([("id", ASCENDING)], unique=True)
        await self.opportunities.create_index([("source_row_number", ASCENDING)], unique=True)
        await self.opportunities.create_index([("company_id", ASCENDING)])
        await self.opportunities.create_index([("role", ASCENDING)])
        await self.opportunities.create_index([("location", ASCENDING)])
        await self.opportunities.create_index([("eligible_batches", ASCENDING)])

        await self.contacts.create_index([("id", ASCENDING)], unique=True)
        await self.contacts.create_index(
            [("company_id", ASCENDING), ("normalized_email", ASCENDING)],
            unique=True,
        )
        await self.contacts.create_index([("normalized_email", ASCENDING)])
        await self.contacts.create_index([("contact_type", ASCENDING)])
        await self.contacts.create_index([("verification_status", ASCENDING)])

        await self.saved_contacts.create_index(
            [("user_id", ASCENDING), ("contact_id", ASCENDING)],
            unique=True,
        )
        await self.saved_opportunities.create_index(
            [("user_id", ASCENDING), ("opportunity_id", ASCENDING)],
            unique=True,
        )
        await self.candidate_matches.create_index(
            [("user_id", ASCENDING), ("opportunity_id", ASCENDING)],
            unique=True,
        )
        await self.candidate_matches.create_index([("user_id", ASCENDING), ("overall_score", -1)])

        await self.founders.create_index([("id", ASCENDING)], unique=True)
        await self.founders.create_index([("company_id", ASCENDING)])
        await self.outreach_emails.create_index([("id", ASCENDING)], unique=True)
        await self.outreach_emails.create_index([("user_id", ASCENDING), ("updated_at", -1)])
        await self.outreach_emails.create_index([("user_id", ASCENDING), ("status", ASCENDING)])
        await self.outreach_emails.create_index([("user_id", ASCENDING), ("company_id", ASCENDING)])

        await self.email_drafts.create_index([("id", ASCENDING)], unique=True)
        await self.email_drafts.create_index([("user_id", ASCENDING), ("updated_at", -1)])
        await self.email_drafts.create_index([("user_id", ASCENDING), ("opportunity_id", ASCENDING)])


db_manager = DatabaseManager()
