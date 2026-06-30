import asyncio
from datetime import datetime
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from app.database import db
from app.middleware.auth import get_current_user
from app.models import serialize_doc
from app.agents.application_decision import make_application_decision
from app.agents.cover_letter import generate_cover_letter
from app.agents.browser_automation import run_browser_automation
from app.agents.resume_builder import optimize_resume
from app.agents.ats_analyzer import analyze_ats
from app.agents.job_search import run_job_search_workflow, run_job_ranking_workflow

router = APIRouter()

# Background automation helper
async def run_automation_bg(app_id: ObjectId, user_id: str, job: dict, cover_letter_text: str):
    try:
        result = await run_browser_automation(user_id, job, cover_letter_text)
        if result.get("success"):
            await db.applications.update_one(
                {"_id": app_id},
                {
                    "$set": {
                        "status": "applied",
                        "appliedAt": datetime.utcnow()
                    },
                    "$push": {
                        "timeline": {
                            "status": "applied",
                            "description": f"Successfully submitted: {result.get('message')}",
                            "timestamp": datetime.utcnow()
                        }
                    }
                }
            )
            await db.jobs.update_one(
                {"_id": ObjectId(job["_id"])},
                {"$set": {"status": "applied"}}
            )
        else:
            await db.applications.update_one(
                {"_id": app_id},
                {
                    "$set": {"status": "failed"},
                    "$push": {
                        "timeline": {
                            "status": "failed",
                            "description": f"Submission failed: {result.get('error')}",
                            "timestamp": datetime.utcnow()
                        }
                    }
                }
            )
    except Exception as e:
        await db.applications.update_one(
            {"_id": app_id},
            {
                "$set": {"status": "failed"},
                "$push": {
                    "timeline": {
                        "status": "failed",
                        "description": f"Automation exception: {str(e)}",
                        "timestamp": datetime.utcnow()
                    }
                }
            }
        )

