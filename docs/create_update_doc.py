from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


OUT = "docs/autobid-update-and-testing-guide-2026-04-27.docx"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text, bold=False, color=None):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(text)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    paragraph.paragraph_format.space_after = Pt(0)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_heading(doc, text, level=1):
    heading = doc.add_heading(text, level=level)
    for run in heading.runs:
        run.font.color.rgb = RGBColor(15, 23, 42)
    return heading


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(item)


def add_code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    run.font.size = Pt(9)
    return p


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for index, header in enumerate(headers):
        set_cell_text(hdr[index], header, bold=True, color="FFFFFF")
        set_cell_shading(hdr[index], "0F172A")
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            set_cell_text(cells[index], value)
    doc.add_paragraph()
    return table


doc = Document()
section = doc.sections[0]
section.top_margin = Inches(0.65)
section.bottom_margin = Inches(0.65)
section.left_margin = Inches(0.8)
section.right_margin = Inches(0.8)

styles = doc.styles
styles["Normal"].font.name = "Arial"
styles["Normal"].font.size = Pt(10.5)
styles["Normal"]._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.LEFT
run = title.add_run("AutoBid Update & Testing Guide")
run.bold = True
run.font.size = Pt(24)
run.font.color.rgb = RGBColor(15, 23, 42)
subtitle = doc.add_paragraph("Implementation documentation for the 2026-04-27 safe update branch")
subtitle.runs[0].font.color.rgb = RGBColor(71, 85, 105)

meta = doc.add_paragraph()
meta.add_run("Repository: ").bold = True
meta.add_run(r"C:\Users\wegen\Documents\Codex\2026-04-26\can-add-github-same-as-the\Autobid")
meta.add_run("\nBranch: ").bold = True
meta.add_run("codex/audit-fixes")
meta.add_run("\nDeployment target: ").bold = True
meta.add_run("single VPS full-stack release")

add_heading(doc, "Executive Summary", 1)
doc.add_paragraph(
    "This document records the implementation updates made after the safe AutoBid update plan. "
    "The work completed the MVP surfaces for daily digest email, bid generation with downloadable "
    "documents, customer UI pages, submission dry-run scaffolding, update rollout scripting, and "
    "self-healing repair packet creation."
)

add_table(
    doc,
    ["Area", "Implemented Result", "Status"],
    [
        ["Daily digest", "Resend-backed digest service, HTML/text body, Celery Beat schedule, digest logs.", "MVP complete"],
        ["Bid documents", "Claude bid text saved to database, DOCX output, PDF output, download endpoints.", "MVP complete"],
        ["Customer UI", "Vite React routes for digest, tenders, bid review, pipeline, profile, and master.", "MVP complete"],
        ["Submission bot", "Playwright dry-run endpoint and UI button; no live submission.", "Dry-run only"],
        ["Rollout", "update-all-clients.sh plus client inventory example.", "MVP scaffold"],
        ["Self-healing", "Repair packet writer for scraper and digest failures.", "MVP scaffold"],
    ],
)

add_heading(doc, "Backend Updates", 1)
add_bullets(
    doc,
    [
        "Added reusable Claude service with configurable base URL, model, timeout, and retry count.",
        "Added bid APIs for list, detail, DOCX download, and PDF download.",
        "Added PDF generation from stored bid text without introducing a heavy system dependency.",
        "Added digest APIs for summary, send/dry-run, and recent digest logs.",
        "Added submission dry-run API that records structured job logs and never performs final submission.",
        "Added master clients API using MASTER_CLIENTS_JSON for MVP dashboard data.",
        "Added self-healing repair packet generation for scraper and digest failures.",
    ],
)

add_table(
    doc,
    ["Endpoint", "Purpose"],
    [
        ["GET /health", "Backend healthcheck."],
        ["GET /digest/summary", "Dashboard digest totals and top matches."],
        ["POST /digest/send?dry_run=true", "Render and log digest without sending email."],
        ["GET /bids", "List generated bids."],
        ["GET /bids/{id}", "Load bid detail and preview text."],
        ["GET /bids/{id}/download", "Download DOCX bid file."],
        ["GET /bids/{id}/download.pdf", "Download or lazily generate PDF bid file."],
        ["POST /submissions/dry-run/{bid_id}", "Run safe browser dry-run; no final submit."],
        ["GET /master/clients", "Return configured master dashboard clients."],
    ],
)

add_heading(doc, "Database & Migrations", 1)
doc.add_paragraph("A new Alembic migration was added:")
add_code(doc, "backend/migrations/versions/b20260427_add_digest_bid_submission.py")
add_bullets(
    doc,
    [
        "Adds bid.generated_text and bid.docx_filename.",
        "Creates digest table with sent_at, tender_count, top_tenders, status, and error fields.",
        "Creates submission_job table with bid/tender references, dry-run mode, status, logs, and timestamps.",
        "Existing bid.pdf_path is reused to store generated PDF paths.",
    ],
)

add_heading(doc, "Frontend Updates", 1)
add_bullets(
    doc,
    [
        "Kept Vite + React as the frontend framework.",
        "Added react-router-dom for routed pages.",
        "Added shared API helper and typed frontend models.",
        "Reworked the bids page into a two-column review workspace similar to the reference: generated bids list on the left, selected bid detail and content preview on the right.",
        "Added PDF download action next to DOCX download and tender navigation.",
        "Profile page can update the first customer profile through the backend API.",
    ],
)

