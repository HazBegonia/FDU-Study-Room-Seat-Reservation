from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base

BigIntPK = BigInteger().with_variant(Integer, "sqlite")

APPLICATION_STATUSES = {"PENDING", "APPROVED", "REJECTED", "EXPIRED", "CANCELLED"}
STEP_DECISIONS = {"PENDING", "APPROVED", "REJECTED", "EXPIRED", "SKIPPED"}


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class ApprovalFlow(Base):
    __tablename__ = "approval_flows"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    space_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    steps: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class RoomApplication(Base):
    __tablename__ = "room_applications"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    applicant_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    space_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    purpose: Mapped[str] = mapped_column(String(200), nullable=False)
    expected_people: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)
    current_step: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    steps: Mapped[list[ApprovalStep]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="ApprovalStep.step_no"
    )


class ApprovalStep(Base):
    __tablename__ = "approval_steps"
    __table_args__ = (
        UniqueConstraint("application_id", "step_no", name="uq_approval_steps_application_step"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("room_applications.id"), nullable=False
    )
    step_no: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_role: Mapped[str] = mapped_column(String(32), nullable=False)
    approver_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    decision: Mapped[str] = mapped_column(String(16), default="PENDING", nullable=False)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    application: Mapped[RoomApplication] = relationship(back_populates="steps")
