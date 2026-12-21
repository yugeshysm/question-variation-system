"""Printable A4 papers for saved batches."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

font = "Helvetica"
for candidate in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
    if Path(candidate).exists():
        pdfmetrics.registerFont(TTFont("Body", candidate))
        font = "Body"
        break

navy = HexColor("#18253d")
green = HexColor("#007956")


def render(batch_id, items, answers):
    target = BytesIO()
    title = "Answer key" if answers else "Question paper"
    doc = SimpleDocTemplate(target, pagesize=A4, leftMargin=48, rightMargin=48,
                            topMargin=75, bottomMargin=66, title=title, author="VOID WALKER")

    def frame(canvas, document):
        canvas.saveState()
        canvas.setFillColor(green)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(54, 798, "VOID WALKER")
        canvas.setFillColor(navy)
        canvas.drawRightString(541, 798, f"{title}    /    Set {batch_id}")
        canvas.setStrokeColor(green)
        canvas.line(54, 784, 541, 784)
        canvas.setFont("Helvetica", 9)
        canvas.drawString(54, 36, "Review AI-generated answers against trusted sources." if answers else "Write your answers clearly.")
        canvas.drawRightString(541, 36, f"Page {document.page}")
        canvas.restoreState()

    body = ParagraphStyle("Body", fontName=font, textColor=navy, fontSize=11, leading=17, spaceAfter=10)
    label = ParagraphStyle("Label", fontName="Helvetica-Bold", fontSize=10, leading=16,
                           textColor=green, keepWithNext=True, spaceAfter=4)
    story = [Paragraph(title, ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=24,
                                              leading=32, textColor=navy)), Spacer(1, 14)]
    if not answers:
        story.extend([Paragraph("Name __________________________________    Date ______________", body),
                      Spacer(1, 16)])
    for i, item in enumerate(items, 1):
        story.append(Paragraph(f"QUESTION {i:02d}", label))
        story.append(Paragraph(escape(item.variation_question).replace("\n", "<br/>"), body))
        if answers:
            story.extend([Paragraph(f"ANSWER {i:02d}", label),
                          Paragraph(escape(item.answer_key or "No answer saved").replace("\n", "<br/>"), body)])
        story.append(Spacer(1, 14 if answers else 40))
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return target.getvalue()
