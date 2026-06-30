import json
from bson import ObjectId
from app.database import db
from app.services.openai_client import openai_client

async def analyze_profile_workflow(user_id: str, resume_text: str) -> dict:
    prompt = f"""
    Analyze the following raw resume text and extract the details as structured JSON.
    Do your best to infer the fields accurately. Format the output as a valid JSON object matching this schema:
    {{
      "personalInfo": {{
        "name": "string",
        "title": "string",
        "phone": "string",
        "email": "string",
        "location": "string",
        "website": "string",
        "github": "string",
        "linkedin": "string"
      }},
      "skills": ["string"],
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
      "education": [
        {{
          "school": "string",
          "degree": "string",
          "fieldOfStudy": "string",
          "startDate": "string",
          "endDate": "string"
        }}
      ],
      "certifications": [
        {{
          "name": "string",
          "issuer": "string",
          "date": "string",
          "link": "string"
        }}
      ],
      "careerGoals": {{
        "summary": "string"
      }}
    }}

    Resume Text:
    \"\"\"
    {resume_text}
    \"\"\"
    """

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content.strip()
        parsed_data = json.loads(content)

        # Update profile in MongoDB
        updated_profile = await db.profiles.find_one_and_update(
            {"userId": ObjectId(user_id)},
            {
                "$set": {
                    "personalInfo": parsed_data.get("personalInfo", {}),
                    "skills": parsed_data.get("skills", []),
                    "experience": parsed_data.get("experience", []),
                    "projects": parsed_data.get("projects", []),
                    "education": parsed_data.get("education", []),
                    "certifications": parsed_data.get("certifications", []),
                    "careerGoals.summary": parsed_data.get("careerGoals", {}).get("summary", "")
                }
            },
            return_document=True
        )

        return updated_profile
    except Exception as e:
        print("Profile Analyzer Agent Error:", str(e))
        raise Exception(f"Failed to analyze resume structure: {str(e)}")
