"""Pure-Python deterministic PDF 1.4 scorecard generator (zero external binary dependencies)."""

from typing import Any


def _escape_pdf_text(text: str) -> str:
    ascii_clean = text.encode("latin-1", errors="replace").decode("latin-1")
    return ascii_clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_report_pdf_bytes(report_payload: dict[str, Any]) -> bytes:
    summary = report_payload.get("summary") or {}
    dims = report_payload.get("dimension_scores") or {}
    strengths = report_payload.get("strengths") or []
    weaknesses = report_payload.get("weaknesses") or []
    recs = report_payload.get("recommendations") or []
    questions = report_payload.get("question_breakdown") or []

    lines: list[tuple[str, int, str]] = [
        ("F2", 16, "MAITREYI - Technical Interview Assessment Report"),
        ("F1", 10, f"Interview ID: {report_payload.get('interview_id', '')}"),
        ("F1", 10, f"Role / Track: {summary.get('job_role', 'SDE')} ({summary.get('interview_type', 'DSA')}) | Difficulty: {summary.get('difficulty', '')}"),
        ("F1", 10, f"Overall Rubric Score: {summary.get('overall_score', 0)}/100 | Evidence Confidence: {int(float(summary.get('confidence', 0)) * 100)}%"),
        ("F1", 9, "Methodology Note: Score measures performance against the selected technical rubric, not innate intelligence."),
        ("F1", 10, " "),
        ("F2", 12, "1. Dimension Breakdown"),
    ]
    for dim_key, val in dims.items():
        lines.append(("F1", 10, f"  - {dim_key.replace('_', ' ').title()}: {val} / 100"))

    lines.append(("F1", 10, " "))
    lines.append(("F2", 12, "2. Question-Level Performance"))
    for qb in questions[:6]:
        lines.append(
            (
                "F1",
                10,
                f"  - {qb.get('code')}: {qb.get('title')} [{qb.get('verdict', 'NOT_SUBMITTED')}] ({qb.get('passed_count', 0)}/{qb.get('total_count', 0)} tests)",
            )
        )

    lines.append(("F1", 10, " "))
    lines.append(("F2", 12, "3. Key Strengths"))
    for s in (strengths[:4] or ["See detailed dimension evidence in JSON/Web report."]):
        lines.append(("F1", 9, f"  * {s[:95]}"))

    lines.append(("F1", 10, " "))
    lines.append(("F2", 12, "4. Growth Areas & Recommendations"))
    for w in weaknesses[:3]:
        lines.append(("F1", 9, f"  * Gap: {w[:95]}"))
    for r in recs[:4]:
        lines.append(("F1", 9, f"  -> Action: {r[:95]}"))

    y = 755
    stream_cmds = ["BT"]
    for font_ref, size, text in lines:
        if y < 55:
            break
        escaped = _escape_pdf_text(text)
        stream_cmds.append(f"/{font_ref} {size} Tf 1 0 0 1 48 {y} Tm ({escaped}) Tj")
        y -= size + 6
    stream_cmds.append("ET")
    content_bytes = "\n".join(stream_cmds).encode("latin-1")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
        f"6 0 obj\n<< /Length {len(content_bytes)} >>\nstream\n".encode("latin-1")
        + content_bytes
        + b"\nendstream\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(pdf)