add_heading(doc, "Docker & Runtime Fixes", 1)
add_bullets(
    doc,
    [
        "Removed Uvicorn --reload from the backend container command to avoid Windows bind-mount watcher crashes.",
        "Removed Playwright browser installation from Docker build so optional submission dry-run setup does not block the whole backend image.",
        "Added Docker volumes for bid documents and repair packets.",
        "Added environment variables for Resend, dashboard URL, Anthropic base URL/model, bid output, repair packets, and master clients.",
        "Changed Resend import to lazy runtime import so Celery worker and beat can start even when email sending is not configured yet.",
    ],
)

add_heading(doc, "Environment Variables", 1)
add_table(
    doc,
    ["Variable", "Use"],
    [
        ["ANTHROPIC_API_KEY", "Claude analysis and bid generation."],
        ["ANTHROPIC_BASE_URL", "Anthropic API host; defaults to https://api.anthropic.com."],
        ["ANTHROPIC_MODEL", "Claude model name."],
        ["RESEND_API_KEY", "Daily digest email sending."],
        ["DIGEST_FROM_EMAIL", "Digest sender."],
        ["DIGEST_TO_EMAIL", "Digest recipient."],
        ["DASHBOARD_BASE_URL", "Links inside digest emails."],
        ["BID_OUTPUT_DIR", "DOCX/PDF bid storage path."],
        ["REPAIR_PACKET_DIR", "Self-healing repair packet storage path."],
        ["MASTER_CLIENTS_JSON", "MVP master dashboard client inventory."],
    ],
)

add_heading(doc, "How To Test Locally", 1)
doc.add_paragraph("From the repository root:")
add_code(doc, r"docker compose -f infrastructure\docker-compose.yml config")
add_code(doc, r"py -3 -m compileall backend\app backend\migrations")
add_code(doc, r"& 'C:\Users\wegen\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m pytest backend\tests")
doc.add_paragraph("Frontend checks:")
add_code(doc, "cd frontend\nnpm run lint\nnpm run build\nnpm audit --audit-level=high")
doc.add_paragraph("Start the stack:")
add_code(doc, r"docker compose -f infrastructure\docker-compose.yml down")
add_code(doc, r"docker compose -f infrastructure\docker-compose.yml up --build")
doc.add_paragraph("Smoke-test API endpoints:")
add_code(doc, "curl http://localhost:8000/health\ncurl http://localhost:8000/tenders\ncurl http://localhost:8000/bids")

add_heading(doc, "Known Local Issues & Fixes", 1)
add_table(
    doc,
    ["Symptom", "Cause", "Fix"],
    [
        ["NetworkError in frontend", "Backend API is down or crashed.", "Check backend logs and curl /health."],
        ["No module named docx", "Backend image was not rebuilt after adding python-docx.", "Rebuild backend/celery images with --no-cache."],
        ["No module named resend", "Old image or eager import.", "Rebuild after lazy import fix; Resend is only required for real email sends."],
        ["playwright install --with-deps failed", "Browser install blocked image build.", "The build-time install step was removed; test main app first."],
        ["Uvicorn Bad address /app/tests", "Reload watcher problem on Windows bind mount.", "Backend Dockerfile now runs without --reload."],
    ],
)

add_heading(doc, "VPS Deployment Checklist", 1)
add_bullets(
    doc,
    [
        "Rotate exposed Anthropic and Clerk keys before production.",
        "Create production .env directly on the VPS; do not commit secrets.",
        "Back up Postgres with pg_dump before applying migrations.",
        "Fetch a release tag, run alembic upgrade head, then rebuild and start Docker Compose.",
        "Verify /health, frontend login, tender list, bid generation, DOCX/PDF download, digest dry-run, and Uptime Kuma.",
        "Only use update-all-clients.sh after the single-VPS release path is proven.",
    ],
)

add_heading(doc, "Current Limitations", 1)
add_bullets(
    doc,
    [
        "Submission automation remains dry-run only; live submission is intentionally disabled.",
        "PDF output is a clean text PDF MVP, not a full branded layout engine.",
        "Master dashboard is driven by JSON configuration and is not yet a full central control plane.",
        "Self-healing creates repair packets for review; it does not auto-merge or auto-deploy fixes.",
        "Playwright browser dependencies may still need manual installation inside the container before dry-run browser automation works.",
    ],
)

doc.add_page_break()
add_heading(doc, "Changed File Groups", 1)
add_table(
    doc,
    ["Group", "Representative Files"],
    [
        ["Backend APIs", "backend/app/api/bid.py, digest.py, submissions.py, master.py"],
        ["Backend services", "backend/app/services/claude.py, documents.py, digest.py, self_healing.py"],
        ["Database", "backend/app/models.py, migrations/versions/b20260427_add_digest_bid_submission.py"],
        ["Frontend", "frontend/src/App.tsx, frontend/src/api.ts, package.json"],
        ["Deployment", "backend/Dockerfile, infrastructure/docker-compose.yml, .env.example"],
        ["Scripts", "scripts/update-all-clients.sh, scripts/clients.example.json"],
    ],
)

doc.save(OUT)
print(OUT)
