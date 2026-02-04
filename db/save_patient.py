import sqlite3
import os

DB_PATH = os.path.join("data", "hospital.db")

def save_patient_record(name, age, symptoms, doctor, slot, date, telegram_id):
    """Save patient booking data into the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            age INTEGER,
            symptoms TEXT,
            doctor TEXT,
            slot TEXT,
            date TEXT,
            telegram_id TEXT
        )
    """)

    cursor.execute("""
        INSERT INTO patients (name, age, symptoms, doctor, slot, date, telegram_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (name, age, symptoms, doctor, slot, date, telegram_id))

    conn.commit()
    conn.close()
    print(f"✅ Saved patient record for {name}")
