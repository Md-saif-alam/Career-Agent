from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field

class InterviewQuestionSchema(BaseModel):
    question: str
    type: str  # enum: technical, behavioral, hr, coding
    suggestedAnswer: Optional[str] = ""
    userAnswer: Optional[str] = ""
    feedback: Optional[str] = ""

class InterviewInDB(BaseModel):
    jobId: str  # MongoDB Job ObjectId string
    userId: str  # MongoDB User ObjectId string
    title: str
    date: datetime
    location: Optional[str] = ""
    remindersSent: bool = False
    notes: Optional[str] = ""
    questions: List[InterviewQuestionSchema] = Field(default_factory=list)
    feedback: Optional[str] = ""
    createdAt: datetime = Field(default_factory=datetime.utcnow)
