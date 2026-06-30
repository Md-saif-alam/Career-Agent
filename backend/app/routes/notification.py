from bson import ObjectId
from fastapi import APIRouter, Depends
from app.database import db
from app.middleware.auth import get_current_user
from app.models import serialize_doc

router = APIRouter()

@router.get("")
async def get_notifications(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    # Fetch top 20 notifications, sorted by sentAt desc
    cursor = db.notifications.find({"userId": user_id}).sort([("sentAt", -1)]).limit(20)
    notifications = await cursor.to_list(length=20)

    # Dynamic mapping to support frontend expectations of 'title' and 'description'
    mapped_notifications = []
    for n in notifications:
        n_serialized = serialize_doc(n)
        msg = n_serialized.get("message", "")
        
        # Determine title and description based on contents
        if msg.startswith("Reminder:"):
            n_serialized["title"] = "Upcoming Interview"
            # Remove "Reminder:" prefix for description layout clean-up if desired
            n_serialized["description"] = msg.replace("Reminder:", "").strip()
        else:
            n_serialized["title"] = "System Notification"
            n_serialized["description"] = msg
            
        mapped_notifications.append(n_serialized)

    return mapped_notifications

@router.put("/mark-read")
async def mark_notifications_read(current_user: dict = Depends(get_current_user)):
    user_id = current_user.get("_id")
    await db.notifications.update_many(
        {"userId": user_id, "readStatus": False},
        {"$set": {"readStatus": True}}
    )
    return {"message": "All notifications marked as read"}
