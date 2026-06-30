from datetime import datetime, timedelta
from bson import ObjectId
from app.database import db
from app.services.email import send_email

async def check_and_schedule_reminders():
    try:
        now = datetime.utcnow()
        one_day_from_now = now + timedelta(days=1)

        # Find interviews occurring in the next 24 hours that haven't had reminders sent
        cursor = db.interviews.find({
            "date": {"$gte": now, "$lte": one_day_from_now},
            "remindersSent": {"$ne": True}
        })
        
        interviews = await cursor.to_list(length=100)
        print(f"[Interview Scheduler] Found {len(interviews)} upcoming interviews requiring reminders.")

        for interview in interviews:
            user_id = interview.get("userId")
            user = await db.users.find_one({"_id": ObjectId(user_id)})
            if not user:
                continue

            # Populate job info
            job_id = interview.get("jobId")
            job = await db.jobs.find_one({"_id": ObjectId(job_id)})
            if not job:
                job = {"title": "Role", "company": "Company"}

            role_title = job.get("title", "Role")
            company_name = job.get("company", "Company")
            
            date_val = interview.get("date")
            # Convert date to local representation
            date_string = date_val.strftime("%m/%d/%Y, %I:%M:%S %p UTC")

            location = interview.get("location", "N/A")
            round_title = interview.get("title", "")
            
            message = f"Reminder: Your interview \"{round_title}\" for {role_title} at {company_name} is scheduled for {date_string}. Location: {location}"

            # 1. Send email notification
            email_subject = f"Upcoming Interview Reminder: {company_name} - {round_title}"
            email_html = f"""
            <h3>Interview Reminder</h3>
            <p>Hello,</p>
            <p>This is a reminder that you have an upcoming interview scheduled:</p>
            <ul>
              <li><strong>Role:</strong> {role_title}</li>
              <li><strong>Company:</strong> {company_name}</li>
              <li><strong>Round:</strong> {round_title}</li>
              <li><strong>Date/Time:</strong> {date_string}</li>
              <li><strong>Location/Link:</strong> {location}</li>
            </ul>
            <p>Best of luck with your preparation!</p>
            <p>Sincerely,<br/>AI Career Agent</p>
            """

            await send_email(user.get("email"), email_subject, email_html)

            # 2. Log in Notifications collection
            await db.notifications.insert_one({
                "userId": ObjectId(user_id),
                "message": message,
                "type": "both",
                "readStatus": False,
                "sentAt": datetime.utcnow()
            })

            # 3. Mark reminder as sent
            await db.interviews.update_one(
                {"_id": interview.get("_id")},
                {"$set": {"remindersSent": True}}
            )
            
            print(f"[Interview Scheduler] Reminder sent successfully to {user.get('email')} for interview {interview.get('_id')}")
    except Exception as e:
        print("[Interview Scheduler Error]:", str(e))
