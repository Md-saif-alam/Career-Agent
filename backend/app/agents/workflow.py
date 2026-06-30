import json
from typing import TypedDict, Optional, Any, Dict, List
from bson import ObjectId
from langgraph.graph import StateGraph, END
from app.database import db
from app.services.openai_client import openai_client

# Specialized Agent Imports
from app.agents.profile_analyzer import analyze_profile_workflow
from app.agents.resume_builder import optimize_resume
from app.agents.ats_analyzer import analyze_ats
from app.agents.job_search import run_job_search_workflow, run_job_ranking_workflow
from app.agents.cover_letter import generate_cover_letter
from app.agents.interview_prep import prepare_interview_questions
from app.agents.career_coach import run_career_coach_chat

# Define the Graph State
class AgentState(TypedDict):
    user_id: str
    command: str
    profile: Optional[dict]
    selected_agent: str
    reason: str
    result: Any

# 1. Supervisor Routing Node
async def supervisor_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    command_text = state["command"]
    
    # Fetch profile
    profile = await db.profiles.find_one({"userId": ObjectId(user_id)})

    planning_prompt = f"""
    You are the Supervisor Agent for an AI Career Assistant.
    Analyze the user request and decide which specialized agent workflow is required.
    
    Choose exactly one of the following agent targets:
    - 'profile_analyzer': Only if the user explicitly wants to parse, upload, analyze, or save their resume/profile details into the database.
    - 'resume_builder': Only if the user explicitly wants to rewrite, improve, optimize, or format their resume documents.
    - 'ats_analyzer': Only if the user wants to score, test, or check ATS compatibility of their resume.
    - 'job_search': if the user wants to search, crawl, look up, or plan job listings.
    - 'cover_letter': if the user wants to write, draft, or generate a cover letter.
    - 'interview_prep': if the user wants questions, preparations, HR training, or practice coding problems.
    - 'career_coach': if the user is asking a conversational question, requesting recommendations (like "what is the best job for me"), asking for career advice, chatting, or standard inquiries.

    IMPORTANT: If the user is asking a general or advice-seeking question (e.g. starting with "how", "what", "why", "suggest", "recommend", "advice about"), you must route it to 'career_coach'. Transactional agents like 'profile_analyzer' or 'resume_builder' only modify database records and do not return conversational advice text to the user.

    User Request: "{command_text}"

    Format output as a valid JSON object:
    {{
      "selectedAgent": "profile_analyzer" | "resume_builder" | "ats_analyzer" | "job_search" | "cover_letter" | "interview_prep" | "career_coach",
      "reason": "short explanation of why this agent was chosen"
    }}
    """

    selected_agent = "career_coach"
    reason = "Fallback to coach"

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": planning_prompt}],
            response_format={"type": "json_object"}
        )
        decision = json.loads(response.choices[0].message.content.strip())
        selected_agent = decision.get("selectedAgent", "career_coach")
        reason = decision.get("reason", "Parsed routing choice")
        print(f"[Supervisor Agent] Decision: {selected_agent}. Reason: {reason}")
    except Exception as e:
        print("[Supervisor Planning Error]:", str(e))

    # Log action in MongoDB
    await db.agentlogs.insert_one({
        "userId": ObjectId(user_id),
        "agentName": "Supervisor Agent",
        "actionTaken": "plan_routing",
        "details": {
            "commandText": command_text,
            "selectedAgent": selected_agent,
            "reason": reason
        },
        "timestamp": db.agentlogs.codec_options.tz_aware and db.agentlogs.codec_options.default_timezone or None
    } if hasattr(db.agentlogs, "codec_options") else {
        "userId": ObjectId(user_id),
        "agentName": "Supervisor Agent",
        "actionTaken": "plan_routing",
        "details": {
            "commandText": command_text,
            "selectedAgent": selected_agent,
            "reason": reason
        },
        "timestamp": None
    })
    # Wait, simple insert is fine without timezone check
    await db.agentlogs.insert_one({
        "userId": ObjectId(user_id),
        "agentName": "Supervisor Agent",
        "actionTaken": "plan_routing",
        "details": {
            "commandText": command_text,
            "selectedAgent": selected_agent,
            "reason": reason
        },
        "timestamp": ObjectId().generation_time
    })

    return {
        "selected_agent": selected_agent,
        "reason": reason,
        "profile": profile
    }

# 2. Sub-agent Nodes
async def profile_analyzer_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]
    
    if profile and profile.get("resumeText"):
        output = await analyze_profile_workflow(user_id, profile["resumeText"])
    else:
        output = "Please upload a resume first so the profile analyzer can parse it."

    return {"result": output}

async def resume_builder_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]
    
    if not profile:
        return {"result": "Profile not found. Please register first."}

    opt_result = await optimize_resume(profile)
    updated_profile = await db.profiles.find_one_and_update(
        {"userId": ObjectId(user_id)},
        {"$set": opt_result},
        return_document=True
    )
    return {
        "result": {
            "message": "Resume optimized successfully by Resume Builder Agent!",
            "profile": updated_profile
        }
    }

