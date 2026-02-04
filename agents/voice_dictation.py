# agents/voice_dictation.py
import os

def transcribe_with_whisper(audio_path: str) -> str:
    try:
        import whisper
    except Exception as e:
        raise RuntimeError("Whisper not installed or failed to import.") from e

    model = whisper.load_model("base")  # choose model size as needed
    result = model.transcribe(audio_path)
    return result.get("text", "")

def transcribe_with_speech_recognition(audio_path: str) -> str:
    import speech_recognition as sr
    r = sr.Recognizer()
    with sr.AudioFile(audio_path) as source:
        audio = r.record(source)
    try:
        return r.recognize_google(audio)
    except Exception:
        return ""

def transcribe_audio(audio_path: str) -> str:
    # prefer whisper if available
    try:
        return transcribe_with_whisper(audio_path)
    except Exception:
        return transcribe_with_speech_recognition(audio_path)
