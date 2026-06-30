import os
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.services.qdrant import initialize_collection
from app.agents.interview_scheduler import check_and_schedule_reminders

# Route Imports
from app.routes import auth, profile, job, application, interview, notification, agent

# Helper for absolute path of frontend files
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "../../frontend"))

async def scan_reminders_loop():
    # Delay first run slightly to allow server setup
    await asyncio.sleep(5)
    while True:
        try:
            print("[Scheduler] Executing interview reminders check...")
            await check_and_schedule_reminders()
        except Exception as e:
            print("[Scheduler Exception]:", str(e))
        # Scan every 15 minutes (900 seconds)
        await asyncio.sleep(900)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize Qdrant collection
    await initialize_collection()
    
    # 2. Spawn interview reminder task
    scheduler_task = asyncio.create_task(scan_reminders_loop())
    
    yield
    
    # 3. Clean up background task on shutdown
    scheduler_task.cancel()
    try:
        await scheduler_task
    except asyncio.CancelledError:
        pass

app = FastAPI(
    title="CareerCopilot AI Backend",
    description="Python FastAPI backend migrating CareerCopilot MERN structure.",
    lifespan=lifespan
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(profile.router, prefix="/api/profile", tags=["Profile"])
app.include_router(job.router, prefix="/api/jobs", tags=["Jobs"])
app.include_router(application.router, prefix="/api/applications", tags=["Applications"])
app.include_router(interview.router, prefix="/api/interviews", tags=["Interviews"])
app.include_router(notification.router, prefix="/api/notifications", tags=["Notifications"])
app.include_router(agent.router, prefix="/api/agent", tags=["Agents"])

# Serve frontend static assets and fallback to SPA router index.html
@app.get("/{catchall:path}")
async def serve_spa_frontend(catchall: str):
    # Guard to prevent returning index.html for missing /api endpoints
    if catchall.startswith("api"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API endpoint not found"
        )

    # Check if direct file exists under frontend directory
    file_path = os.path.join(FRONTEND_DIR, catchall)
    if catchall and os.path.exists(file_path) and os.path.isfile(file_path):
        return FileResponse(file_path)

    # Fallback to serving index.html for single-page routing
    fallback_index = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(fallback_index):
        return FileResponse(fallback_index)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Frontend root not found"
    )
