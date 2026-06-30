import json
from app.services.openai_client import openai_client

async def analyze_skill_gap(profile: dict, job_descriptions: str = '') -> dict:
    title = profile.get("personalInfo", {}).get("title", "Software Engineer")
    skills = profile.get("skills", [])

    prompt = f"""
    You are a Skill Gap Analysis Agent.
    Compare the user's current skills against standard industry requirements for their target role: "{title}".
    Use the provided job descriptions if available to identify specific high-demand skills.
    
    Current User Skills: {json.dumps(skills)}
    Target Job Descriptions:
    \"\"\"
    {job_descriptions}
    \"\"\"

    Generate:
    1. A list of missing/gap skills (top 5).
    2. A structured learning roadmap / steps.
    3. Recommended certifications.
    4. Practical projects they could build to acquire/demonstrate those skills.
    5. A dictionary mapping each missing skill to list of suggested resource links or tutorial topics.

    Format output as a valid JSON object matching this schema:
    {{
      "missingSkills": ["string"],
      "roadmap": "string (markdown summary of learning steps)",
      "recommendedCertifications": ["string"],
      "suggestedProjects": ["string"],
      "resourcesForSkills": {{
        "SkillName": ["string"]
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
        return json.loads(content)
    except Exception as e:
        print("Skill Gap Agent Error:", str(e))
        return {
            "missingSkills": ["System Design", "Docker", "Kubernetes"],
            "roadmap": "1. Learn Docker fundamentals.\n2. Understand Container Orchestration using Kubernetes.\n3. Complete a project deploying a microservices-based application.",
            "recommendedCertifications": ["AWS Certified Solutions Architect", "Certified Kubernetes Administrator (CKA)"],
            "suggestedProjects": ["Deploy a multi-container app using Docker Compose", "Setup CI/CD pipeline on GitHub Actions to deploy to Kubernetes"],
            "resourcesForSkills": {
                "Docker": ["Docker Docs", "Docker Crash Course on YouTube"],
                "Kubernetes": ["Kubernetes.io basics", "CKA Course on Udemy"]
            }
        }
