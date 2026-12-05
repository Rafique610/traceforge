import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from traceforge.database import Base

KINDS = ("hint", "constraint", "question", "evidence", "change_request")


class EngineerGuidance(Base):
    """Guidance an engineer gives an incident. Only `consumed`/`consumed_at` ever change: they are
    set once, when an investigation hands the note to the model."""

    __tablename__ = "engineer_guidance"
    __table_args__ = (
        CheckConstraint(
            "kind in ('hint','constraint','question','evidence','change_request')",
            name="ck_engineer_guidance_kind",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
