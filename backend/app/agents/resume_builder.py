import json
from app.services.openai_client import openai_client

async def optimize_resume(profile: dict) -> dict:
    profile_data = {
        "personalInfo": profile.get("personalInfo", {}),
        "skills": profile.get("skills", []),
        "experience": profile.get("experience", []),
        "projects": profile.get("projects", []),
        "careerGoals": profile.get("careerGoals", {})
    }

    prompt = f"""
    You are an expert resume builder and executive career agent.
    Optimize the user's professional summary, experience description/achievements, and projects.
    Improve grammar, use strong action verbs, quantify achievements (e.g. increase performance by X%, reduce time by Y%), and optimize for ATS keyword indexing.
    
    Current Profile Data:
    {json.dumps(profile_data, indent=2)}

    Format the output as a valid JSON object matching this schema structure:
    {{
      "experience": [
        {{
          "company": "string",
          "role": "string",
          "location": "string",
          "startDate": "string",
          "endDate": "string",
          "description": "string",
          "achievements": ["string"]
        }}
      ],
      "projects": [
        {{
          "title": "string",
          "description": "string",
          "technologies": ["string"],
          "githubLink": "string",
          "liveLink": "string"
        }}
      ],
      "careerGoals": {{
        "summary": "string"
      }}
    }}
    """

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content.strip()
        optimized_data = json.loads(content)

        return {
            "experience": optimized_data.get("experience", profile.get("experience")),
            "projects": optimized_data.get("projects", profile.get("projects")),
            "careerGoals.summary": optimized_data.get("careerGoals", {}).get("summary", profile.get("careerGoals", {}).get("summary", ""))
        }
    except Exception as e:
        print("Resume Builder Agent Error:", str(e))
        raise Exception("Failed to optimize resume.")
