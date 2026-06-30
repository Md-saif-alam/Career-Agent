from datetime import datetime
from pydantic import BaseModel, Field

class NotificationInDB(BaseModel):
    userId: str  # MongoDB User ObjectId string
    message: str
    type: str = Field(default="system")  # enum: email, system, both
    readStatus: bool = False
    sentAt: datetime = Field(default_factory=datetime.utcnow)
