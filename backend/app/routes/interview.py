from datetime import datetime
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from app.database import db
from app.middleware.auth import get_current_user
from app.models import serialize_doc
from app.agents.interview_prep import prepare_interview_questions

router = APIRouter()

@router.get("")
async def get_interviews(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    # Emulate mongoose populate('jobId')
    cursor = db.interviews.aggregate([
        {"$match": {"userId": user_id}},
        {
            "$lookup": {
                "from": "jobs",
                "localField": "jobId",
                "foreignField": "_id",
                "as": "jobId"
            }
        },
        {"$unwind": {"path": "$jobId", "preserveNullAndEmptyArrays": True}},
        {"$sort": {"date": 1}}
    ])
    interviews = await cursor.to_list(length=500)
    return serialize_doc(interviews)

@router.post("", status_code=201)
async def create_interview(request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    
    job_id = body.get("jobId")
    title = body.get("title")
    date_str = body.get("date")

    if not job_id or not title or not date_str:
        raise HTTPException(
            status_code=400,
            detail="jobId, title, and date are required"
        )

    # Parse ISO date string
    try:
        # standard ISO format: 2026-06-30T15:00:00.000Z or similar
        # Python datetime fromisoformat handles zulu Z if replaced by +00:00
        date_clean = date_str.replace("Z", "+00:00")
        interview_date = datetime.fromisoformat(date_clean)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use ISO-8601 string."
        )

    interview_doc = {
        "jobId": ObjectId(job_id),
        "userId": user_id,
        "title": title,
        "date": interview_date,
        "location": body.get("location", ""),
        "notes": body.get("notes", ""),
        "remindersSent": False,
        "questions": [],
        "feedback": "",
        "createdAt": datetime.utcnow()
    }
    
    result = await db.interviews.insert_one(interview_doc)
    interview_doc["_id"] = result.inserted_id
    return serialize_doc(interview_doc)

@router.post("/{id}/prepare")
async def prepare_interview(id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    
    interview = await db.interviews.find_one({"_id": ObjectId(id), "userId": user_id})
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    job = await db.jobs.find_one({"_id": ObjectId(interview.get("jobId"))})
    profile = await db.profiles.find_one({"userId": user_id})

    if not job or not profile:
        raise HTTPException(
            status_code=400,
            detail="Associated job or profile not found."
        )

    print(f"Generating interview prep material for {interview.get('title')}...")
    questions = await prepare_interview_questions(profile, job)

    interview["questions"] = questions
    await db.interviews.replace_one({"_id": ObjectId(id)}, interview)

    return serialize_doc(interview)

@router.put("/{id}")
async def update_interview(id: str, request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()

    # Don't overwrite key identifiers
    body.pop("_id", None)
    body.pop("userId", None)
    body.pop("createdAt", None)
    
    if "date" in body:
        try:
            date_clean = body["date"].replace("Z", "+00:00")
            body["date"] = datetime.fromisoformat(date_clean)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid date format.")

    interview = await db.interviews.find_one_and_update(
        {"_id": ObjectId(id), "userId": user_id},
        {"$set": body},
        return_document=True
    )
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    return serialize_doc(interview)
