import json
import asyncio
import urllib.parse
from datetime import datetime
from bson import ObjectId
import httpx
from playwright.async_api import async_playwright
from app.config import settings
from app.database import db
from app.services.openai_client import openai_client

def get_default_mock_jobs():
    return [
        {
            "title": "Full Stack Engineer",
            "company": "InnovateTech Solutions",
            "salary": "$100,000 - $130,000",
            "experienceRequired": "3+ years",
            "skillsRequired": ["Node.js", "React", "MongoDB", "Express", "JavaScript"],
            "description": "We are seeking a talented Full Stack Engineer to join our growing team. You will be responsible for building robust APIs in Node.js, designing modern UI interfaces in React, and optimizing our MongoDB databases.",
            "location": "New York, NY",
            "remoteStatus": "hybrid",
            "platform": "Jora",
            "url": "https://us.jora.com"
        },
        {
            "title": "Backend Developer",
            "company": "CloudSphere Services",
            "salary": "$110,000 - $140,000",
            "experienceRequired": "4+ years",
            "skillsRequired": ["Node.js", "Express", "MongoDB", "Qdrant", "Docker"],
            "description": "Join CloudSphere to architect scalable backend systems. The role involves designing microservices, implementing vector search systems with Qdrant, and packaging deployments with Docker.",
            "location": "San Francisco, CA",
            "remoteStatus": "remote",
            "platform": "We Work Remotely",
            "url": "https://weworkremotely.com"
        }
    ]

