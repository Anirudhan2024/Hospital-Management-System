import google.generativeai as genai
import os

# Configure Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def generate_summary(record):
    """
    Generate clinical summary using Gemini API.
    record is a dictionary containing appointment details.
    """
    try:
        prompt = f"""
        Patient Name: {record.get('name')}
        Age: {record.get('age')}
        Symptoms: {record.get('symptoms')}

        Please generate:
        1. Clinical Summary
        2. Diagnosis Impressions
        3. Recommended Tests (optional)
        """
        model = genai.GenerativeModel("gemini-flash-latest")  # <-- Use correct model name
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"❌ Failed to generate summary: {e}"