async def ats_analyzer_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]
    
    if not profile:
        return {"result": "Profile not found. Please upload a resume first."}

    score_result = await analyze_ats(profile)
    
    # Save ATS scores to profile in DB
    await db.profiles.update_one(
        {"userId": ObjectId(user_id)},
        {
            "$set": {
                "atsScore": score_result.get("score", 0),
                "atsSuggestions": score_result.get("suggestions", [])
            }
        }
    )

    return {
        "result": {
            "message": "ATS score computed by ATS Analyzer Agent.",
            "atsScore": score_result.get("score", 0),
            "suggestions": score_result.get("suggestions", [])
        }
    }

async def job_search_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]

    if not profile or not profile.get("skills"):
        return {"result": "Please complete your profile or upload a resume to plan a job search."}

    found_jobs = await run_job_search_workflow(user_id, profile)
    saved = []
    
    for j in found_jobs:
        # Check if exists
        exists = await db.jobs.find_one({
            "userId": ObjectId(user_id),
            "title": j.get("title"),
            "company": j.get("company")
        })
        if not exists:
            # Create a new job in DB
            new_job = {
                "userId": ObjectId(user_id),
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
                "rankingReason": ""
            }
            res = await db.jobs.insert_one(new_job)
            new_job["_id"] = res.inserted_id
            saved.append(new_job)
        else:
            saved.append(exists)

    # Rank the saved jobs
    ranked = await run_job_ranking_workflow(user_id, profile, saved)

    return {
        "result": {
            "message": f"Found and ranked {len(ranked)} jobs.",
            "jobs": ranked[:5]
        }
    }

async def cover_letter_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]
    
    # Get latest saved job
    default_job = await db.jobs.find_one(
        {"userId": ObjectId(user_id)},
        sort=[("createdAt", -1)]
    )

    if not profile or not default_job:
        return {"result": "Need a profile and at least one saved job to generate a cover letter."}

    cover_letter = await generate_cover_letter(profile, default_job)
    return {
        "result": {
            "message": f"Cover letter generated for {default_job.get('title')} at {default_job.get('company')}.",
            "coverLetter": cover_letter
        }
    }

async def interview_prep_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]
    
    # Get latest saved job
    target_job = await db.jobs.find_one(
        {"userId": ObjectId(user_id)},
        sort=[("createdAt", -1)]
    )

    if not profile or not target_job:
        return {"result": "Need a profile and at least one saved job to prepare interview questions."}

    questions = await prepare_interview_questions(profile, target_job)
    return {
        "result": {
            "message": f"Interview questions generated for {target_job.get('title')} at {target_job.get('company')}.",
            "questions": questions
        }
    }

async def career_coach_node(state: AgentState) -> Dict[str, Any]:
    user_id = state["user_id"]
    profile = state["profile"]
    command_text = state["command"]

    output = await run_career_coach_chat(user_id, profile, command_text)
    return {"result": output}

# Route conditional logic
def route_selection(state: AgentState) -> str:
    return state["selected_agent"]

# Assemble the Graph
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("supervisor", supervisor_node)
workflow.add_node("profile_analyzer", profile_analyzer_node)
workflow.add_node("resume_builder", resume_builder_node)
workflow.add_node("ats_analyzer", ats_analyzer_node)
workflow.add_node("job_search", job_search_node)
workflow.add_node("cover_letter", cover_letter_node)
workflow.add_node("interview_prep", interview_prep_node)
workflow.add_node("career_coach", career_coach_node)

# Set Entry Point
workflow.set_entry_point("supervisor")

# Set Conditional Edges
workflow.add_conditional_edges(
    "supervisor",
    route_selection,
    {
        "profile_analyzer": "profile_analyzer",
        "resume_builder": "resume_builder",
        "ats_analyzer": "ats_analyzer",
        "job_search": "job_search",
        "cover_letter": "cover_letter",
        "interview_prep": "interview_prep",
        "career_coach": "career_coach"
    }
)

# Connect sub-agents directly to END
workflow.add_edge("profile_analyzer", END)
workflow.add_edge("resume_builder", END)
workflow.add_edge("ats_analyzer", END)
workflow.add_edge("job_search", END)
workflow.add_edge("cover_letter", END)
workflow.add_edge("interview_prep", END)
workflow.add_edge("career_coach", END)

# Compile
compiled_workflow = workflow.compile()

async def run_supervisor_workflow(user_id: str, command_text: str) -> dict:
    initial_state = {
        "user_id": user_id,
        "command": command_text,
        "profile": None,
        "selected_agent": "career_coach",
        "reason": "",
        "result": None
    }
    
    final_state = await compiled_workflow.ainvoke(initial_state)
    
    return {
        "agentCalled": final_state.get("selected_agent", "career_coach"),
        "reason": final_state.get("reason", ""),
        "result": final_state.get("result")
    }
