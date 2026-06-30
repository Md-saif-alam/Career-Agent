from datetime import datetime
from bson import ObjectId
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, Request
from app.database import db
from app.middleware.auth import get_current_user
from app.models import serialize_doc
from app.services.parser import parse_resume
from app.services.qdrant import upsert_document
from app.agents.profile_analyzer import analyze_profile_workflow
from app.agents.ats_analyzer import analyze_ats

router = APIRouter()

@router.get("")
async def get_profile(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    profile = await db.profiles.find_one({"userId": user_id})

    if not profile:
        email = current_user.get("email", "")
        name = email.split("@")[0] if email else "Candidate"
        
        profile = {
            "userId": user_id,
            "personalInfo": {
                "email": email,
                "name": name,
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
        await db.profiles.insert_one(profile)
    else:
        updated = False
        if not profile.get("personalInfo", {}).get("email") and current_user.get("email"):
            profile["personalInfo"]["email"] = current_user.get("email")
            updated = True
        if not profile.get("personalInfo", {}).get("name") and current_user.get("email"):
            profile["personalInfo"]["name"] = current_user.get("email").split("@")[0]
            updated = True
        if updated:
            await db.profiles.update_one(
                {"_id": profile["_id"]},
                {"$set": {"personalInfo": profile["personalInfo"]}}
            )

    return serialize_doc(profile)

@router.put("")
async def update_profile(request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()

    # Avoid modifying core fields
    body.pop("_id", None)
    body.pop("userId", None)
    body.pop("createdAt", None)

    updated_profile = await db.profiles.find_one_and_update(
        {"userId": user_id},
        {"$set": body},
        return_document=True
    )
    if not updated_profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    return serialize_doc(updated_profile)

@router.post("/upload-resume")
async def upload_resume(
    resume: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user.get("_id")
    file_bytes = await resume.read()
    
    try:
        # 1. Parse text from buffer
        parsed_text = await parse_resume(file_bytes, resume.content_type)
        if not parsed_text or not parsed_text.strip():
            raise HTTPException(status_code=400, detail="Failed to extract text from resume")

        # 2. Save raw resume text in Profile
        await db.profiles.update_one(
            {"userId": user_id},
            {"$set": {"resumeText": parsed_text}}
        )

        # 3. Index resume text in Qdrant (RAG Pipeline)
        # Split text into chunks
        import re
        chunks = [c.strip() for c in re.split(r'\n\s*\n', parsed_text) if c.strip() and len(c.strip()) > 10]
        
        user_id_str = str(user_id)
        for i, chunk in enumerate(chunks):
            # Create a 24 character hex representation string for ID
            chunk_id = f"{user_id_str[:18]}{str(i).zfill(6)}"
            await upsert_document(
                chunk_id,
                chunk,
                {
                    "userId": user_id_str,
                    "type": "resume",
                    "chunkIndex": i
                }
            )

        # 4. Trigger Profile Analyzer Agent to extract details
        structured_profile = await analyze_profile_workflow(user_id_str, parsed_text)

        # 5. Calculate ATS Score
        ats_result = await analyze_ats(structured_profile)
        
        # Save ATS parameters
        structured_profile = await db.profiles.find_one_and_update(
            {"userId": user_id},
            {
                "$set": {
                    "atsScore": ats_result.get("score", 0),
                    "atsSuggestions": ats_result.get("suggestions", [])
                }
            },
            return_document=True
        )

        return {
            "message": "Resume uploaded and analyzed successfully",
            "profile": serialize_doc(structured_profile)
        }
    except Exception as e:
        print("Resume upload error:", str(e))
        raise HTTPException(status_code=500, detail=str(e))
