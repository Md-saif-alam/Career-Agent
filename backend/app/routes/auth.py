from datetime import datetime, timedelta
import jwt
from bson import ObjectId
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, EmailStr
from app.config import settings
from app.database import db
from app.models.user import hash_password, verify_password

router = APIRouter()

class AuthRequest(BaseModel):
    email: EmailStr
    password: str

def generate_token(user_id: str) -> str:
    payload = {
        "id": user_id,
        "exp": datetime.utcnow() + timedelta(days=30)
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")

@router.post("/register", status_code=201)
async def register(body: AuthRequest):
    email_lower = body.email.lower().strip()
    
    # Check if user already exists
    user_exists = await db.users.find_one({"email": email_lower})
    if user_exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already exists"
        )

    # Hash password and create user
    hashed_pwd = hash_password(body.password)
    user_doc = {
        "email": email_lower,
        "password": hashed_pwd,
        "createdAt": datetime.utcnow()
    }
    result = await db.users.insert_one(user_doc)
    user_id = result.inserted_id

    # Automatically initialize empty profile for the user
    profile_doc = {
        "userId": user_id,
        "personalInfo": {
            "email": email_lower,
            "name": email_lower.split("@")[0],
            "title": "",
            "phone": "",
            "location": "",
            "website": "",
            "github": "",
            "linkedin": ""
        },
        "skills": [],
        "experience": [],
        "projects": [],
        "education": [],
        "certifications": [],
        "careerGoals": {
            "preferredRoles": [],
            "preferredSalary": "",
            "preferredLocations": [],
            "remotePreference": "any",
            "summary": ""
        },
        "resumeText": "",
        "atsScore": 0,
        "atsSuggestions": [],
        "learningProgress": [],
        "createdAt": datetime.utcnow()
    }
    await db.profiles.insert_one(profile_doc)

    token = generate_token(str(user_id))
    return {
        "token": token,
        "user": {
            "id": str(user_id),
            "email": email_lower
        }
    }

@router.post("/login")
async def login(body: AuthRequest):
    email_lower = body.email.lower().strip()

    user = await db.users.find_one({"email": email_lower})
    if user and verify_password(body.password, user.get("password")):
        user_id = str(user.get("_id"))
        token = generate_token(user_id)
        return {
            "token": token,
            "user": {
                "id": user_id,
                "email": user.get("email")
            }
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
