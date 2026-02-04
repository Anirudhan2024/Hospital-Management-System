import sqlite3
import os
from config import DATABASE_PATH  # ✅ Same path

os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

conn = sqlite3.connect(DATABASE_PATH)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    age INTEGER,
    symptoms TEXT,
    doctor TEXT,
    date TEXT,
    slot TEXT,
    telegram_id TEXT
)
""")

conn.commit()
conn.close()
print(f"✅ Table created successfully at {DATABASE_PATH}!")
