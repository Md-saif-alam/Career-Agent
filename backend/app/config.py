import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PORT: int = 5000
    MONGODB_URI: str = "mongodb://127.0.0.1:27017/ai-career-agent"
    OPENAI_API_KEY: str
    JWT_SECRET: str = "super_secret_jwt_key_change_me_in_production"
    QDRANT_URL: str
    QDRANT_API_KEY: str
    TAVILY_API_KEY: str = ""
    SMTP_HOST: str = "smtp.mailtrap.io"
    SMTP_PORT: int = 2525
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SENDER_EMAIL: str = "noreply@aicareeragent.com"

    class Config:
        env_file = ".env"
        # Search in the workspace directory (which is parent of backend)
        env_file_encoding = "utf-8"
        extra = "ignore"

env_file_path = ".env"
if not os.path.exists(".env") and os.path.exists("../.env"):
    env_file_path = "../.env"

settings = Settings(_env_file=env_file_path)
