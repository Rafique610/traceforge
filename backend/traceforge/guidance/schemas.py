import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["hint", "constraint", "question", "evidence", "change_request"]


class GuidanceCreate(BaseModel):
    kind: Kind
    text: str = Field(min_length=1, max_length=2000)


class GuidanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: uuid.UUID
    kind: Kind
    text: str
    created_at: datetime
    consumed: bool
