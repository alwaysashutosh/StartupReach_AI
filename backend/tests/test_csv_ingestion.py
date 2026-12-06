"""Tests for Openings_Sheet.csv ingestion and idempotency."""

from __future__ import annotations

import csv
from pathlib import Path
import pytest

from app.services.csv_ingestion import ingest_csv_to_db, prepare_ingestion_records


CSV_PATH = Path(__file__).resolve().parents[2] / "Openings_Sheet.csv"


class InMemoryUpdateResult:
    def __init__(self, upserted: bool) -> None:
        self.upserted_id = "stub" if upserted else None


class InMemoryAsyncCollection:
    """Lightweight async Mongo collection double for unit/integration testing."""

    def __init__(self) -> None:
        self.docs: list[dict] = []

    async def create_index(self, *args, **kwargs):
        return "ok"

    async def find_one(self, query: dict):
        for doc in self.docs:
            if all(doc.get(k) == v for k, v in query.items()):
                return dict(doc)
        return None

    async def insert_one(self, doc: dict):
        self.docs.append(dict(doc))
        return True

    async def delete_one(self, query: dict):
        for idx, doc in enumerate(self.docs):
            if all(doc.get(k) == v for k, v in query.items()):
                self.docs.pop(idx)
                return True
        return False

    async def update_one(self, filter_q: dict, update_q: dict, upsert: bool = False):
        for idx, doc in enumerate(self.docs):
            if all(doc.get(k) == v for k, v in filter_q.items()):
                updated = dict(doc)
                updated.update(update_q.get("$set", {}))
                self.docs[idx] = updated
                return InMemoryUpdateResult(upserted=False)

        if upsert:
            new_doc = dict(filter_q)
            new_doc.update(update_q.get("$setOnInsert", {}))
            new_doc.update(update_q.get("$set", {}))
            self.docs.append(new_doc)
            return InMemoryUpdateResult(upserted=True)
        return InMemoryUpdateResult(upserted=False)

    async def bulk_write(self, ops: list, ordered: bool = False):
        for op in ops:
            await self.update_one(op._filter, op._doc, upsert=op._upsert)
        return True

    async def update_many(self, filter_q: dict, update_q: dict):
        count = 0
        for idx, doc in enumerate(self.docs):
            if all(doc.get(k) == v for k, v in filter_q.items()):
                updated = dict(doc)
                updated.update(update_q.get("$set", {}))
                self.docs[idx] = updated
                count += 1
        return count

    async def count_documents(self, query: dict):
        return len(self._match(query))

    def _get_nested(self, doc: dict, key: str):
        cur = doc
        for part in key.split("."):
            if isinstance(cur, dict):
                cur = cur.get(part)
            else:
                return None
        return cur

    def _match(self, query: dict) -> list[dict]:
        matched = []
        for doc in self.docs:
            ok = True
            for k, v in query.items():
                if k == "$or":
                    continue
                val = self._get_nested(doc, k)
                if isinstance(v, dict):
                    if "$regex" in v:
                        if isinstance(val, list):
                            if not any(v["$regex"].lower() in str(x).lower() for x in val):
                                ok = False
                        elif v["$regex"].lower() not in str(val or "").lower():
                            ok = False
                    if "$in" in v:
                        if val not in v["$in"]:
                            ok = False
                    if "$gt" in v:
                        if not ((val or 0) > v["$gt"]):
                            ok = False
                    if "$gte" in v:
                        if not ((val or 0) >= v["$gte"]):
                            ok = False
                elif isinstance(val, list):
                    if v not in val:
                        ok = False
                elif val != v:
                    ok = False
            if ok and "$or" in query:
                or_ok = False
                for clause in query["$or"]:
                    for ck, cv in clause.items():
                        pattern = cv["$regex"].lower() if isinstance(cv, dict) else str(cv).lower()
                        cval = self._get_nested(doc, ck)
                        if isinstance(cval, list):
                            if any(pattern in str(x).lower() for x in cval):
                                or_ok = True
                        elif pattern in str(cval or "").lower():
                            or_ok = True
                ok = ok and or_ok
            if ok:
                matched.append(dict(doc))
        return matched

    def find(self, query: dict):
        return InMemoryCursor(self._match(query))


class InMemoryCursor:
    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    def sort(self, key_or_list, direction=1):
        if isinstance(key_or_list, str):
            self._docs.sort(key=lambda d: str(d.get(key_or_list) or ""), reverse=(direction < 0))
        elif isinstance(key_or_list, list):
            for k, d in reversed(key_or_list):
                self._docs.sort(
                    key=lambda doc: (
                        doc.get(k) if isinstance(doc.get(k), (int, float)) else str(doc.get(k) or "")
                    ),
                    reverse=(d < 0),
                )
        return self

    def skip(self, n: int):
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    async def to_list(self, length: int):
        return self._docs[:length]


class InMemoryDatabaseManager:
    def __init__(self) -> None:
        self.users = InMemoryAsyncCollection()
        self.candidate_profiles = InMemoryAsyncCollection()
        self.companies = InMemoryAsyncCollection()
        self.opportunities = InMemoryAsyncCollection()
        self.contacts = InMemoryAsyncCollection()
        self.saved_contacts = InMemoryAsyncCollection()
        self.saved_opportunities = InMemoryAsyncCollection()
        self.candidate_matches = InMemoryAsyncCollection()
        self.founders = InMemoryAsyncCollection()
        self.outreach_emails = InMemoryAsyncCollection()
        self.email_drafts = InMemoryAsyncCollection()

    def is_connected(self) -> bool:
        return True

    async def ping(self) -> bool:
        return True

    async def disconnect(self) -> None:
        return None


def test_prepare_ingestion_preserves_all_csv_rows_and_notes():
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        raw_rows = list(csv.DictReader(handle))

    companies, opportunities, contacts, summary = prepare_ingestion_records(CSV_PATH)

    assert summary.total_rows_read == len(raw_rows) == 469
    assert summary.opportunities_processed == 469
    assert summary.contacts_processed == len(contacts) == 451
    assert summary.rows_without_email == 30
    assert len(companies) == 448

    # Verify every original column including Notes is preserved verbatim
    for raw, opp in zip(raw_rows, opportunities):
        assert opp.raw_company == raw["Company"]
        assert opp.raw_role == raw["Role"]
        assert opp.raw_batch_eligible == raw["Batch Eligible"]
        assert opp.raw_compensation == raw["Compensation"]
        assert opp.raw_email_ids == raw["Email IDs"]
        assert opp.raw_location == raw["Location"]
        assert opp.raw_notes == raw["Notes"]


@pytest.mark.asyncio
async def test_ingest_csv_to_db_is_idempotent():
    db = InMemoryDatabaseManager()

    summary1 = await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)
    count_companies_1 = len(db.companies.docs)
    count_opps_1 = len(db.opportunities.docs)
    count_contacts_1 = len(db.contacts.docs)

    summary2 = await ingest_csv_to_db(CSV_PATH, db=db, dry_run=False)

    assert summary1.dry_run is False
    assert summary2.dry_run is False
    assert len(db.companies.docs) == count_companies_1 == 448
    assert len(db.opportunities.docs) == count_opps_1 == 469
    assert len(db.contacts.docs) == count_contacts_1 == 451
