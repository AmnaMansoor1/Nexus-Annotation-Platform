"""Research-grade PDF report builder using ReportLab with proper Urdu shaping & RTL layout."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config

_URDU_RESHAPER = arabic_reshaper.ArabicReshaper(
    configuration={
        "language": "Urdu",
        "delete_harakat": False,
        "support_ligatures": True,
    }
)


def _contains_arabic_script(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06FF" or "\u0750" <= ch <= "\u077F" for ch in (text or ""))


def _find_unicode_font() -> tuple[str, Path | None]:
    """Locate a Unicode TTF font with Urdu Perso-Arabic glyph support."""
    candidates = [
        config.ASSETS_DIR / "fonts" / "NotoNaskhArabic-Regular.ttf",
        config.ASSETS_DIR / "fonts" / "NotoNastaliqUrdu-Regular.ttf",
        Path(r"C:\Windows\Fonts\ARIALUNI.TTF"),
        Path(r"C:\Windows\Fonts\tahoma.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return "NEXUSUnicode", path
    return "Helvetica", None


def _ensure_font_registered() -> str:
    font_name, font_path = _find_unicode_font()
    if font_name != "Helvetica" and font_path is not None:
        if font_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
    return font_name


def _escape_rl(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _format_rtl_lines_for_pdf(
    text: str,
    font_name: str,
    font_size: float,
    max_width_pt: float,
) -> list[str]:
    """Reshape Urdu ligatures, wrap to `max_width_pt`, then apply bidi per visual line."""
    visual_lines: list[str] = []
    for raw_para in (text or "").splitlines() or [""]:
        raw_para = raw_para.strip()
        if not raw_para:
            visual_lines.append("")
            continue
        reshaped = _URDU_RESHAPER.reshape(raw_para)
        wrapped = simpleSplit(reshaped, font_name, font_size, max_width_pt)
        for line in wrapped:
            visual_lines.append(_escape_rl(get_display(line)))
    return visual_lines


def generate_analysis_pdf(result: dict) -> bytes:
    """Build a structured, printable research PDF report and return raw PDF bytes."""
    font_name = _ensure_font_registered()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="NEXUS Urdu News Media Manipulation Analysis",
        author="NEXUS Public Analysis Platform",
    )

    page_width_pt = A4[0] - 36 * mm
    base_styles = getSampleStyleSheet()

    navy = colors.HexColor("#0F2942")
    teal = colors.HexColor("#0D7377")
    light_bg = colors.HexColor("#F4F7FA")
    border_col = colors.HexColor("#CBD5E1")
    pred_label = str(result.get("predicted_label", "Neutral"))
    pred_color = colors.HexColor("#15803D") if pred_label == "Neutral" else colors.HexColor("#C2410C")

    title_style = ParagraphStyle(
        "NexusTitle",
        parent=base_styles["Heading1"],
        fontName=font_name,
        fontSize=16,
        leading=20,
        textColor=navy,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "NexusSub",
        parent=base_styles["Normal"],
        fontName=font_name,
        fontSize=9.5,
        leading=13,
        textColor=teal,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "NexusSec",
        parent=base_styles["Heading2"],
        fontName=font_name,
        fontSize=11.5,
        leading=15,
        textColor=navy,
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "NexusBody",
        parent=base_styles["Normal"],
        fontName=font_name,
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )
    urdu_style = ParagraphStyle(
        "NexusUrdu",
        parent=base_styles["Normal"],
        fontName=font_name,
        fontSize=10.5,
        leading=17,
        alignment=2,  # TA_RIGHT for Urdu RTL
        textColor=colors.HexColor("#0F172A"),
    )
    disclaimer_style = ParagraphStyle(
        "NexusDisc",
        parent=base_styles["Normal"],
        fontName=font_name,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )

    story = []

    # Branding header
    logo_path = config.ASSETS_DIR / "logo.png"
    header_left = Paragraph("<b>NEXUS</b> &mdash; Public Analysis Platform", title_style)
    header_sub = Paragraph("Urdu News Media Manipulation Analysis Report", subtitle_style)
    if logo_path.exists():
        img = Image(str(logo_path), width=16 * mm, height=16 * mm)
        hdr_tbl = Table([[img, [header_left, header_sub]]], colWidths=[20 * mm, page_width_pt - 20 * mm])
        hdr_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        story.append(hdr_tbl)
    else:
        story.append(header_left)
        story.append(header_sub)

    story.append(Spacer(1, 4 * mm))

    # Metadata & Verdict table
    art_title = str(result.get("article_title") or "Untitled Urdu Article")
    if _contains_arabic_script(art_title):
        title_lines = _format_rtl_lines_for_pdf(art_title, font_name, 9.5, page_width_pt - 48 * mm)
        art_title_flow = Paragraph("<br/>".join(title_lines), ParagraphStyle("UT", parent=body_style, alignment=2))
    else:
        art_title_flow = Paragraph(_escape_rl(art_title), body_style)

    n_prob = float(result.get("neutral_probability", 0.0))
    m_prob = float(result.get("manipulative_probability", 0.0))
    conf = float(result.get("confidence", max(n_prob, m_prob)))
    prov_score = float(result.get("provisional_bias_score", 5.0 * m_prob))
    dom_cat = result.get("dominant_category") or "Dominant bias category detection is not currently available."
    analysis_id = str(result.get("analysis_id", "N/A"))
    analysis_date = str(result.get("analysis_date", "N/A"))
    word_count = int(result.get("word_count", 0))
    model_ver = str(result.get("model_version", config.MODEL_VERSION))

    meta_rows = [
        [Paragraph("<b>Analysis ID</b>", body_style), Paragraph(_escape_rl(analysis_id), body_style)],
        [Paragraph("<b>Article Title</b>", body_style), art_title_flow],
        [Paragraph("<b>Analysis Date (UTC)</b>", body_style), Paragraph(_escape_rl(analysis_date), body_style)],
        [Paragraph("<b>Word Count</b>", body_style), Paragraph(f"{word_count} words", body_style)],
        [
            Paragraph("<b>Predicted Label</b>", body_style),
            Paragraph(f"<font color='{pred_color.hexval()}'><b>{_escape_rl(pred_label.upper())}</b></font>", body_style),
        ],
        [Paragraph("<b>Model Confidence</b>", body_style), Paragraph(f"{conf * 100:.2f}%", body_style)],
        [Paragraph("<b>Neutral Probability</b>", body_style), Paragraph(f"{n_prob * 100:.2f}%", body_style)],
        [Paragraph("<b>Manipulative Probability</b>", body_style), Paragraph(f"{m_prob * 100:.2f}%", body_style)],
        [Paragraph("<b>Provisional Bias Score</b>", body_style), Paragraph(f"{prov_score:.2f} / 5.00 (binary probability proxy)", body_style)],
        [Paragraph("<b>Dominant Bias Category</b>", body_style), Paragraph(_escape_rl(str(dom_cat)), body_style)],
        [Paragraph("<b>Model Information</b>", body_style), Paragraph(_escape_rl(model_ver), body_style)],
    ]
    meta_tbl = Table(meta_rows, colWidths=[48 * mm, page_width_pt - 48 * mm])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_tbl)

    # Explanation & Provisional Score Note
    story.append(Paragraph("Model Output &amp; Methodology", section_style))
    story.append(Paragraph(_escape_rl(str(result.get("explanation", ""))), body_style))
    story.append(
        Paragraph(
            "<b>Provisional Bias Score Note:</b> Calculated as 5 &times; Manipulative Probability from the binary "
            "XLM-RoBERTa classifier; not an output of a separately trained regression head.",
            body_style,
        )
    )

    # Influential tokens if computed
    top_tokens = result.get("top_tokens") or []
    if top_tokens:
        story.append(Paragraph("Influential Token Signals (Model Input Sensitivity)", section_style))
        tokens_text = ", ".join(
            f"{get_display(_URDU_RESHAPER.reshape(t['word']))} ({t['score']:+.2f})"
            if _contains_arabic_script(t["word"])
            else f"{t['word']} ({t['score']:+.2f})"
            for t in top_tokens[:10]
        )
        story.append(Paragraph(_escape_rl(tokens_text), body_style))
        story.append(
            Paragraph(
                "Attribution Note: Input &times; Gradient scores indicate local embedding sensitivity toward the predicted "
                "class within the 256-token window; they do not establish objective bias or factual falsity.",
                disclaimer_style,
            )
        )

    # Original Article Text (with proper Urdu shaping & line-by-line RTL wrapping)
    story.append(Paragraph("Submitted Urdu Article Text", section_style))
    orig_text = str(result.get("original_text") or result.get("article_text") or "")
    if _contains_arabic_script(orig_text):
        rtl_lines = _format_rtl_lines_for_pdf(orig_text, font_name, 10.5, page_width_pt - 8 * mm)
        urdu_html = "<br/>".join(rtl_lines)
        art_box = Table([[Paragraph(urdu_html, urdu_style)]], colWidths=[page_width_pt])
    else:
        art_box = Table([[Paragraph(_escape_rl(orig_text), body_style)]], colWidths=[page_width_pt])
    art_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), light_bg),
                ("BOX", (0, 0), (-1, -1), 0.6, border_col),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(art_box)

    # Limitations & Disclaimer
    story.append(Paragraph("Limitations &amp; Academic Disclaimer", section_style))
    story.append(
        Paragraph(
            "NEXUS detects patterns associated with manipulative linguistic framing using a fine-tuned "
            "FacebookAI/xlm-roberta-base binary classifier (max 256 subword tokens; benchmark accuracy 70.77%, "
            "Macro F1 0.6955 on N=130 test articles). It is an AI research tool, not an automated fact-checker "
            "or a definitive judgment of truth, falsehood, or editorial intent.",
            disclaimer_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
