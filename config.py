from dotenv import load_dotenv
import os

load_dotenv()

FACE_RECOGNITION_THRESHOLD = 0.5 # soglia decisionale 

API_KEY = os.getenv("API_KEY")
API_URL = os.getenv("API_URL")
PRACTICE_ID = os.getenv("PRACTICE_ID")
ARCHIVE_ID = os.getenv("ARCHIVE_ID")
NOTIFICATIONS_ENABLED = os.getenv("NOTIFICATIONS_ENABLED", "false").lower() == "true"
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/webhook/patient-event")

# check sicurezza
if not API_KEY:
    raise ValueError("Missing ALFADOCS_API_KEY in .env")
if not API_URL:
    raise ValueError("Missing ALFADOCS_API_URL in .env")
if not PRACTICE_ID:
    raise ValueError("Missing PRACTICE_ID in .env")
if not ARCHIVE_ID:
    raise ValueError("Missing ARCHIVE_ID in .env")