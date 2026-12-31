from __future__ import annotations

from pathlib import Path
from typing import Callable
import os
import re
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image as RLImage, PageTemplate, PageBreak,
    Paragraph, Spacer, Table, TableStyle,
)

Progress = Callable[[str, float], None]


def format_timestamp(seconds: float) -> str:
    """Format non-negative seconds as HH:MM:SS or HH:MM:SS.mmm."""
    seconds = max(0.0, float(seconds))
    millis_total = int(round(seconds * 1000))
    hours, remainder = divmod(millis_total, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    base = f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{base}.{millis:03d}" if millis else base


def _clean_text(value: str) -> str:
    return re.sub(r"[\r\n]+", " ", str(value)).strip()


def _register_fonts() -> tuple[str, str]:
    """Register Windows Arial fonts for broad Unicode coverage."""
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    regular = fonts / "arial.ttf"
    bold = fonts / "arialbd.ttf"
    if not regular.is_file() or not bold.is_file():
        raise FileNotFoundError(f"Windows Arial fonts were not found in {fonts}")
    if "VideoToAIArial" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("VideoToAIArial", str(regular)))
        pdfmetrics.registerFont(TTFont("VideoToAIArial-Bold", str(bold)))
    return "VideoToAIArial", "VideoToAIArial-Bold"


def write_report(
    pdf: Path,
    txt: Path,
    title: str,
    frames: list[tuple[float, Path]],
    segments: list[tuple[float, float, str]],
    source: str,
    progress: Progress,
) -> None:
    """Write a frame report PDF and a matching UTF-8 transcript."""
    pdf, txt = Path(pdf), Path(txt)
    title = _clean_text(title) or "Video analysis"
    source = _clean_text(source)
    sorted_frames = sorted(((float(t), Path(p)) for t, p in frames), key=lambda item: item[0])
    sorted_segments = sorted(
        ((float(start), float(end), _clean_text(text)) for start, end, text in segments),
        key=lambda item: (item[0], item[1]),
    )
    txt.parent.mkdir(parents=True, exist_ok=True)
    pdf.parent.mkdir(parents=True, exist_ok=True)

    transcript_lines = [title, f"Source: {source}", "", "Transcript", "----------"]
    if sorted_segments:
        transcript_lines.extend(
            f"[{format_timestamp(start)} – {format_timestamp(end)}] {text}"
            for start, end, text in sorted_segments if text
        )
    else:
        transcript_lines.append("No speech was detected and no subtitles were available.")
    txt.write_text("\n".join(transcript_lines) + "\n", encoding="utf-8")

    regular_font, bold_font = _register_fonts()
    page_w, page_h = A4
    margin = 18 * mm
    content_w = page_w - 2 * margin
    content_h = page_h - 2 * margin
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle", parent=styles["Title"], fontName=bold_font,
        fontSize=22, leading=27, textColor=colors.HexColor("#172238"),
        alignment=TA_LEFT, spaceAfter=7 * mm,
    ))
    styles.add(ParagraphStyle(
        name="Meta", parent=styles["BodyText"], fontName=regular_font,
        fontSize=9, leading=13, textColor=colors.HexColor("#566174"), wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="Section", parent=styles["Heading1"], fontName=bold_font,
        fontSize=16, leading=20, textColor=colors.HexColor("#172238"),
        spaceBefore=4 * mm, spaceAfter=4 * mm,
    ))
    styles.add(ParagraphStyle(
        name="FrameStamp", parent=styles["Heading3"], fontName=bold_font,
        fontSize=11, leading=14, textColor=colors.HexColor("#172238"), spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="TranscriptLine", parent=styles["BodyText"], fontName=regular_font,
        fontSize=9.5, leading=14, spaceAfter=2.5 * mm, wordWrap="CJK",
    ))

    def decorate(canvas, doc):
        progress("Writing PDF", 0.96)
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#D9DFE8"))
        canvas.setLineWidth(0.5)
        canvas.line(margin, 13 * mm, page_w - margin, 13 * mm)
        canvas.setFont(regular_font, 8)
        canvas.setFillColor(colors.HexColor("#667085"))
        canvas.drawString(margin, 8.5 * mm, title[:65])
        canvas.drawRightString(page_w - margin, 8.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(str(pdf), pagesize=A4, leftMargin=margin,
                          rightMargin=margin, topMargin=margin, bottomMargin=19 * mm,
                          title=title, author="Video to AI")
    doc.addPageTemplates([PageTemplate(
        id="main", frames=[Frame(margin, 19 * mm, content_w, content_h,
                                 leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
        onPage=decorate,
    )])

    story = [Paragraph("Video to AI", styles["ReportTitle"]),
             Paragraph(escape(title), styles["Section"]),
             Paragraph(f"<b>Source</b> &nbsp; {escape(source or 'Local video')}", styles["Meta"]),
             Spacer(1, 8 * mm), Paragraph("Timestamped frames", styles["Section"])]
    if not sorted_frames:
        story.append(Paragraph("No frames were extracted from the selected clip.", styles["Meta"]))
    else:
        for i, (timestamp, path) in enumerate(sorted_frames):
            if i % 2 == 1:
                story.append(PageBreak())
            progress("Building frame pages", 0.55 + 0.35 * i / max(1, len(sorted_frames)))
            try:
                with Image.open(path) as image:
                    width, height = image.size
                max_w, max_h = content_w - 4 * mm, 91 * mm
                scale = min(max_w / width, max_h / height)
                pic = RLImage(str(path), width=width * scale, height=height * scale)
                pic.hAlign = "CENTER"
                block = Table([
                    [Paragraph(format_timestamp(timestamp), styles["FrameStamp"])],
                    [pic],
                ], colWidths=[content_w])
                block.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                    ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#D9DFE8")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
                    ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
                ]))
                story.append(block)
            except (OSError, ValueError) as exc:
                error_text = escape(str(exc))
                story.append(Paragraph(
                    f"{format_timestamp(timestamp)} — image could not be embedded ({error_text})",
                    styles["Meta"],
                ))
            if i % 2 == 1:
                story.append(Spacer(1, 4 * mm))

    story.extend([PageBreak(), Paragraph("Transcript", styles["Section"]),
                  Paragraph("Timestamps show each subtitle or recognized speech segment.", styles["Meta"]),
                  Spacer(1, 4 * mm)])
    if not sorted_segments:
        story.append(Paragraph("No speech was detected and no subtitles were available.", styles["Meta"]))
    else:
        for start, end, segment_text in sorted_segments:
            if not segment_text:
                continue
            progress("Adding transcript", 0.90)
            safe_text = escape(segment_text)
            story.append(Paragraph(
                f"<b>{format_timestamp(start)} – {format_timestamp(end)}</b> &nbsp; {safe_text}",
                styles["TranscriptLine"],
            ))

    doc.build(story)
    progress("Report saved", 1.0)

