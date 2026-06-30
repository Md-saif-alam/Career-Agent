from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

class JobInDB(BaseModel):
    userId: str  # MongoDB User ObjectId string
    title: str
    company: str
    salary: Optional[str] = ""
    experienceRequired: Optional[str] = ""
    skillsRequired: List[str] = Field(default_factory=list)
    description: Optional[str] = ""
    location: Optional[str] = ""
    remoteStatus: str = Field(default="unknown")  # enum: remote, hybrid, onsite, any, unknown
    url: Optional[str] = ""
    platform: Optional[str] = ""
    status: str = Field(default="matching")  # enum: matching, saved, applied, rejected, offered, skipped
    atsScore: int = 0
    aiRating: int = 0  # score out of 100
    rankingReason: Optional[str] = ""
    createdAt: datetime = Field(default_factory=datetime.utcnow)
