from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field

class AgentLogInDB(BaseModel):
    userId: str  # MongoDB User ObjectId string
    agentName: str
    actionTaken: str
    details: Optional[Any] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
