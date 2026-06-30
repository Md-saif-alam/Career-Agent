from datetime import datetime
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, Request
from app.database import db
from app.middleware.auth import get_current_user
from app.models import serialize_doc
from app.services.pdf import generate_resume_pdf
from app.agents.career_coach import run_career_coach_chat
from app.agents.resume_builder import optimize_resume
from app.agents.ats_analyzer import analyze_ats
from app.agents.skill_gap import analyze_skill_gap
from app.agents.workflow import run_supervisor_workflow

router = APIRouter()

@router.post("/chat")
async def career_coach_chat(request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    message = body.get("message")

    if not message:
        raise HTTPException(status_code=400, detail="Message is required")

    try:
        profile = await db.profiles.find_one({"userId": user_id})
        reply = await run_career_coach_chat(str(user_id), profile, message)

        # Log action
        await db.agentlogs.insert_one({
            "userId": user_id,
            "agentName": "Career Coach Agent",
            "actionTaken": "chat_response",
            "details": {"query": message, "length": len(reply)},
            "timestamp": datetime.utcnow()
        })

        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/supervisor")
async def trigger_supervisor(request: Request, current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    body = await request.json()
    message = body.get("message")

    if not message:
        raise HTTPException(status_code=400, detail="Command message is required")

    try:
        # Route execution through LangGraph
        response = await run_supervisor_workflow(str(user_id), message)
        return serialize_doc(response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/resume/optimize")
async def optimize_user_resume(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    try:
        profile = await db.profiles.find_one({"userId": user_id})
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")

        print("Optimizing resume achievements and layout...")
        optimized_fields = await optimize_resume(profile)

        # Update in Mongo
        profile = await db.profiles.find_one_and_update(
            {"userId": user_id},
            {"$set": optimized_fields},
            return_document=True
        )

        # Score ATS
        print("Re-analyzing ATS match...")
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

        # Log
        await db.agentlogs.insert_one({
            "userId": user_id,
            "agentName": "Resume Builder + ATS Analyzer",
            "actionTaken": "optimize_resume",
            "details": {"atsScore": ats_result.get("score", 0)},
            "timestamp": datetime.utcnow()
        })

        return {
            "message": "Resume optimized successfully",
            "profile": serialize_doc(profile)
        }
    except Exception as e:
        print("Resume optimization error:", str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/resume/download")
async def get_resume_pdf(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    profile = await db.profiles.find_one({"userId": user_id})
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    try:
        pdf_bytes = generate_resume_pdf(profile)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=resume.pdf"
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/skill-gap")
async def get_skill_gap_analysis(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    profile = await db.profiles.find_one({"userId": user_id})
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    try:
        # Aggregate job description keywords
        cursor = db.jobs.find({"userId": user_id}).limit(10)
        jobs = await cursor.to_list(length=10)
        job_descriptions = "\n".join([j.get("description", "") for j in jobs])

        print("Performing skill gap analysis...")
        gap_analysis = await analyze_skill_gap(profile, job_descriptions)

        # Update profile learning queue
        learning_progress = profile.get("learningProgress", [])
        current_progress_skills = [p.get("skill").lower() for p in learning_progress if p.get("skill")]
        
        updated_progress = list(learning_progress)
        missing_skills = gap_analysis.get("missingSkills", [])
        resources = gap_analysis.get("resourcesForSkills", {})

        for skill in missing_skills:
            if skill.lower() not in current_progress_skills:
                updated_progress.append({
                    "skill": skill,
                    "status": "Not Started",
                    "resources": resources.get(skill, ["Online Documentation"])
                })

        # Save to DB
        await db.profiles.update_one(
            {"userId": user_id},
            {"$set": {"learningProgress": updated_progress}}
        )

        # Log
        await db.agentlogs.insert_one({
            "userId": user_id,
            "agentName": "Skill Gap Analysis Agent",
            "actionTaken": "skill_gap_analysis",
            "details": {"missingSkillsCount": len(missing_skills)},
            "timestamp": datetime.utcnow()
        })

        return {
            "gapAnalysis": gap_analysis,
            "learningProgress": serialize_doc(updated_progress)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/dashboard/analytics")
async def get_dashboard_analytics(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    try:
        profile = await db.profiles.find_one({"userId": user_id})
        
        # Counts
        total_jobs_matched = await db.jobs.count_documents({"userId": user_id})
        interviews_count = await db.interviews.count_documents({"userId": user_id})

        # Applications aggregates
        app_stats = {
            "ready_to_apply": 0,
            "applying": 0,
            "applied": 0,
            "failed": 0
        }
        cursor = db.applications.find({"userId": user_id})
        async for app in cursor:
            status_val = app.get("status")
            if status_val in app_stats:
                app_stats[status_val] += 1

        # Learning progress aggregates
        skill_stats = {
            "completed": 0,
            "in_progress": 0,
            "not_started": 0
        }
        if profile and profile.get("learningProgress"):
            for progress_item in profile.get("learningProgress"):
                status_raw = progress_item.get("status", "Not Started").lower().replace(" ", "_")
                if status_raw in skill_stats:
                    skill_stats[status_raw] += 1

        return {
            "atsScore": profile.get("atsScore", 0) if profile else 0,
            "totalJobsMatched": total_jobs_matched,
            "applications": app_stats,
            "interviewsCount": interviews_count,
            "skills": skill_stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
