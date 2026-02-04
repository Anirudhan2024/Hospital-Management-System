from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
import os
from datetime import datetime
from config import REPORTS_DIR


def generate_pdf(record, summary_text, filename):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import A4

    styles = getSampleStyleSheet()
    out_path = os.path.join(REPORTS_DIR, filename)

    try:
        doc = SimpleDocTemplate(out_path, pagesize=A4)
        story = []

        story.append(Paragraph(f"<b>Patient Name:</b> {record['name']}", styles["Normal"]))
        story.append(Paragraph(f"<b>Age:</b> {record['age']}", styles["Normal"]))
        story.append(Paragraph(f"<b>Symptoms:</b> {record['symptoms']}", styles["Normal"]))
        story.append(Paragraph(f"<b>Doctor:</b> {record['doctor']}", styles["Normal"]))
        story.append(Paragraph(f"<b>Date/Time:</b> {record.get('date', 'N/A')}", styles["Normal"]))
        story.append(Spacer(1, 12))
        story.append(Paragraph("<b>Clinical Summary:</b>", styles["Normal"]))
        story.append(Paragraph(summary_text.replace('\n', '<br/>'), styles["Normal"]))

        doc.build(story)
        return out_path
    except Exception as e:
        print(f"[PDF ERROR] {e}")
        return None

