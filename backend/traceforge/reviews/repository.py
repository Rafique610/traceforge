"""Reviews: add and read only."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from traceforge.reviews.models import Review


def add_review(db: Session, review: Review) -> Review:
    db.add(review)
    db.flush()
    return review


def get_review(db: Session, incident_id: uuid.UUID) -> Review | None:
    """The latest review (earlier rounds can only be `changes_requested`)."""
    stmt = select(Review).where(Review.incident_id == incident_id)
    return db.scalars(stmt.order_by(Review.created_at.desc(), Review.id).limit(1)).first()
