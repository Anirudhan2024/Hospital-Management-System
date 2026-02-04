import sqlite3
import os
from config import DATABASE_PATH  # ✅ Use the path from config.py

# Ensure folder exists
os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

def get_patient_record_by_telegram_id(telegram_id):
    """Fetch the latest patient record for a given Telegram ID."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, age, symptoms, doctor, date, slot
        FROM patients
        WHERE telegram_id = ?
        ORDER BY id DESC
        LIMIT 1
    """, (telegram_id,))

    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "name": row[0],
            "age": row[1],
            "symptoms": row[2],
            "doctor": row[3],
            "date": row[4],
            "slot": row[5]
        }
    return None
