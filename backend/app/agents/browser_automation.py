import os
import asyncio
from bson import ObjectId
from playwright.async_api import async_playwright
from app.database import db
from app.services.pdf import generate_resume_pdf

# Helper to find absolute paths
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
FRONTEND_DIR = os.path.join(os.path.dirname(BACKEND_DIR), "frontend")

async def run_browser_automation(user_id: str, job: dict, cover_letter_text: str) -> dict:
    playwright_context = None
    browser = None
    temp_resume_path = None
    try:
        profile = await db.profiles.find_one({"userId": ObjectId(user_id)})
        if not profile:
            raise Exception("User profile not found for browser automation")

        personal = profile.get("personalInfo", {})
        name = personal.get("name", "John Doe")
        email = personal.get("email", "john.doe@example.com")
        phone = personal.get("phone", "1234567890")

        job_title = job.get("title", "Role")
        job_company = job.get("company", "Company")
        print(f"[Browser Automation] Launching browser to apply for {job_title} at {job_company}")

        # Start Playwright
        playwright_context = await async_playwright().start()
        browser = await playwright_context.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # 1. Determine URL
        url = job.get("url")
        if not url or not url.startswith("http"):
            # Use local simulator page
            # Assuming server port is 5000 (standard in settings)
            from app.config import settings
            url = f"http://127.0.0.1:{settings.PORT}/simulator.html"

        await page.goto(url, wait_until="networkidle", timeout=30000)
        print(f"[Browser Automation] Navigated to {url}")

        # Generate a temporary PDF resume to upload
        pdf_bytes = generate_resume_pdf(profile)
        temp_resume_path = os.path.join(BACKEND_DIR, f"temp_resume_{user_id}.pdf")
        with open(temp_resume_path, "wb") as f:
            f.write(pdf_bytes)

        # 2. Intelligent Form Filling
        # Fill Name
        name_selectors = ['input[name*="name" i]', 'input[id*="name" i]', 'input[placeholder*="name" i]']
        for sel in name_selectors:
            if await page.locator(sel).count() > 0:
                await page.fill(sel, name)
                break

        # Fill Email
        email_selectors = ['input[type="email"]', 'input[name*="email" i]', 'input[id*="email" i]']
        for sel in email_selectors:
            if await page.locator(sel).count() > 0:
                await page.fill(sel, email)
                break

        # Fill Phone
        phone_selectors = ['input[type="tel"]', 'input[name*="phone" i]', 'input[name*="mobile" i]', 'input[id*="phone" i]']
        for sel in phone_selectors:
            if await page.locator(sel).count() > 0:
                await page.fill(sel, phone)
                break

        # Fill Cover Letter
        cl_selectors = ['textarea[name*="cover" i]', 'textarea[id*="cover" i]', 'textarea[placeholder*="cover" i]', 'textarea[name*="letter" i]']
        for sel in cl_selectors:
            if await page.locator(sel).count() > 0:
                await page.fill(sel, cover_letter_text)
                break

        # Upload Resume File
        file_selectors = ['input[type="file"]', 'input[name*="resume" i]', 'input[id*="resume" i]', 'input[name*="cv" i]']
        for sel in file_selectors:
            if await page.locator(sel).count() > 0:
                await page.set_input_files(sel, temp_resume_path)
                print("[Browser Automation] Uploaded PDF resume.")
                break

        # Sleep briefly to mimic human interaction
        await asyncio.sleep(2.0)

        # Create screenshot directory if missing
        screenshot_dir = os.path.join(FRONTEND_DIR, "assets", "screenshots")
        os.makedirs(screenshot_dir, exist_ok=True)
        
        job_id_str = str(job.get("_id", "unknown"))
        screenshot_path = os.path.join(screenshot_dir, f"app_{job_id_str}.png")
        await page.screenshot(path=screenshot_path)
        print(f"[Browser Automation] Screenshot saved to {screenshot_path}")

        # Submit
        submit_selectors = ['button[type="submit"]', 'input[type="submit"]', 'button:has-text("Apply")', 'button:has-text("Submit")']
        submitted = False
        for sel in submit_selectors:
            if await page.locator(sel).count() > 0:
                await page.click(sel)
                submitted = True
                print("[Browser Automation] Clicked submit button.")
                break

        # Wait for submit processing
        await asyncio.sleep(3.0)

        # Cleanup temp file
        if temp_resume_path and os.path.exists(temp_resume_path):
            os.remove(temp_resume_path)

        await browser.close()
        await playwright_context.stop()

        return {
            "success": True,
            "message": "Application submitted successfully via browser automation!" if submitted else "Form fields filled, but submit button not found."
        }
    except Exception as e:
        print("[Browser Automation Error]:", str(e))
        # Cleanup browser resources
        try:
            if browser:
                await browser.close()
            if playwright_context:
                await playwright_context.stop()
        except Exception:
            pass
        # Cleanup temp file
        if temp_resume_path and os.path.exists(temp_resume_path):
            try:
                os.remove(temp_resume_path)
            except Exception:
                pass
        return {
            "success": False,
            "error": str(e)
        }
