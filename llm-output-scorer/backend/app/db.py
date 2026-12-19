"""SQLAlchemy persistence for analyses."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, Index, Integer, Text, create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    text: Mapped[str] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Per-scorer results kept as JSON: scorers are configurable, so the set of columns is not
    # fixed. Trade-off: no SQL aggregation per scorer (see docs/ARCHITECTURE.md).
    results_json: Mapped[str] = mapped_column(Text)
    total_latency_ms: Mapped[float] = mapped_column(Float)

    __table_args__ = (Index("ix_analyses_created_at_desc", created_at.desc()),)


@dataclass(frozen=True)
class AnalysisRecord:
    id: int
    created_at: datetime
    text: str
    reference: str | None
    results: dict[str, dict[str, Any]]
    total_latency_ms: float


def _to_record(row: Analysis) -> AnalysisRecord:
    created = row.created_at
    if created.tzinfo is None:  # SQLite drops tzinfo; everything we store is UTC
        created = created.replace(tzinfo=timezone.utc)
    return AnalysisRecord(
        id=row.id,
        created_at=created,
        text=row.text,
        reference=row.reference,
        results=json.loads(row.results_json),
        total_latency_ms=row.total_latency_ms,
    )


class Database:
    def __init__(self, url: str) -> None:
        parsed = make_url(url)
        kwargs: dict[str, Any] = {"pool_pre_ping": True}
        if parsed.get_backend_name() == "sqlite":
            kwargs["connect_args"] = {"check_same_thread": False}
            if parsed.database in (None, "", ":memory:"):
                # one shared connection, otherwise every connection sees its own empty DB
                kwargs["poolclass"] = StaticPool
            else:
                os.makedirs(os.path.dirname(os.path.abspath(parsed.database)), exist_ok=True)
        self.engine = create_engine(url, **kwargs)
        self._session = sessionmaker(self.engine, expire_on_commit=False)
        Base.metadata.create_all(self.engine)

    def session(self) -> Session:
        return self._session()

    def close(self) -> None:
        self.engine.dispose()

    def add(
        self,
        text: str,
        reference: str | None,
        results: dict[str, dict[str, Any]],
        total_latency_ms: float,
    ) -> AnalysisRecord:
        row = Analysis(
            created_at=datetime.now(timezone.utc),
            text=text,
            reference=reference,
            results_json=json.dumps(results),
            total_latency_ms=total_latency_ms,
        )
        with self.session() as session:
            session.add(row)
            session.commit()
            return _to_record(row)

    def get(self, analysis_id: int) -> AnalysisRecord | None:
        with self.session() as session:
            row = session.get(Analysis, analysis_id)
            return _to_record(row) if row else None

    def list(self, limit: int, offset: int) -> list[AnalysisRecord]:
        stmt = (
            select(Analysis)
            .order_by(Analysis.created_at.desc(), Analysis.id.desc())
            .limit(limit)
            .offset(offset)
        )
        with self.session() as session:
            return [_to_record(row) for row in session.scalars(stmt)]

    def count(self) -> int:
        with self.session() as session:
            return session.scalar(select(func.count()).select_from(Analysis)) or 0

    def ping(self) -> bool:
        try:
            with self.session() as session:
                session.execute(select(1))
            return True
        except Exception:  # noqa: BLE001
            return False