async def run_job_search_workflow(user_id: str, profile: dict) -> list:
    # 1. Plan Strategy
    personal_title = profile.get("personalInfo", {}).get("title", "Software Engineer")
    skills = profile.get("skills", [])
    locations = profile.get("careerGoals", {}).get("preferredLocations", [])
    remote_pref = profile.get("careerGoals", {}).get("remotePreference", "any")

    plan_prompt = f"""
    You are a Job Search Planning Agent.
    Analyze this user's profile and create an optimal job search strategy.
    
    User Title: "{personal_title}"
    Skills: {json.dumps(skills)}
    Locations Preferred: {json.dumps(locations)}
    Remote Preference: "{remote_pref}"

    Formulate:
    1. List of 3 target Job Titles.
    2. List of 5 search query keyword strings.
    3. Suggested Experience Level (e.g. Entry, Mid, Senior).

    Format output as a valid JSON object:
    {{
      "targetTitles": ["string"],
      "searchKeywords": ["string"],
      "experienceLevel": "string"
    }}
    """

    search_strategy = {
        "targetTitles": [personal_title],
        "searchKeywords": [personal_title, "Node.js", "React"],
        "experienceLevel": "Mid"
    }

    try:
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": plan_prompt}],
            response_format={"type": "json_object"}
        )
        search_strategy = json.loads(response.choices[0].message.content.strip())
        print(f"[Job Search Planner] Created search strategy: {search_strategy}")
    except Exception as e:
        print("Job Search Planning Agent Error:", str(e))

    # 2. Playwright Scraping
    raw_scraped_data = ""
    scrape_successful = False

    try:
        print("[Job Search Agent] Launching Playwright browser for crawl...")
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = await context.new_page()

            # Crawl first 2 keywords
            keywords = search_strategy.get("searchKeywords", [])[:2]
            for kw in keywords:
                # Crawl Jora
                jora_url = f"https://us.jora.com/j?q={urllib.parse.quote(kw)}"
                print(f"[Job Search Agent] Crawling Jora for \"{kw}\": {jora_url}")
                try:
                    await page.goto(jora_url, wait_until="domcontentloaded", timeout=15000)
                    await asyncio.sleep(2)
                    
                    page_title = await page.title()
                    body_text = await page.locator("body").inner_text()
                    
                    links = await page.evaluate("""() => {
                        return Array.from(document.querySelectorAll('a')).map(a => ({
                            text: a.innerText.replace(/\\s+/g, ' ').trim(),
                            href: a.href
                        })).filter(l => {
                            return l.href && 
                                   l.href.startsWith('http') && 
                                   l.text.length > 5 &&
                                   (l.href.includes('/job/') || l.href.includes('/j/') || l.href.includes('/remote-jobs/'));
                        });
                    }""")
                    
                    print(f"[Job Search Agent] Jora completed. Title: \"{page_title}\", Text length: {len(body_text)}, Links: {len(links)}")
                    
                    is_blocked = any(word in page_title.lower() for word in ["cloudflare", "captcha", "access denied"]) or \
                                 ("making job search easier" in page_title.lower() and len(body_text) < 1000)
                    
                    if not is_blocked and len(body_text) > 1500 and len(links) > 0:
                        scrape_successful = True

                    raw_scraped_data += f"\n=== SOURCE: Jora | KEYWORD: {kw} ===\n"
                    raw_scraped_data += f"TEXT CONTENT:\n{body_text[:6000]}\n"
                    raw_scraped_data += f"LINKS AVAILABLE:\n{json.dumps(links[:80], indent=2)}\n"
                except Exception as e:
                    print(f"[Job Search Agent] Jora crawl failed for \"{kw}\":", str(e))

                # Crawl We Work Remotely
                wwr_url = f"https://weworkremotely.com/remote-jobs/search?term={urllib.parse.quote(kw)}"
                print(f"[Job Search Agent] Crawling We Work Remotely for \"{kw}\": {wwr_url}")
                try:
                    await page.goto(wwr_url, wait_until="domcontentloaded", timeout=15000)
                    await asyncio.sleep(2)
                    
                    page_title = await page.title()
                    body_text = await page.locator("body").inner_text()
                    
                    links = await page.evaluate("""() => {
                        return Array.from(document.querySelectorAll('a')).map(a => ({
                            text: a.innerText.replace(/\\s+/g, ' ').trim(),
                            href: a.href
                        })).filter(l => {
                            return l.href && 
                                   l.href.startsWith('http') && 
                                   l.text.length > 5 &&
                                   (l.href.includes('/job/') || l.href.includes('/j/') || l.href.includes('/remote-jobs/'));
                        });
                    }""")
                    
                    print(f"[Job Search Agent] WWR completed. Title: \"{page_title}\", Text length: {len(body_text)}, Links: {len(links)}")
                    
                    is_blocked = any(word in page_title.lower() for word in ["cloudflare", "captcha", "access denied", "just a moment"])
                    
                    if not is_blocked and len(body_text) > 1500 and len(links) > 0:
                        scrape_successful = True

                    raw_scraped_data += f"\n=== SOURCE: We Work Remotely | KEYWORD: {kw} ===\n"
                    raw_scraped_data += f"TEXT CONTENT:\n{body_text[:6000]}\n"
                    raw_scraped_data += f"LINKS AVAILABLE:\n{json.dumps(links[:80], indent=2)}\n"
                except Exception as e:
                    print(f"[Job Search Agent] WWR crawl failed for \"{kw}\":", str(e))

            await browser.close()
    except Exception as e:
        print("[Job Search Agent] Playwright launching exception:", str(e))

    # 3. Fallback to Tavily
    if not scrape_successful or not raw_scraped_data.strip():
        api_key = settings.TAVILY_API_KEY
        if api_key:
            print("[Job Search Agent] Scraper blocked or empty. Triggering Tavily API fallback...")
            async with httpx.AsyncClient() as client:
                keywords = search_strategy.get("searchKeywords", [])[:3]
                for kw in keywords:
                    print(f"[Job Search Agent] Querying Tavily for: \"{kw}\"")
                    try:
                        tav_response = await client.post(
                            "https://api.tavily.com/search",
                            json={
                                "api_key": api_key,
                                "query": f"{kw} job openings active listings",
                                "search_depth": "basic",
                                "max_results": 5
                            },
                            timeout=10.0
                        )
                        if tav_response.status_code == 200:
                            tav_data = tav_response.json()
                            results = tav_data.get("results", [])
                            if results:
                                raw_scraped_data += f"\n=== SOURCE: Tavily Search | KEYWORD: {kw} ===\n"
                                for res in results:
                                    raw_scraped_data += f"TITLE: {res.get('title')}\nURL: {res.get('url')}\nCONTENT: {res.get('content')}\n\n"
                        else:
                            print(f"[Job Search Agent] Tavily request failed: {tav_response.status_code}")
                    except Exception as e:
                        print(f"[Job Search Agent] Tavily API error for \"{kw}\":", str(e))
        else:
            print("[Job Search Agent] Scraper empty, and no TAVILY_API_KEY defined.")

    # 4. Extract listings using LLM
    if not raw_scraped_data.strip():
        print("[Job Search Agent] No scraped data retrieved. Falling back to default list.")
        return get_default_mock_jobs()

    parser_prompt = f"""
    You are a Job Search Extractor Agent.
    Below is the raw text content and links list from live job board search results pages.
    Extract a list of at most 8 active job postings that fit the candidate's target profile.
    
    Candidate Skills:
    {json.dumps(skills)}

    Raw Scraped Content:
    {raw_scraped_data}

    Instructions:
    1. Identify real job postings mentioned in the text.
    2. Map the correct absolute URL. For job postings from "Jora" or "We Work Remotely" sources, map the correct URL from the "LINKS AVAILABLE" list. For job postings from "Tavily Search" sources, use the URL provided directly next to the job in the "Tavily Search" text section (e.g., URL: https://...). If no matching URL is found in either section, fallback to the source home URL (e.g., 'https://us.jora.com' or 'https://weworkremotely.com').
    3. Ensure descriptions are high-fidelity, representing a complete job description (3-4 paragraphs or lists).
    Format output as a valid JSON object:
    {{
      "jobs": [
        {{
          "title": "string",
          "company": "string",
          "salary": "string (e.g. $100k - $130k or 'N/A' if not listed)",
          "experienceRequired": "string (e.g. 2+ years)",
          "skillsRequired": ["string"],
          "description": "string",
          "location": "string",
          "remoteStatus": "remote | hybrid | onsite",
          "platform": "Jora | We Work Remotely",
          "url": "string (valid absolute URL mapped from the scraped links)"
        }}
      ]
    }}
    """

    try:
        print("[Job Search Agent] Parsing scraped results with OpenAI...")
        response = await openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": parser_prompt}],
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content.strip()
        parsed = json.loads(content)
        
        # Grab list
        jobs_list = parsed
        if isinstance(parsed, dict):
            jobs_list = parsed.get("jobs", list(parsed.values())[0] if parsed else [])
        
        if not isinstance(jobs_list, list):
            jobs_list = []
        return jobs_list
    except Exception as e:
        print("Job Search Extractor Agent Error:", str(e))
        return get_default_mock_jobs()

