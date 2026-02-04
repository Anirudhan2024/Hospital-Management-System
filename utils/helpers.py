import gspread
from oauth2client.service_account import ServiceAccountCredentials
from config import GOOGLE_CREDENTIALS, SHEET_NAME

def get_sheet():
    try:
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_name(GOOGLE_CREDENTIALS, scope)
        client = gspread.authorize(creds)
        sheet = client.open(SHEET_NAME).sheet1
        return sheet
    except Exception as e:
        print("❌ Failed to get sheet:", e)
        raise

def save_to_google_sheets(record: dict):
    try:
        sheet = get_sheet()
        row = [record.get("name"), record.get("age"), record.get("symptoms"),
       record.get("doctor"), record.get("datetime"), record.get("type")]
        sheet.append_row(row)
        print("✅ Successfully saved to sheet:", row)
    except Exception as e:
        print("❌ Failed to save to Google Sheets:", e)
