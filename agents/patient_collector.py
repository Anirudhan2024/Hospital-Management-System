from agents.summary_writer import generate_summary
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import ContextTypes, ConversationHandler
from utils.helpers import save_to_google_sheets
import subprocess
import os

# Store latest record and summary per user
latest_data = {}

NAME, AGE, SYMPTOMS, DOCTOR_TYPE, DEPARTMENT, SELECT_DOCTOR, SELECT_SLOT, DATE, APPOINTMENT_TYPE = range(9)

DOCTORS = {
    "General": ["Dr. Sharma", "Dr. Iqbal"],
    "Cardiology": ["Dr. Mehta", "Dr. Rao"],
    "Neurology": ["Dr. Das", "Dr. Singh"],
    "Orthopedics": ["Dr. Nair", "Dr. Menon"]
}

SLOTS = {
    "Dr. Sharma": ["10:00 AM", "11:00 AM"],
    "Dr. Iqbal": ["2:00 PM", "3:00 PM"],
    "Dr. Mehta": ["9:00 AM", "12:00 PM"],
    "Dr. Rao": ["1:00 PM", "4:00 PM"],
    "Dr. Das": ["10:30 AM", "2:30 PM"],
    "Dr. Singh": ["11:30 AM", "3:30 PM"],
    "Dr. Nair": ["9:30 AM", "1:30 PM"],
    "Dr. Menon": ["12:30 PM", "3:00 PM"]
}


# ======================
# Conversation Handlers
# ======================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("👋 Welcome to Hospital Bot! Please enter your full name:")
    context.user_data.clear()
    return NAME


async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["name"] = update.message.text
    await update.message.reply_text("🧓 Please enter your age:")
    return AGE


async def get_age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["age"] = update.message.text
    await update.message.reply_text("📝 Please describe your symptoms (or send a voice message):")
    return SYMPTOMS


async def get_symptoms(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["symptoms"] = update.message.text
    return await ask_doctor_type(update, context)


async def handle_voice_symptoms(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    voice_file = await update.message.voice.get_file()
    ogg_path = "voice.ogg"
    wav_path = "voice.wav"
    await voice_file.download_to_drive(ogg_path)

    subprocess.run(
        ["ffmpeg", "-i", ogg_path, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav_path, "-y"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )

    import openai
    openai.api_key = os.getenv("OPENAI_API_KEY")
    with open(wav_path, "rb") as audio_file:
        transcript = openai.Audio.transcriptions.create(
            model="whisper-1",
            file=audio_file
        )

    symptoms_text = transcript["text"]
    context.user_data["symptoms"] = symptoms_text
    await update.message.reply_text(f"📝 Got it. You said: {symptoms_text}")
    return await ask_doctor_type(update, context)


async def ask_doctor_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyboard = [
        [InlineKeyboardButton("General Doctor", callback_data="General")],
        [InlineKeyboardButton("Department-specific Doctor", callback_data="Department")]
    ]
    await update.message.reply_text(
        "👨‍⚕️ Would you like to see a general doctor or a department-specific doctor?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return DOCTOR_TYPE


async def handle_doctor_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    doctor_type = query.data

    if doctor_type == "General":
        context.user_data["doctor_type"] = "General"
        doctors = DOCTORS["General"]
        keyboard = [[InlineKeyboardButton(doc, callback_data=doc)] for doc in doctors]
        await query.edit_message_text("🩺 Please select a general doctor:")
        await query.message.reply_text("Choose a doctor:", reply_markup=InlineKeyboardMarkup(keyboard))
        return SELECT_DOCTOR
    else:
        context.user_data["doctor_type"] = "Department"
        departments = list(DOCTORS.keys())[1:]
        keyboard = [[InlineKeyboardButton(dep, callback_data=dep)] for dep in departments]
        await query.edit_message_text("🏥 Please choose a department:")
        await query.message.reply_text("Departments:", reply_markup=InlineKeyboardMarkup(keyboard))
        return DEPARTMENT


async def handle_department(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    department = query.data
    context.user_data["department"] = department

    doctors = DOCTORS[department]
    keyboard = [[InlineKeyboardButton(doc, callback_data=doc)] for doc in doctors]
    await query.edit_message_text(f"🩺 Doctors in {department} department:")
    await query.message.reply_text("Choose a doctor:", reply_markup=InlineKeyboardMarkup(keyboard))
    return SELECT_DOCTOR


async def handle_doctor_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    doctor = query.data
    context.user_data["doctor"] = doctor

    slots = SLOTS.get(doctor, ["9:00 AM", "10:00 AM"])
    keyboard = [[InlineKeyboardButton(slot, callback_data=slot)] for slot in slots]
    await query.edit_message_text(f"⏰ Available slots for {doctor}:")
    await query.message.reply_text("Choose a time slot:", reply_markup=InlineKeyboardMarkup(keyboard))
    return SELECT_SLOT


async def handle_slot_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    slot = query.data
    context.user_data["slot"] = slot

    keyboard = [
        [InlineKeyboardButton("Emergency", callback_data="Emergency")],
        [InlineKeyboardButton("Normal", callback_data="Normal")]
    ]
    await query.edit_message_text("🚨 Is this an emergency or a normal appointment?")
    await query.message.reply_text("Choose appointment type:", reply_markup=InlineKeyboardMarkup(keyboard))
    return APPOINTMENT_TYPE


async def handle_appointment_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    appointment_type = query.data
    context.user_data["appointment_type"] = appointment_type

    await query.edit_message_text("📅 Please enter your preferred appointment date (YYYY-MM-DD):")
    return DATE


async def get_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["date"] = update.message.text

    record = {
        "name": context.user_data['name'],
        "age": context.user_data['age'],
        "symptoms": context.user_data['symptoms'],
        "doctor": context.user_data['doctor'],
        "datetime": f"{context.user_data['date']} - {context.user_data['slot']}",
        "appointment_type": context.user_data['appointment_type'],
    }

    try:
        summary = generate_summary(record)
    except Exception as e:
        print("❌ Failed to generate summary:", e)
        await update.message.reply_text("⚠️ Error: Could not generate the medical summary.")
        return ConversationHandler.END

    user_id = update.effective_user.id
    latest_data[user_id] = {
        "record": record,
        "summary": summary
    }

    try:
        save_to_google_sheets(record)
    except Exception as e:
        print("❌ Failed to save to Google Sheets:", e)
        await update.message.reply_text("⚠️ Error: Could not save appointment details.")
        return ConversationHandler.END

    await update.message.reply_text(
        f"✅ Appointment scheduled!\n"
        f"👤 Name: {record['name']}\n"
        f"🎂 Age: {record['age']}\n"
        f"💬 Symptoms: {record['symptoms']}\n"
        f"🩺 Doctor: {record['doctor']}\n"
        f"📅 Date & Time: {record['datetime']}\n"
        f"📌 Type: {record['appointment_type']}",
        reply_markup=ReplyKeyboardRemove()
    )

    return ConversationHandler.END


def get_latest_data(user_id):
    user_entry = latest_data.get(user_id)
    if user_entry:
        return user_entry["record"], user_entry["summary"]
    return None, None


async def summary_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    record, summary = get_latest_data(user_id)
    if summary:
        await update.message.reply_text(f"📝 Your latest summary:\n\n{summary}")
    else:
        await update.message.reply_text("⚠️ No summary found. Please book an appointment first.")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Appointment process cancelled.")
    return ConversationHandler.END
