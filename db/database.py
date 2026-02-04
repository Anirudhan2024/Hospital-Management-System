import sqlite3
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
def setup_database():
    conn = sqlite3.connect("hospital.db")
    cursor = conn.cursor()

    # Create appointments table if it doesn't exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id TEXT NOT NULL,
            name TEXT NOT NULL,
            age INTEGER NOT NULL,
            symptoms TEXT,
            doctor TEXT,
            date TEXT,
            slot TEXT
        )
    """)
    
    conn.commit()
    conn.close()
    print("✅ Database and table created successfully.")

if __name__ == "__main__":
    setup_database()
