import json
from app.services.openai_client import openai_client

async def prepare_interview_questions(profile: dict, job: dict) -> list:
    title = profile.get("personalInfo", {}).get("title", "")
    skills = profile.get("skills", [])
    
    experience = []
    for exp in profile.get("experience", []):
        experience.append({
            "role": exp.get("role"),
            "company": exp.get("company")
        })

    job_title = job.get("title", "")
    job_company = job.get("company", "")
    job_desc = job.get("description", "")

    prompt = f"""
    You are an Interview Preparation Agent.
    Generate a set of 8 highly targeted interview questions for the following job role, tailored to the applicant's experience.
    Include:
    - 2 Coding questions (relevant to user skills)
    - 2 System Design / Technical questions
    - 2 Behavioral questions (STAR method based)
    - 2 General HR questions

    Applicant Profile:
    - Title: "{title}"
    - Skills: {json.dumps(skills)}
    - Experience: {json.dumps(experience)}

    Job Details:
    - Title: "{job_title}"
    - Company: "{job_company}"
    - Description: "{job_desc}"

    Format output as a valid JSON object:
    {{
      "questions": [
        {{
          "question": "string",
          "type": "technical" | "behavioral" | "hr" | "coding",
          "suggestedAnswer": "string detailing the key points to cover in response"
        }}
      ]
    }}
    """

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content.strip()
        parsed = json.loads(content)
        
        # Parse root schema list
        if isinstance(parsed, list):
            return parsed
        return parsed.get("questions", [])
    except Exception as e:
        print("Interview Prep Agent Error:", str(e))
        return [
            {
                "question": "Explain your experience with React and Node.js backend development.",
                "type": "technical",
                "suggestedAnswer": "Explain event loop, asynchronous operations, state management in React, and API integration."
            },
            {
                "question": "Describe a time you faced a difficult coding bug. How did you resolve it?",
                "type": "behavioral",
                "suggestedAnswer": "Use the STAR method: Describe the Situation, the Task, your Action (debugging, logs, stack overflow, test cases), and the Result."
            }
        ]
