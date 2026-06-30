import json
from app.services.openai_client import openai_client

async def generate_cover_letter(profile: dict, job: dict) -> str:
    name = profile.get("personalInfo", {}).get("name", "Applicant")
    title = profile.get("personalInfo", {}).get("title", "Candidate")
    skills = profile.get("skills", [])
    
    achievements = []
    for exp in profile.get("experience", []):
        achievements.extend(exp.get("achievements", []))

    job_title = job.get("title", "Role")
    job_company = job.get("company", "Company")
    job_location = job.get("location", "Location")
    job_desc = job.get("description", "")

    prompt = f"""
    You are a professional Cover Letter Writer.
    Write a highly tailored, persuasive, and professional cover letter.
    Align the user's specific experience and skills with the job description.
    Ensure it starts with standard cover letter greetings, addresses the company name if available, and highlights the user's fit for the role.

    User Profile:
    - Name: "{name}"
    - Current Title: "{title}"
    - Skills: {json.dumps(skills)}
    - Key Achievements: {json.dumps(achievements)}

    Job Posting:
    - Title: "{job_title}"
    - Company: "{job_company}"
    - Location: "{job_location}"
    - Description: "{job_desc}"

    Output only the plain-text cover letter. Do not add markdown blocks (like ```text) around it.
    """

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print("Cover Letter Agent Error:", str(e))
        skills_str = ", ".join(skills[:5])
        return f"Dear Hiring Team at {job_company},\n\nI am writing to express my strong interest in the {job_title} position. With my background in software development and skills including {skills_str}, I am confident I would be a great fit for your team.\n\nSincerely,\n{name}"
