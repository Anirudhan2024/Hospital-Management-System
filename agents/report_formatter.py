# agents/report_formatter.py
from reports.pdf_generator import generate_pdf
import os

def create_pdf_report(record: dict, summary_text: str):
    filename = f"{record['name'].replace(' ', '_')}_report.pdf"
    out_path = generate_pdf(record, summary_text, filename)
    return out_path
