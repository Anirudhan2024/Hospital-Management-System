# utils/summary_utils.py
import os
import openai

openai.api_key = os.getenv("OPENAI_API_KEY")

def generate_summary(patient_data):
    """
    Generates a medical summary with clinical impressions, medicines, and tests.
    """
    prompt = f"""
    Patient Name: {patient_data.get('name')}
    Age: {patient_data.get('age')}
    Symptoms: {patient_data.get('symptoms')}

    Please generate a medical report containing:
    1. Clinical Summary
    2. Diagnosis Impressions
    3. Recommended Medicines (generic names only)
    4. Suggested Diagnostic Tests (if needed)
    """

    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",  # or your local Ollama model
            messages=[
                {"role": "system", "content": "You are an experienced medical doctor."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5
        )
        return response.choices[0].message["content"].strip()
    except Exception as e:
        return f"Error generating summary: {str(e)}"
