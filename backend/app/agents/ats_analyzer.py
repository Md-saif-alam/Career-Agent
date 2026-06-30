import json
from app.services.openai_client import openai_client

async def analyze_ats(profile: dict) -> dict:
    # Prepare minimal profile info to save LLM tokens
    title = profile.get("personalInfo", {}).get("title", "")
    skills = profile.get("skills", [])
    
    experience = []
    for e in profile.get("experience", []):
        experience.append({
            "role": e.get("role"),
            "description": e.get("description"),
            "achievements": e.get("achievements")
        })

    projects = []
    for p in profile.get("projects", []):
        projects.append({
            "title": p.get("title"),
            "description": p.get("description"),
            "technologies": p.get("technologies")
        })

    profile_data = {
        "title": title,
        "skills": skills,
        "experience": experience,
        "projects": projects
    }

    prompt = f"""
    You are an ATS (Applicant Tracking System) Analyzer.
    Analyze the following user profile and resume data.
    Determine:
    1. Overall ATS Score (0 to 100).
    2. Readability & Formatting evaluation.
    3. Missing critical skills based on the profile title.
    4. Actionable improvement suggestions.

    Profile Data:
    {json.dumps(profile_data, indent=2)}

    Format output as a valid JSON object:
    {{
      "score": number,
      "suggestions": ["string"]
    }}
    """

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content.strip()
        return json.loads(content)
    except Exception as e:
        print("ATS Analyzer Agent Error:", str(e))
        return {
            "score": 65,
            "suggestions": [
                "Ensure experience sections have quantified metrics.",
                "Add more keywords related to your target job title.",
                "Include a clear professional summary section."
            ]
        }