@router.get("")
async def get_applications(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    # Emulate populate('jobId') via aggregate lookup
    cursor = db.applications.aggregate([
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
        {"$sort": {"createdAt": -1}}
    ])
    apps = await cursor.to_list(length=500)
    return serialize_doc(apps)

@router.post("", status_code=201)
async def create_application(request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    
    job_id = body.get("jobId")
    status_val = body.get("status", "ready_to_apply")
    notes = body.get("notes", "")

    if not job_id:
        raise HTTPException(status_code=400, detail="jobId is required")

    app_doc = {
        "jobId": ObjectId(job_id),
        "userId": user_id,
        "notes": notes,
        "status": status_val,
        "timeline": [
            {
                "status": "Created",
                "description": "Application tracker initialized.",
                "timestamp": datetime.utcnow()
            }
        ],
        "createdAt": datetime.utcnow()
    }
    
    if status_val == "applied":
        app_doc["appliedAt"] = datetime.utcnow()

    result = await db.applications.insert_one(app_doc)
    app_doc["_id"] = result.inserted_id

    # Sync associated Job status
    if status_val == "applied":
        await db.jobs.update_one({"_id": ObjectId(job_id)}, {"$set": {"status": "applied"}})

    return serialize_doc(app_doc)

@router.put("/{id}/status")
async def update_application_status(id: str, request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    status_val = body.get("status")
    description = body.get("description", f"Status updated to {status_val}")

    if not status_val:
        raise HTTPException(status_code=400, detail="Status value is required")

    app = await db.applications.find_one({"_id": ObjectId(id), "userId": user_id})
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    app["status"] = status_val
    app["timeline"].append({
        "status": status_val,
        "description": description,
        "timestamp": datetime.utcnow()
    })

    if status_val == "applied":
        app["appliedAt"] = datetime.utcnow()

    await db.applications.replace_one({"_id": ObjectId(id)}, app)

    # Sync Job status
    if status_val in ["applied", "failed"]:
        job_status = "applied" if status_val == "applied" else "saved"
        await db.jobs.update_one({"_id": ObjectId(app["jobId"])}, {"$set": {"status": job_status}})

    return serialize_doc(app)

@router.post("/auto-apply")
async def trigger_auto_apply(
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user.get("_id")
    body = await request.json()
    job_id = body.get("jobId")

    if not job_id:
        raise HTTPException(status_code=400, detail="jobId is required")

    job = await db.jobs.find_one({"_id": ObjectId(job_id), "userId": user_id})
    profile = await db.profiles.find_one({"userId": user_id})

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not profile:
        raise HTTPException(status_code=400, detail="Profile not found")

    # 1. Decision Agent
    print(f"Running Decision Agent for Job: {job.get('title')}...")
    decision = await make_application_decision(profile, job)
    
    if decision.get("action") == "skip":
        return {
            "success": False,
            "action": "skip",
            "reason": decision.get("reason"),
            "message": f"Decision Agent chose to skip: {decision.get('reason')}"
        }

    # 2. Cover Letter Agent
    print("Generating customized cover letter...")
    cover_letter_text = await generate_cover_letter(profile, job)

    # Create/update application log
    app = await db.applications.find_one({"jobId": ObjectId(job_id), "userId": user_id})
    if not app:
        app = {
            "jobId": ObjectId(job_id),
            "userId": user_id,
            "status": "applying",
            "coverLetterText": cover_letter_text,
            "timeline": [
                {
                    "status": "applying",
                    "description": "Auto-apply sequence initiated.",
                    "timestamp": datetime.utcnow()
                }
            ],
            "createdAt": datetime.utcnow()
        }
        res = await db.applications.insert_one(app)
        app["_id"] = res.inserted_id
    else:
        app["status"] = "applying"
        app["coverLetterText"] = cover_letter_text
        app["timeline"].append({
            "status": "applying",
            "description": "Retriggered auto-apply sequence.",
            "timestamp": datetime.utcnow()
        })
        await db.applications.replace_one({"_id": app["_id"]}, app)

    # 3. Playwright browser automation in background
    print("Starting Playwright automation background task...")
    background_tasks.add_task(
        run_automation_bg,
        app["_id"],
        str(user_id),
        serialize_doc(job),
        cover_letter_text
    )

    return {
        "success": True,
        "action": "applying",
        "message": "Auto-application process started in the background using Playwright automation.",
        "coverLetter": cover_letter_text,
        "decisionReason": decision.get("reason")
    }

@router.post("/autopilot/run")
async def run_autopilot_pipeline(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    profile = await db.profiles.find_one({"userId": user_id})

    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Please register first.")

    print("[Autopilot] Starting Autopilot Pipeline...")

    # Step 1: Optimize Resume
    print("[Autopilot Step 1] Optimizing resume achievements...")
    optimized_fields = await optimize_resume(profile)
    profile = await db.profiles.find_one_and_update(
        {"userId": user_id},
        {"$set": optimized_fields},
        return_document=True
    )

    # Step 2: Recalculate ATS
    print("[Autopilot Step 2] Scoring resume ATS match...")
    ats_result = await analyze_ats(profile)
    profile = await db.profiles.find_one_and_update(
        {"userId": user_id},
        {
            "$set": {
                "atsScore": ats_result.get("score", 0),
                "atsSuggestions": ats_result.get("suggestions", [])
            }
        },
        return_document=True
    )

    # Step 3: Job Search Strategy & Fetch
    print("[Autopilot Step 3] Searching job matches...")
    found_jobs = await run_job_search_workflow(str(user_id), profile)
    saved_jobs = []
    
    for j in found_jobs:
        exists = await db.jobs.find_one({
            "userId": user_id,
            "title": j.get("title"),
            "company": j.get("company")
        })
        if not exists:
            new_j = {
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
            res = await db.jobs.insert_one(new_j)
            new_j["_id"] = res.inserted_id
            saved_jobs.append(new_j)
        else:
            saved_jobs.append(exists)

    # Step 4: Rank Jobs
    print("[Autopilot Step 4] Ranking job listings...")
    ranked_jobs = await run_job_ranking_workflow(str(user_id), profile, saved_jobs)
    if not ranked_jobs:
        return {"message": "Autopilot completed. No matching job opportunities found."}

    # Step 5: Decision Agent
    top_job = ranked_jobs[0]
    top_job_title = top_job.get("title")
    top_job_company = top_job.get("company")
    print(f"[Autopilot Step 5] Evaluating top match: {top_job_title} at {top_job_company}")
    decision = await make_application_decision(profile, top_job)

    if decision.get("action") == "skip":
        return {
            "message": f"Autopilot completed. Top job ({top_job_title} at {top_job_company}) was skipped by Decision Agent. Reason: {decision.get('reason')}",
            "job": serialize_doc(top_job)
        }

    # Step 6: Cover letter
    print("[Autopilot Step 6] Generating Cover Letter...")
    cover_letter_text = await generate_cover_letter(profile, top_job)

    # Step 7: Create Application with status "pending_approval"
    app = await db.applications.find_one({"jobId": top_job["_id"], "userId": user_id})
    if not app:
        app = {
            "jobId": top_job["_id"],
            "userId": user_id,
            "status": "pending_approval",
            "coverLetterText": cover_letter_text,
            "timeline": [
                {
                    "status": "pending_approval",
                    "description": "Autopilot drafted cover letter and paused for human approval.",
                    "timestamp": datetime.utcnow()
                }
            ],
            "createdAt": datetime.utcnow()
        }
        res = await db.applications.insert_one(app)
        app["_id"] = res.inserted_id
    else:
        app["status"] = "pending_approval"
        app["coverLetterText"] = cover_letter_text
        app["timeline"].append({
            "status": "pending_approval",
            "description": "Autopilot updated draft cover letter for review.",
            "timestamp": datetime.utcnow()
        })
        await db.applications.replace_one({"_id": app["_id"]}, app)

    # Update job status
    await db.jobs.update_one({"_id": top_job["_id"]}, {"$set": {"status": "matching"}})

    return {
        "message": "Autopilot workflow successfully completed! Draft cover letter and job fit details are pending your approval.",
        "application": serialize_doc(app),
        "job": serialize_doc(top_job),
        "decisionReason": decision.get("reason")
    }

@router.post("/{id}/approve")
async def approve_application(
    id: str,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user.get("_id")
    app = await db.applications.find_one({"_id": ObjectId(id), "userId": user_id})
    
    if not app:
        raise HTTPException(status_code=404, detail="Application tracker not found.")
        
    if app.get("status") != "pending_approval":
        raise HTTPException(status_code=400, detail="Application is not in pending approval state.")

    # Get job info
    job = await db.jobs.find_one({"_id": app["jobId"]})
    if not job:
        raise HTTPException(status_code=404, detail="Associated job details not found.")

    app["status"] = "applying"
    app["timeline"].append({
        "status": "applying",
        "description": "Application approved by user. Initiating Playwright submission...",
        "timestamp": datetime.utcnow()
    })
    await db.applications.replace_one({"_id": app["_id"]}, app)

    # Trigger Playwright browser automation
    background_tasks.add_task(
        run_automation_bg,
        app["_id"],
        str(user_id),
        serialize_doc(job),
        app.get("coverLetterText", "")
    )

    return {
        "message": "Application approved. Playwright automation is submitting the form in the background.",
        "application": serialize_doc(app)
    }
