import json
from app.services.openai_client import openai_client

async def make_application_decision(profile: dict, job: dict) -> dict:
    skills = profile.get("skills", [])
    title = profile.get("personalInfo", {}).get("title", "")
    remote_pref = profile.get("careerGoals", {}).get("remotePreference", "any")

    job_title = job.get("title", "")
    job_company = job.get("company", "")
    job_remote = job.get("remoteStatus", "unknown")
    job_skills = job.get("skillsRequired", [])
    job_desc = job.get("description", "")

    prompt = f"""
    You are an Application Decision Agent.
    Evaluate the compatibility of the user profile with the job description.
    Decide the action to take:
    - 'apply': If matching rating and skills match is highly compatible.
    - 'skip': If the job has clear mismatching requirements (e.g. requires visa sponsorship, completely different language stack, mismatching seniority level).
    - 'ask': If it is a decent match but has some questionable elements (e.g., location is slightly far, or missing 1 core technology).

    User Skills: {json.dumps(skills)}
    User Title: "{title}"
    User Remote Preference: "{remote_pref}"

    Job Details:
    - Title: "{job_title}"
    - Company: "{job_company}"
    - Remote Status: "{job_remote}"
    - Required Skills: {json.dumps(job_skills)}
    - Description: "{job_desc}"

    Format output as a valid JSON object:
    {{
      "action": "apply" | "skip" | "ask",
      "reason": "string explaining the decision detail"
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
        print("Application Decision Agent Error:", str(e))
        return {
            "action": "ask",
            "reason": "Decision agent fallback due to processing timeout."
        }
