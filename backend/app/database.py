from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

client = AsyncIOMotorClient(settings.MONGODB_URI)
# Get the database from URI (default is ai-career-agent)
db = client.get_default_database()
if db is None:
    db = client["ai-career-agent"]
