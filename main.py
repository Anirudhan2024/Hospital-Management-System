import os
import json
import random
import subprocess
import asyncio
from datetime import datetime
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, ContextTypes, filters
)
import google.generativeai as genai
from dotenv import load_dotenv
from rapidfuzz import process

# === Import handlers from patient_collector (no circular imports) ===
from agents import patient_collector
from agents.report_formatter import create_pdf_report
from agents.voice_dictation import transcribe_audio
from db.fetch_patient import get_patient_record_by_telegram_id
from db.save_patient import save_patient_record

# === NEW FOR GOOGLE SHEETS ===
from utils.helpers import save_to_google_sheets
from config import USE_GOOGLE_SHEETS

# ===============================
# LOAD ENV AND SETUP GEMINI
# ===============================
load_dotenv()
GEMINI_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

if not GEMINI_KEY:
    raise ValueError("❌ GEMINI_API_KEY is not set in environment variables")
if not TELEGRAM_TOKEN:
    raise ValueError("❌ TELEGRAM_TOKEN is not set in environment variables")

try:
    genai.configure(api_key=GEMINI_KEY)
except Exception as e:
    raise RuntimeError(f"❌ Error configuring Gemini API: {e}")

# ===============================
# FAQ SETUP
# ===============================
faq_path = "faq.json"
DEFAULT_FAQ = {
    "visiting hours": "Our visiting hours are from 9 AM to 8 PM daily.",
    "online payments": "Yes, we accept UPI, credit cards, debit cards, and net banking.",
    "book an appointment": "You can book an appointment by typing /book or calling +91-0000000000.",
    "emergency services": "Yes, our emergency department operates 24/7.",
    "ambulance service": "We provide 24/7 ambulance service. Call +91-1111111111."
}

if not os.path.exists(faq_path) or os.path.getsize(faq_path) == 0:
    with open(faq_path, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_FAQ, f, indent=4)

with open(faq_path, "r", encoding="utf-8") as f:
    FAQ_DATA = json.load(f)

# ===============================
# HEALTH TIPS SETUP
# ===============================
tips_path = "health_tips.json"
DEFAULT_TIPS = [
    "💧 Drink at least 8 glasses of water daily.",
    "🚶 Walk for 30 minutes every day to stay active.",
    "🍎 Eat fresh fruits and vegetables for better immunity.",
    "🛏 Get 7-8 hours of sleep every night.",
    "🧴 Wash your hands regularly to prevent infections.",
    "🧘 Practice meditation to reduce stress."
]

if not os.path.exists(tips_path) or os.path.getsize(tips_path) == 0:
    with open(tips_path, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_TIPS, f, indent=4)

with open(tips_path, "r", encoding="utf-8") as f:
    HEALTH_TIPS = json.load(f)

# ===============================
# FEEDBACK SETUP
# ===============================
feedback_path = "feedback.json"
if not os.path.exists(feedback_path):
    with open(feedback_path, "w", encoding="utf-8") as f:
        json.dump([], f, indent=4)

FEEDBACK_RATING, FEEDBACK_COMMENT = range(2)

async def feedback_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [
            InlineKeyboardButton("⭐", callback_data="1"),
            InlineKeyboardButton("⭐⭐", callback_data="2"),
            InlineKeyboardButton("⭐⭐⭐", callback_data="3"),
            InlineKeyboardButton("⭐⭐⭐⭐", callback_data="4"),
            InlineKeyboardButton("⭐⭐⭐⭐⭐", callback_data="5")
        ]
    ]
    await update.message.reply_text(
        "📝 Please rate your experience (1–5 stars):",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return FEEDBACK_RATING

async def feedback_rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["rating"] = int(query.data)
    await query.edit_message_text(
        "✅ Rating saved! Please type any comments you’d like to share (or type 'skip')."
    )
    return FEEDBACK_COMMENT

async def feedback_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    comment = update.message.text.strip()
    if comment.lower() == "skip":
        comment = ""

    feedback_entry = {
        "user_id": update.effective_user.id,
        "name": update.effective_user.first_name or "",
        "rating": context.user_data.get("rating"),
        "comment": comment
    }

    with open(feedback_path, "r+", encoding="utf-8") as f:
        data = json.load(f)
        data.append(feedback_entry)
        f.seek(0)
        json.dump(data, f, indent=4)

    await update.message.reply_text("🙏 Thank you for your feedback!")
    return ConversationHandler.END

# ===============================
# START COMMAND
# ===============================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome to Hospital Bot!\n"
        "📅 /book – Book an appointment\n"
        "📝 /report – Get your last appointment report\n"
        "💡 /summary – AI-generated medical summary\n"
        "💊 /tip – Daily health tip\n"
        "🗨 /feedback – Share your experience\n"
        "❌ /cancel – Cancel appointment\n"
        "🛏 /beds – Show bed availability\n"
        "➕ /allocate <patient_name> – Allocate a bed\n"
        "➖ /release <bed_number> – Release a bed\n"
        "🏥 /discharge <patient_name> – Discharge patient\n"
        "/visitorpass <visitor name> - Generate visitor pass\n"
        "❓ Ask questions like 'visiting hours' or 'payment methods'"
    )

