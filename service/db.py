"""SQLAlchemy engine and session lifecycle adapted from Alemeno app/database.py."""

import os
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    LargeBinary,
    Numeric,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ident():
    return uuid4().hex


engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
Session = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()


class Workspace(Base):
    __tablename__ = "workspaces"
    id = Column(String, primary_key=True)
    created = Column(DateTime, default=now, nullable=False, index=True)


class Job(Base):
    __tablename__ = "jobs"
    id = Column(String, primary_key=True, default=ident)
    workspace = Column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source = Column(String, nullable=False)
    digest = Column(String, nullable=False)
    payload = Column(LargeBinary)
    stage = Column(String, default="queued", nullable=False)
    stages = Column(JSON, default=list)
    metrics = Column(JSON, default=dict)
    created = Column(DateTime, default=now, nullable=False)
    error = Column(String)
    __table_args__ = (UniqueConstraint("workspace", "source", "digest"),)


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(String, primary_key=True, default=ident)
    job = Column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace = Column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    source = Column(String, nullable=False)
    account = Column(String, nullable=False)
    ref = Column(String, nullable=False)
    day = Column(Date, nullable=False)
    merchant = Column(String, nullable=False)
    amount = Column(Numeric(14, 2), nullable=False)
    currency = Column(String, nullable=False)
    direction = Column(String, nullable=False)
    category = Column(String, nullable=False)
    status = Column(String, nullable=False)
    created = Column(DateTime, default=now, nullable=False)
    __table_args__ = (
        UniqueConstraint("workspace", "source", "account", "ref"),
        Index("tx_period", "workspace", "currency", "day"),
        Index("tx_category", "workspace", "category"),
        Index("tx_merchant", "workspace", "merchant"),
    )


class Rejection(Base):
    __tablename__ = "rejections"
    id = Column(Integer, primary_key=True)
    job = Column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    line = Column(Integer, nullable=False)
    reason = Column(String, nullable=False)
    raw = Column(JSON, nullable=False)


class Finding(Base):
    __tablename__ = "findings"
    id = Column(Integer, primary_key=True)
    workspace = Column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    currency = Column(String, nullable=False)
    evidence = Column(JSON, nullable=False)
