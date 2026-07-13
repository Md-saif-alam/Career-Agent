import json
from app.services.openai_client import openai_client
from app.services.qdrant import semantic_search

async def run_career_coach_chat(user_id: str, profile: dict, user_message: str) -> str:
    # 1. Search Qdrant for context, matching JS qdrant search filter format
    # The filter must restrict by userId:
    # must: [ { key: 'userId', match: { value: userId.toString() } } ]
    # In python qdrant client, we can write filters or let semantic_search handle it.
    # Wait, in app/services/qdrant.py, we defined:
    # async def semantic_search(query_text: str, limit: int = 5, query_filter: Optional[Any] = None)
    # We can use the Qdrant Filter structure.
    # Let's import the Filter and FieldCondition
    from qdrant_client.models import Filter, FieldCondition, MatchValue

    user_filter = Filter(
        must=[
            FieldCondition(
                key="userId",
                match=MatchValue(value=str(user_id))
            )
        ]
    )

    print(f"[Career Coach RAG] Retrieving context from Qdrant for query: \"{user_message[:40]}...\"")
    hits = await semantic_search(user_message, limit=4, query_filter=user_filter)
    context_text = "\n".join([f"- Retrieved context: {hit['text']}" for hit in hits])

    title = "Not specified"
    skills = []
    if profile:
        title = profile.get("personalInfo", {}).get("title", "Not specified")
        skills = profile.get("skills", [])

    context_str = f"Semantic context retrieved from user files:\n{context_text}\n" if context_text else ""

    prompt = f"""
    You are an expert executive Career Coach AI named Coach.
    You assist the user with resume improvements, job searches, skill roadmaps, cover letters, and professional growth.
    
    User Profile:
    - Current Title: "{title}"
    - Skills: {json.dumps(skills)}
    
    {context_str}
    
    User query: "{user_message}"
    
    Provide a professional, motivating, and actionable advice response. Use markdown formatting. Keep the advice concise and clear.
    """

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print("Career Coach Agent Error:", str(e))
        return f"Coach is currently offline. Please try again in a few moments. (Error: {str(e)})"
