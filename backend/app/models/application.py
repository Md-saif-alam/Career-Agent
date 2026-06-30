from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

class TimelineEventSchema(BaseModel):
    status: str
    description: Optional[str] = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class ApplicationInDB(BaseModel):
    jobId: str  # MongoDB Job ObjectId string
    userId: str  # MongoDB User ObjectId string
    resumePath: Optional[str] = ""
    coverLetterText: Optional[str] = ""
    status: str = Field(default="pending_approval")  # enum: pending_approval, ready_to_apply, applying, applied, failed
    appliedAt: Optional[datetime] = None
    notes: Optional[str] = ""
    timeline: List[TimelineEventSchema] = Field(default_factory=list)
    createdAt: datetime = Field(default_factory=datetime.utcnow)
