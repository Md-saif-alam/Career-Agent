from datetime import datetime
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from app.database import db
from app.middleware.auth import get_current_user
from app.models import serialize_doc
from app.agents.job_search import run_job_search_workflow, run_job_ranking_workflow

router = APIRouter()

@router.get("")
async def get_jobs(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    # Sort by aiRating desc, then createdAt desc
    cursor = db.jobs.find({"userId": user_id}).sort([("aiRating", -1), ("createdAt", -1)])
    jobs = await cursor.to_list(length=500)
    return serialize_doc(jobs)

@router.get("/{id}")
async def get_job_by_id(id: str, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    job = await db.jobs.find_one({"_id": ObjectId(id), "userId": user_id})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return serialize_doc(job)

@router.post("", status_code=201)
async def create_job(request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    body["userId"] = user_id
    body["createdAt"] = datetime.utcnow()
    
    # Defaults
    if "status" not in body:
        body["status"] = "matching"
    if "aiRating" not in body:
        body["aiRating"] = 0
    if "atsScore" not in body:
        body["atsScore"] = 0
        
    result = await db.jobs.insert_one(body)
    body["_id"] = result.inserted_id
    return serialize_doc(body)

@router.put("/{id}/status")
async def update_job_status(id: str, request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    status_val = body.get("status")

    if not status_val:
        raise HTTPException(status_code=400, detail="Status value is required")

    job = await db.jobs.find_one_and_update(
        {"_id": ObjectId(id), "userId": user_id},
        {"$set": {"status": status_val}},
        return_document=True
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return serialize_doc(job)

@router.post("/search")
async def search_jobs(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    profile = await db.profiles.find_one({"userId": user_id})

    if not profile or not profile.get("skills"):
        raise HTTPException(
            status_code=400,
            detail="Please upload your resume and complete your profile first"
        )

    # 1. Run Job Search Workflow
    print(f"Starting job search workflow for user {user_id}...")
    found_jobs = await run_job_search_workflow(str(user_id), profile)

    # Save found jobs
    saved_jobs = []
    for j in found_jobs:
        exists = await db.jobs.find_one({
            "userId": user_id,
            "title": j.get("title"),
            "company": j.get("company")
        })
        if not exists:
            new_job = {
                "userId": user_id,
                "title": j.get("title"),
                "company": j.get("company"),
                "salary": j.get("salary"),
                "location": j.get("location"),
                "description": j.get("description"),
                "url": j.get("url"),
                "platform": j.get("platform"),
                "remoteStatus": j.get("remoteStatus", "unknown"),
                "skillsRequired": j.get("skillsRequired", []),
                "experienceRequired": j.get("experienceRequired", ""),
                "status": "matching",
                "aiRating": 0,
                "atsScore": 0,
                "rankingReason": "",
                "createdAt": datetime.utcnow()
            }
            res = await db.jobs.insert_one(new_job)
            new_job["_id"] = res.inserted_id
            saved_jobs.append(new_job)
        else:
            saved_jobs.append(exists)

    # 2. Rank saved jobs
    print(f"Ranking jobs for user {user_id}...")
    ranked_jobs = await run_job_ranking_workflow(str(user_id), profile, saved_jobs)

    return {
        "message": f"Successfully searched and ranked jobs. Found {len(found_jobs)} new opportunities.",
        "jobs": serialize_doc(ranked_jobs)
    }
