import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.getenv("DATABASE_PATH", os.path.join(BASE_DIR, "data", "hospital.db"))

os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)



TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
USE_GOOGLE_SHEETS = os.getenv("USE_GOOGLE_SHEETS", "false").lower() in ("1", "true", "yes")
GOOGLE_CREDENTIALS = os.getenv("GOOGLE_CREDENTIALS", "credentials.json")
SHEET_NAME = os.getenv("SHEET_NAME", "HospitalAppointments")
DATABASE_PATH = os.getenv("DATABASE_PATH", "./data/hospital.db")
REPORTS_DIR = os.getenv("REPORTS_DIR", "./reports")
