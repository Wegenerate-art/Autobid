import re
import textwrap
from pathlib import Path
from uuid import UUID

from docx import Document


BID_OUTPUT_DIR = Path(__import__("os").getenv("BID_OUTPUT_DIR", "/data/bids"))


def safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return cleaned[:80] or "bid"


def write_bid_docx(bid_id: UUID, tender_title: str, customer_name: str, bid_text: str) -> tuple[str, str]:
    BID_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{safe_filename(tender_title)}-{bid_id}.docx"
    path = BID_OUTPUT_DIR / filename

    document = Document()
    document.add_heading("Bid Response", level=1)
    document.add_paragraph(customer_name)
    document.add_paragraph(tender_title)

    for block in bid_text.splitlines():
        text = block.strip()
        if not text:
            continue
        if len(text) < 80 and not text.endswith("."):
            document.add_heading(text, level=2)
        elif text.startswith(("- ", "* ")):
            document.add_paragraph(text[2:], style="List Bullet")
        else:
            document.add_paragraph(text)

    document.save(path)
    return str(path), filename


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_bid_pdf(bid_id: UUID, tender_title: str, customer_name: str, bid_text: str) -> tuple[str, str]:
    BID_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{safe_filename(tender_title)}-{bid_id}.pdf"
    path = BID_OUTPUT_DIR / filename

    lines = ["Bid Response", customer_name, tender_title, ""]
    for paragraph in bid_text.splitlines():
        wrapped = textwrap.wrap(paragraph.strip(), width=88) if paragraph.strip() else [""]
        lines.extend(wrapped)

    content_lines = ["BT", "/F1 11 Tf", "50 792 Td", "14 TL"]
    first = True
    for line in lines[:52]:
        if first:
            content_lines.append(f"({_pdf_escape(line)}) Tj")
            first = False
        else:
            content_lines.append(f"T* ({_pdf_escape(line)}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(output)
    return str(path), filename