# ===============================
# FAQ HANDLER
# ===============================
async def handle_faq(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_msg = update.message.text.lower().strip()
    match = process.extractOne(user_msg, FAQ_DATA.keys(), score_cutoff=60)
    if match:
        question, _, _ = match
        await update.message.reply_text(FAQ_DATA[question])
    else:
        await update.message.reply_text("❌ Sorry, I don't have an answer for that.")

# ===============================
# HEALTH TIP
# ===============================
async def send_health_tip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tip = random.choice(HEALTH_TIPS)
    await update.message.reply_text(f"💡 Health Tip:\n{tip}")

# ===============================
# REPORT COMMAND
# ===============================
async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = str(update.effective_user.id)
    latest_record = get_patient_record_by_telegram_id(telegram_id)
    if not latest_record:
        await update.message.reply_text("⚠ No recent appointment found.")
        return

    patient_info = (
        f"Name: {latest_record.get('name')}\n"
        f"Age: {latest_record.get('age')}\n"
        f"Symptoms: {latest_record.get('symptoms')}\n"
        f"Doctor: {latest_record.get('doctor')}\n"
        f"Date: {latest_record.get('date')}"
    )

    prompt = (
        "You are a helpful medical assistant.\n"
        "Based on the patient details below, provide a short clinical summary, "
        "possible diagnosis impressions, general safe medicine advice, and any "
        "additional tests or lifestyle tips.\n\n"
        f"Patient Details:\n{patient_info}"
    )

    try:
        model = genai.GenerativeModel(model_name="gemini-flash-latest")
        response = await asyncio.to_thread(model.generate_content, prompt)
        summary_text = response.text.strip() if hasattr(response, "text") else "No summary available"

        # Your PDF creating logic
        pdf_path = create_pdf_report(latest_record, summary_text)
        if pdf_path and os.path.exists(pdf_path):
            with open(pdf_path, "rb") as pdf_file:
                await update.message.reply_document(document=pdf_file)
        else:
            await update.message.reply_text("⚠ Could not generate report.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error generating report: {e}")


# ===============================
# SUMMARY COMMAND
# ===============================
async def generate_and_send_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = str(update.effective_user.id)
    latest_record = get_patient_record_by_telegram_id(telegram_id)
    if not latest_record:
        await update.message.reply_text("⚠ No recent appointment found.")
        return

    patient_info = (
        f"Name: {latest_record.get('name')}\n"
        f"Age: {latest_record.get('age')}\n"
        f"Symptoms: {latest_record.get('symptoms')}\n"
        f"Doctor: {latest_record.get('doctor')}\n"
        f"Date: {latest_record.get('date')}"
    )

    prompt = (
        "You are a helpful medical assistant.\n"
        "Based on the patient details below, provide:\n"
        "1. Short clinical summary\n"
        "2. Diagnosis impressions\n"
        "3. General safe medicine advice\n"
        "4. Additional tests or lifestyle tips\n\n"
        f"Patient Details:\n{patient_info}"
    )

    try:
        # UPDATED MODEL NAME!
        model = genai.GenerativeModel(model_name="gemini-2.5-flash")
        response = await asyncio.to_thread(model.generate_content, prompt)
        summary = response.text.strip() if hasattr(response, "text") else "No summary available"
        await update.message.reply_text(f"🩺 Medical Summary:\n\n{summary}")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}")


