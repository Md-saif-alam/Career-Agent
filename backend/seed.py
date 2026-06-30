import asyncio
import sys
from datetime import datetime, timedelta
from bson import ObjectId
from app.config import settings
from app.database import db
from app.models.user import hash_password
from app.services.qdrant import initialize_collection, upsert_document

async def seed_database():
    try:
        print("Connecting and cleaning MongoDB...")
        # 1. Clean existing collections
        await db.users.delete_many({})
        await db.profiles.delete_many({})
        await db.jobs.delete_many({})
        await db.applications.delete_many({})
        await db.interviews.delete_many({})
        await db.agentlogs.delete_many({})
        await db.notifications.delete_many({})

        # 2. Initialize Qdrant
        print("Initializing Qdrant collections...")
        await initialize_collection()

        # 3. Create default User
        print("Creating seed user...")
        hashed_pwd = hash_password("password123")
        user_doc = {
            "email": "candidate@example.com",
            "password": hashed_pwd,
            "createdAt": datetime.utcnow()
        }
        res = await db.users.insert_one(user_doc)
        user_id = res.inserted_id

        # 4. Create seed Profile
        print("Creating profile...")
        profile_doc = {
            "userId": user_id,
            "personalInfo": {
                "name": "Alex Developer",
                "title": "Full Stack Engineer",
                "phone": "555-0199",
                "email": "candidate@example.com",
                "location": "Seattle, WA",
                "website": "https://alexdev.io",
                "github": "https://github.com/alexdev",
                "linkedin": "https://linkedin.com/in/alexdev"
            },
            "skills": ["JavaScript", "TypeScript", "Node.js", "Express.js", "React", "MongoDB", "REST APIs", "Git", "Docker"],
            "experience": [
                {
                    "company": "TechWave Corp",
                    "role": "Junior Full Stack Engineer",
                    "location": "Seattle, WA",
                    "startDate": "Jun 2024",
                    "endDate": "Present",
                    "description": "Responsible for building server-side features in Node.js, managing schema migrations in MongoDB, and implementing user interfaces in React.",
                    "achievements": [
                        "Redesigned checkout page decreasing user cart dropoff rate by 14%",
                        "Migrated 5 critical endpoints to Express.js reducing API response latency by 20%"
                    ]
                }
            ],
            "projects": [
                {
                    "title": "E-Commerce Microservice API",
                    "description": "Designed a fully containerized inventory microservice architecture utilizing Express and Docker.",
                    "technologies": ["Node.js", "Docker", "MongoDB"],
                    "githubLink": "https://github.com/alexdev/ecommerce-api"
                }
            ],
            "education": [
                {
                    "school": "State University",
                    "degree": "Bachelor of Science",
                    "fieldOfStudy": "Computer Science",
                    "startDate": "2020",
                    "endDate": "2024"
                }
            ],
            "certifications": [],
            "careerGoals": {
                "preferredRoles": ["Full Stack Engineer", "Backend Developer"],
                "preferredSalary": "$110,000",
                "preferredLocations": ["Seattle, WA", "Remote"],
                "remotePreference": "remote",
                "summary": "Passionate software developer with 2+ years of aggregate experience building web applications. Eager to master backend orchestrations and vector search integrations."
            },
            "atsScore": 78,
            "atsSuggestions": [
                "Describe achievements in quantitative metrics.",
                "Detail more experience with Docker container setup.",
                "List target certifications in Cloud deployment."
            ],
            "learningProgress": [
                { "skill": "System Design", "status": "In Progress", "resources": ["System Design Primer Github", "ByteByteGo Course"] },
                { "skill": "Kubernetes", "status": "Not Started", "resources": ["Kubernetes Basics Tutorials"] },
                { "skill": "Docker", "status": "Completed", "resources": ["Docker official documentation", "Docker Deep Dive"] }
            ],
            "createdAt": datetime.utcnow()
        }
        await db.profiles.insert_one(profile_doc)

        # 5. Index Profile summary in Qdrant (RAG reference)
        print("Seeding Qdrant vector elements...")
        user_id_str = str(user_id)
        # Format matching JS slice(0, 18) + 999999
        chunk_id = f"{user_id_str[:18]}999999"
        summary_text = profile_doc["careerGoals"]["summary"]
        await upsert_document(
            chunk_id,
            summary_text,
            {
                "userId": user_id_str,
                "type": "resume",
                "label": "Summary"
            }
        )

        # 6. Create seed Jobs
        print("Seeding jobs...")
        jobs_docs = [
            {
                "userId": user_id,
                "title": "Full Stack Developer",
                "company": "NetScale Innovations",
                "salary": "$105,000 - $125,000",
                "experienceRequired": "2-4 years",
                "skillsRequired": ["Node.js", "React", "MongoDB", "JavaScript"],
                "description": "Seeking a Full Stack Developer to build out dashboard dashboards. You will work on real-time integrations, data visualization, and schema optimization using MongoDB and Express.",
                "location": "Seattle, WA",
                "remoteStatus": "hybrid",
                "platform": "Indeed",
                "url": "https://example.com/jobs/netscale-developer",
                "status": "saved",
                "aiRating": 88,
                "atsScore": 84,
                "rankingReason": "Matches preferred title, skills match is excellent (React/Node/MongoDB), and matches Seattle location preference.",
                "createdAt": datetime.utcnow()
            },
            {
                "userId": user_id,
                "title": "Node.js Backend Developer",
                "company": "DataStream Systems",
                "salary": "$115,000 - $135,000",
                "experienceRequired": "3+ years",
                "skillsRequired": ["Node.js", "TypeScript", "REST APIs", "Docker"],
                "description": "We are expanding our core backend services. You will design rest APIs, maintain container configurations in Docker, and build robust integration scripts using Node and TypeScript.",
                "location": "Remote",
                "remoteStatus": "remote",
                "platform": "LinkedIn",
                "url": "https://example.com/jobs/datastream-backend",
                "status": "matching",
                "aiRating": 92,
                "atsScore": 88,
                "rankingReason": "Perfect tech stack match (Node, TS, Docker, REST), matches remote working preference and salary requirements.",
                "createdAt": datetime.utcnow()
            }
        ]
        
        jobs_inserted = []
        for doc in jobs_docs:
            res_job = await db.jobs.insert_one(doc)
            doc["_id"] = res_job.inserted_id
            jobs_inserted.append(doc)

        # 7. Create Application tracking record
        print("Seeding applications...")
        await db.applications.insert_one({
            "jobId": jobs_inserted[0]["_id"],
            "userId": user_id,
            "status": "ready_to_apply",
            "coverLetterText": "Dear NetScale Hiring Team, I am eager to apply for the Full Stack Developer role. My background in JavaScript, React, and MongoDB aligns perfectly...",
            "timeline": [
                {
                    "status": "ready_to_apply",
                    "description": "Application initialized by decision agent.",
                    "timestamp": datetime.utcnow()
                }
            ],
            "createdAt": datetime.utcnow()
        })

        # 8. Create Interview record
        print("Seeding interviews...")
        interview_date = datetime.utcnow() + timedelta(hours=18)
        await db.interviews.insert_one({
            "jobId": jobs_inserted[0]["_id"],
            "userId": user_id,
            "title": "Technical Round 1 (System Design)",
            "date": interview_date,
            "location": "Zoom Link: https://zoom.us/j/999111222",
            "notes": "Focus on database architecture, indexes, and REST API design patterns.",
            "questions": [
                {
                    "question": "How do you design database indexes in MongoDB to optimize queries?",
                    "type": "technical",
                    "suggestedAnswer": "Explain single-field index, compound index, explaining query execution plans with explain(), and avoiding full-collection scans."
                },
                {
                    "question": "Walk us through a complex technical issue you encountered in JavaScript. How did you resolve it?",
                    "type": "behavioral",
                    "suggestedAnswer": "Use STAR method. Focus on event-loop blocking, memory leak, or callback issues, and using chrome devtools memory profiler."
                }
            ],
            "feedback": "",
            "remindersSent": False,
            "createdAt": datetime.utcnow()
        })

        print("Database Seeding Completed Successfully.")
        sys.exit(0)
    except Exception as e:
        print("Seeding Error:", str(e))
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(seed_database())
