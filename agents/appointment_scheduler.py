# agents/appointment_scheduler.py
from db.database import save_patient, check_conflict
from utils.helpers import save_to_google_sheets
from config import USE_GOOGLE_SHEETS

class AppointmentScheduler:
    def schedule_and_save(self, name, age, symptoms, doctor, datetime_str):
        # Conflict check
        if check_conflict(doctor, datetime_str):
            return False, "❌ Time slot is already taken for that doctor. Please choose another.", None

        # Save to SQLite
        record_id = save_patient(name, age, symptoms, doctor, datetime_str)
        record = {
            "id": record_id,
            "name": name,
            "age": age,
            "symptoms": symptoms,
            "doctor": doctor,
            "datetime": datetime_str
        }

        # Optionally save to Google Sheets
        if USE_GOOGLE_SHEETS:
            try:
                save_to_google_sheets(record)
            except Exception as e:
                # Don't fail the booking, just inform later
                print("Google Sheets save failed:", e)

        return True, f"✅ Appointment scheduled for {name} with Dr. {doctor} on {datetime_str}.", record

appointment_scheduler = AppointmentScheduler()