# ===============================
# AFTER BOOKING
# ===============================
async def after_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    record = {
        "telegram_id": str(update.effective_user.id),
        "name": context.user_data.get("name", ""),
        "age": context.user_data.get("age", ""),
        "symptoms": context.user_data.get("symptoms", ""),
        "doctor": context.user_data.get("doctor", ""),
        "date": context.user_data.get("date", ""),
        "slot": context.user_data.get("slot", ""),
        "appointment_type": context.user_data.get("appointment_type", ""),
    }

    save_patient_record(
        record["name"], record["age"], record["symptoms"], record["doctor"],
        record["slot"], record["date"], update.effective_user.id
    )

    # === NEW FOR GOOGLE SHEETS ===
    if USE_GOOGLE_SHEETS:
        try:
            save_to_google_sheets({
                "name": record["name"],
                "age": record["age"],
                "symptoms": record["symptoms"],
                "doctor": record["doctor"],
                "datetime": f"{record['date']} {record['slot']}",
                "type": record.get("appointment_type", "")
            })
            print("✅ Appointment also saved to Google Sheets.")
        except Exception as e:
            print("❌ Failed to save to Google Sheets:", e)

    await update.message.reply_text("✅ Appointment booked successfully!", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


# ===============================
# VOICE PROCESSING
# ===============================
async def process_voice(update: Update, context: ContextTypes.DEFAULT_TYPE, from_symptoms=False):
    user_id = update.effective_user.id
    ogg_path = f"voice_{user_id}.ogg"
    wav_path = f"voice_{user_id}.wav"

    try:
        voice_file = await update.message.voice.get_file()
        await voice_file.download_to_drive(ogg_path)
        subprocess.run(
            ["ffmpeg", "-i", ogg_path, wav_path, "-y"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
        )
        text = transcribe_audio(wav_path)
    except subprocess.CalledProcessError:
        await update.message.reply_text("⚠ Audio conversion failed.")
        return patient_collector.SYMPTOMS if from_symptoms else ConversationHandler.END
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}")
        return patient_collector.SYMPTOMS if from_symptoms else ConversationHandler.END
    finally:
        for path in (ogg_path, wav_path):
            if os.path.exists(path):
                os.remove(path)

    if text:
        await update.message.reply_text(f"🗣 You said: {text}")
        if from_symptoms:
            context.user_data["symptoms"] = text
            keyboard = [
                [InlineKeyboardButton("General Doctor", callback_data="General")],
                [InlineKeyboardButton("Department-specific Doctor", callback_data="Department")]
            ]
            await update.message.reply_text(
                "👨‍⚕️ Would you like to see a general doctor or a department-specific doctor?",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return patient_collector.DOCTOR_TYPE

    return patient_collector.SYMPTOMS if from_symptoms else ConversationHandler.END

# ===============================
# CONVERSATION HANDLERS
# ===============================
conv_handler = ConversationHandler(
    entry_points=[CommandHandler("book", patient_collector.start)],
    states={
        patient_collector.NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_collector.get_name)],
        patient_collector.AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_collector.get_age)],
        patient_collector.SYMPTOMS: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, patient_collector.get_symptoms),
            MessageHandler(filters.VOICE, lambda u, c: process_voice(u, c, from_symptoms=True))
        ],
        patient_collector.DOCTOR_TYPE: [CallbackQueryHandler(patient_collector.handle_doctor_type)],
        patient_collector.DEPARTMENT: [CallbackQueryHandler(patient_collector.handle_department)],
        patient_collector.SELECT_DOCTOR: [CallbackQueryHandler(patient_collector.handle_doctor_choice)],
        patient_collector.SELECT_SLOT: [CallbackQueryHandler(patient_collector.handle_slot_choice)],
        patient_collector.APPOINTMENT_TYPE: [CallbackQueryHandler(patient_collector.handle_appointment_type)],
        patient_collector.DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, after_booking)],
    },
    fallbacks=[CommandHandler("cancel", patient_collector.cancel)],
)

feedback_handler = ConversationHandler(
    entry_points=[CommandHandler("feedback", feedback_start)],
    states={
        FEEDBACK_RATING: [CallbackQueryHandler(feedback_rating)],
        FEEDBACK_COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, feedback_comment)]
    },
    fallbacks=[],
)

# ===============================
# BED MANAGEMENT SETUP
# ===============================
beds_file = "beds.json"