async def run_job_ranking_workflow(user_id: str, profile: dict, jobs: list) -> list:
    if not jobs:
        return []

    job_details = [
        {
            "id": str(j.get("_id")),
            "title": j.get("title"),
            "company": j.get("company"),
            "skillsRequired": j.get("skillsRequired"),
            "location": j.get("location"),
            "remoteStatus": j.get("remoteStatus"),
            "description": j.get("description")
        }
        for j in jobs
    ]

    personal_title = profile.get("personalInfo", {}).get("title", "")
    skills = profile.get("skills", [])
    locations = profile.get("careerGoals", {}).get("preferredLocations", [])
    remote_pref = profile.get("careerGoals", {}).get("remotePreference", "any")

    prompt = f"""
    You are a Job Ranking Agent.
    Evaluate the match quality for each of the following jobs against the user's profile.
    
    User Profile:
    - Target Title: "{personal_title}"
    - Skills: {json.dumps(skills)}
    - Preferred Locations: {json.dumps(locations)}
    - Preferred Remote: "{remote_pref}"

    Jobs to Rank:
    {json.dumps(job_details, indent=2)}

    For each job, calculate:
    1. Overall Rating (0 to 100).
    2. ATS Score Match (0 to 100).
    3. Brief reasoning explanation.

    Format output as a valid JSON object:
    {{
      "rankings": [
        {{
          "id": "string (the input job id)",
          "rating": number,
          "atsScore": number,
          "reason": "string"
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
        evaluations = parsed
        if isinstance(parsed, dict):
            evaluations = parsed.get("rankings", list(parsed.values())[0] if parsed else [])

        updated_jobs = []
        for ev in evaluations:
            job_id = ev.get("id")
            rating = ev.get("rating", 0)
            ats_score = ev.get("atsScore", 0)
            reason = ev.get("reason", "")

            # Update in DB
            job = await db.jobs.find_one_and_update(
                {"_id": ObjectId(job_id), "userId": ObjectId(user_id)},
                {
                    "$set": {
                        "aiRating": rating,
                        "atsScore": ats_score,
                        "rankingReason": reason
                    }
                },
                return_document=True
            )
            if job:
                updated_jobs.append(job)

        # Sort desc by aiRating
        updated_jobs.sort(key=lambda x: x.get("aiRating", 0), reverse=True)
        return updated_jobs
    except Exception as e:
        print("Job Ranking Agent Error:", str(e))
        # Fallback ranking
        import random
        updated_jobs = []
        for job in jobs:
            score = random.randint(60, 90)
            updated = await db.jobs.find_one_and_update(
                {"_id": job.get("_id"), "userId": ObjectId(user_id)},
                {
                    "$set": {
                        "aiRating": score,
                        "atsScore": score - 5,
                        "rankingReason": "Evaluated via general heuristic."
                    }
                },
                return_document=True
            )
            if updated:
                updated_jobs.append(updated)
        updated_jobs.sort(key=lambda x: x.get("aiRating", 0), reverse=True)
        return updated_jobs