def load_beds():
    if not os.path.exists(beds_file):
        data = {
            "total_beds": 10,
            "allocated_beds": []  # list of {"bed_number": int, "patient_name": str}
        }
        with open(beds_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return data
    with open(beds_file, "r", encoding="utf-8") as f:
        return json.load(f)

def save_beds(data):
    with open(beds_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

# ===============================
# /beds COMMAND
# ===============================
async def beds_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_beds()
    total = data.get("total_beds", 10)
    allocated = data.get("allocated_beds", [])
    allocated_count = len(allocated)
    available = total - allocated_count

    msg = f"🛏 Total beds: {total}\n"
    msg += f"✅ Available beds: {available}\n"
    if allocated_count > 0:
        msg += "🛌 Allocated beds:\n"
        for bed in allocated:
            msg += f"  Bed {bed['bed_number']}: {bed['patient_name']}\n"
    else:
        msg += "No beds are currently allocated."

    await update.message.reply_text(msg)

# ===============================
# /allocate COMMAND
# Usage: /allocate Patient Name
# ===============================
async def allocate_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("⚠ Please provide patient name. Usage: /allocate Patient Name")
        return
    patient_name = " ".join(args).strip()

    data = load_beds()
    total = data.get("total_beds", 10)
    allocated = data.get("allocated_beds", [])

    if any(bed["patient_name"].lower() == patient_name.lower() for bed in allocated):
        await update.message.reply_text(f"⚠ Patient '{patient_name}' already has a bed allocated.")
        return

    if len(allocated) >= total:
        await update.message.reply_text("⚠ No beds available to allocate.")
        return

    # Find first free bed number
    allocated_bed_numbers = {bed["bed_number"] for bed in allocated}
    for bed_number in range(1, total + 1):
        if bed_number not in allocated_bed_numbers:
            allocated.append({"bed_number": bed_number, "patient_name": patient_name})
            break

    data["allocated_beds"] = allocated
    save_beds(data)

    await update.message.reply_text(f"✅ Bed {bed_number} allocated to patient '{patient_name}'.")

# ===============================
# /release COMMAND
# Usage: /release bed_number
# ===============================
async def release_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args or not args[0].isdigit():
        await update.message.reply_text("⚠ Please provide bed number to release. Usage: /release 3")
        return
    bed_number = int(args[0])

    data = load_beds()
    allocated = data.get("allocated_beds", [])

    bed_to_release = None
    for bed in allocated:
        if bed["bed_number"] == bed_number:
            bed_to_release = bed
            break

    if not bed_to_release:
        await update.message.reply_text(f"⚠ Bed {bed_number} is not currently allocated.")
        return

    allocated.remove(bed_to_release)
    data["allocated_beds"] = allocated
    save_beds(data)

    await update.message.reply_text(f"✅ Bed {bed_number} has been released.")

# ===============================
# /discharge COMMAND
# Usage: /discharge Patient Name
# ===============================
async def discharge_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("⚠ Please provide patient name. Usage: /discharge Patient Name")
        return
    patient_name = " ".join(args).strip()

    data = load_beds()
    allocated = data.get("allocated_beds", [])

    bed_to_release = None
    for bed in allocated:
        if bed["patient_name"].lower() == patient_name.lower():
            bed_to_release = bed
            break

    if not bed_to_release:
        await update.message.reply_text(f"⚠ Patient '{patient_name}' does not have an allocated bed.")
        return

    allocated.remove(bed_to_release)
    data["allocated_beds"] = allocated
    save_beds(data)

    # You can also extend this to update patient discharge records, etc.

    await update.message.reply_text(f"✅ Patient '{patient_name}' discharged and bed {bed_to_release['bed_number']} released.")



# ===============================
# MAIN FUNCTION
# ===============================
def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(conv_handler)
    app.add_handler(feedback_handler)
    app.add_handler(CommandHandler("report", report_command))
    app.add_handler(CommandHandler("summary", generate_and_send_summary))
    app.add_handler(CommandHandler("tip", send_health_tip))
    app.add_handler(MessageHandler(filters.VOICE, lambda u, c: process_voice(u, c, from_symptoms=False)))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_faq))

    # New bed management handlers
    app.add_handler(CommandHandler("beds", beds_command))
    app.add_handler(CommandHandler("allocate", allocate_command))
    app.add_handler(CommandHandler("release", release_command))
    app.add_handler(CommandHandler("discharge", discharge_command))

    print("✅ Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()

