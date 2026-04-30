from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUT = Path("docs/autobid-adk-priority-updates-and-troubleshooting-2026-04-27.docx")


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text, bold=False, color=None):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.05
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(8.8)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_cell_margin(cell, top=80, start=90, bottom=80, end=90):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_width(table, widths):
    for row in table.rows:
        for index, width in enumerate(widths):
            row.cells[index].width = Inches(width)


def add_heading(doc, text, level=1):
    heading = doc.add_heading(text, level=level)
    for run in heading.runs:
        run.font.name = "Aptos Display"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos Display")
        run.font.color.rgb = RGBColor(15, 23, 42)
    heading.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    heading.paragraph_format.space_after = Pt(4)
    return heading


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.08
        run = p.add_run(item)
        run.font.size = Pt(9.5)


def add_code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(5)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor(30, 41, 59)


def add_note(doc, title, text, fill="EFF6FF", border="60A5FA"):
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    set_cell_margin(cell, top=120, bottom=120, start=140, end=140)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(title)
    r.bold = True
    r.font.color.rgb = RGBColor.from_string("0F172A")
    r.font.size = Pt(9.5)
    p.add_run(f"\n{text}").font.size = Pt(9.3)
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        elem = OxmlElement(f"w:{side}")
        elem.set(qn("w:val"), "single")
        elem.set(qn("w:sz"), "8")
        elem.set(qn("w:color"), border)
        borders.append(elem)
    tc_pr.append(borders)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    if widths:
        set_table_width(table, widths)
    hdr = table.rows[0].cells
    for index, header in enumerate(headers):
        set_cell_text(hdr[index], header, bold=True, color="FFFFFF")
        set_cell_shading(hdr[index], "0F172A")
        set_cell_margin(hdr[index], top=95, bottom=95, start=100, end=100)
    for row_number, row in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(row):
            set_cell_text(cells[index], value)
            set_cell_margin(cells[index])
            if row_number % 2 == 0:
                set_cell_shading(cells[index], "F8FAFC")
    doc.add_paragraph().paragraph_format.space_after = Pt(3)
    return table


def add_checklist(doc, items):
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    headers = ["Check", "Command or Action", "Expected Result"]
    widths = [0.8, 3.3, 2.3]
    set_table_width(table, widths)
    for idx, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[idx], header, bold=True, color="FFFFFF")
        set_cell_shading(table.rows[0].cells[idx], "334155")
        set_cell_margin(table.rows[0].cells[idx])
    for check, action, expected in items:
        cells = table.add_row().cells
        for idx, text in enumerate((check, action, expected)):
            set_cell_text(cells[idx], text)
            set_cell_margin(cells[idx])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


doc = Document()
section = doc.sections[0]
section.top_margin = Inches(0.62)
section.bottom_margin = Inches(0.62)
section.left_margin = Inches(0.75)
section.right_margin = Inches(0.75)

styles = doc.styles
styles["Normal"].font.name = "Aptos"
styles["Normal"].font.size = Pt(9.8)
styles["Normal"]._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos")

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.LEFT
run = title.add_run("AutoBid ADK, Business Safety, and Bid Protection Updates")
run.bold = True
run.font.name = "Aptos Display"
run._element.rPr.rFonts.set(qn("w:eastAsia"), "Aptos Display")
run.font.size = Pt(22)
run.font.color.rgb = RGBColor(15, 23, 42)

subtitle = doc.add_paragraph()
subtitle.paragraph_format.space_after = Pt(4)
subtitle_run = subtitle.add_run("Implementation and troubleshooting guide")
subtitle_run.font.size = Pt(12)
subtitle_run.font.color.rgb = RGBColor(71, 85, 105)

meta = doc.add_paragraph()
meta.paragraph_format.space_after = Pt(8)
meta.add_run("Date: ").bold = True
meta.add_run(date.today().isoformat())
meta.add_run("\nProject: ").bold = True
meta.add_run(r"C:\Users\wegen\Documents\Codex\2026-04-26\can-add-github-same-as-the\Autobid V2.0")
meta.add_run("\nScope: ").bold = True
meta.add_run("Google ADK workflow, Priority 1 business binding, Priority 3 eligibility, Priority 5 bid-generation protection")

add_note(
    doc,
    "Safety Position",
    "The system can evaluate, rank, draft, dry-run, and approve readiness, but it still does not auto-submit bids. Real submission remains explicitly human-gated.",
    fill="ECFDF5",
    border="10B981",
)

add_heading(doc, "Executive Summary", 1)
doc.add_paragraph(
    "This document records the recent AutoBid updates made to remove ambiguous AI decisions, strengthen deterministic eligibility before AI, add Google ADK workflow orchestration, and protect bid generation from unsafe drafts."
)

add_table(
    doc,
    ["Area", "Implemented Result", "Status"],
    [
        ["Google ADK workflow", "Added ADK-facing workflow module, agent specs, match evaluation, draft workflow, dry-run workflow, and approval route.", "Implemented"],
        ["Priority 1", "Business-scoped analysis/generation added through /businesses routes. First-customer fallback removed from decision paths.", "Implemented"],
        ["Priority 3", "Eligibility now checks CPV, region, value, certificates, language, and deadline before AI.", "Implemented"],
        ["Priority 5", "SKIP bids are blocked unless manually overridden with a reason. Qualification snapshots are stored on bids.", "Implemented"],
        ["Frontend", "Added Matches page, business selector, qualification warnings, override reason UI, and bid safety metadata display.", "Implemented"],
        ["Verification", "Backend tests, compile check, frontend lint, and frontend build passed after implementation.", "Passed"],
    ],
    widths=[1.35, 4.1, 1.15],
)

add_heading(doc, "Backend Updates", 1)
add_heading(doc, "Google ADK Workflow", 2)
add_bullets(
    doc,
    [
        "Added app/adk/agents.py with named workflow agent specifications for discovery, qualification, client matching, bid drafting, and submission review.",
        "Added app/adk/workflows.py to evaluate open tenders against all businesses, persist TenderMatch records, draft PURSUE matches, run submission dry-runs, and mark bids approved for submission readiness.",
        "Added app/api/adk.py with /adk/agents, /adk/matches, /adk/workflows/evaluate-tenders, /adk/workflows/draft-bids, /adk/workflows/submission-dry-run/{bid_id}, and /adk/approvals/{bid_id}/approve-submission.",
        "Pinned google-adk==1.31.1 in backend requirements.",
    ],
)

add_heading(doc, "Priority 1: Business-Scoped AI Decisions", 2)
add_bullets(
    doc,
    [
        "Added /businesses CRUD routes backed by the existing Customer table as the current business model.",
        "Added POST /businesses/{business_id}/analyse/{tender_id} and POST /businesses/{business_id}/generate-bid/{tender_id}.",
        "Changed legacy /ai/analyse/{tender_id} and /ai/generate-bid/{tender_id} to require explicit customer_id.",
        "Removed first-customer fallback from analysis/generation resolution and bid serialization.",
        "Added customer_id to Bid and TenderMatch records so generated artifacts and decisions are tied to the correct business.",
    ],
)

add_heading(doc, "Priority 3: Rule-Based Eligibility Before AI", 2)
add_bullets(
    doc,
    [
        "Extended deterministic qualification to hard-skip CPV mismatch, unsupported region, required certificate gaps, contract value above maximum, unsupported tender language, and deadlines less than seven days away.",
        "Missing language and deadline now reduce confidence and add missing_requirements without forcing SKIP.",
        "AI analysis still receives the deterministic pre-check and cannot override stricter rule-based recommendations.",
        "Qualification output keeps eligible, fit_score, confidence, recommendation, missing_requirements, qualification_gaps, and evidence.",
    ],
)

add_heading(doc, "Priority 5: Protected Bid Generation", 2)
add_bullets(
    doc,
    [
        "Bid generation now reruns deterministic qualification immediately before Claude bid drafting.",
        "If recommendation is SKIP, generation returns HTTP 409 unless an override_reason is supplied.",
        "Manual override stores override_used and override_reason in Bid.kalkulation.",
        "Each bid stores the exact qualification_snapshot, recommendation, missing_requirements, and qualification_gaps used at generation time.",
        "ADK auto-drafting remains strict and never passes overrides; it drafts only PURSUE matches.",
    ],
)

add_heading(doc, "API Reference", 1)
add_table(
    doc,
    ["Endpoint", "Purpose", "Notes"],
    [
        ["GET /businesses", "List businesses.", "Backed by existing customer rows."],
        ["POST /businesses", "Create business.", "Uses current profile fields."],
        ["GET /businesses/{id}", "Get business.", "Returns business profile."],
        ["PUT /businesses/{id}", "Update business.", "Used by profile UI."],
        ["POST /businesses/{id}/analyse\n/{tender_id}", "Analyze tender for one business.", "Preferred safe path."],
        ["POST /businesses/{id}/generate-bid\n/{tender_id}", "Generate protected bid draft.", "Accepts override_reason body."],
        ["GET /adk/matches", "List ranked client-tender matches.", "Sorted by fit/confidence."],
        ["POST /adk/workflows\n/evaluate-tenders", "Evaluate open tenders against all businesses.", "Creates/updates TenderMatch."],
        ["POST /adk/workflows\n/draft-bids", "Draft high-confidence PURSUE matches.", "No overrides."],
        ["POST /adk/workflows\n/submission-dry-run/{bid_id}", "Run safe submission dry-run.", "No final submit."],
        ["POST /adk/approvals/{bid_id}\n/approve-submission", "Mark bid approved for readiness.", "Still would_submit=false."],
    ],
    widths=[2.35, 2.4, 1.85],
)

add_heading(doc, "Request and Response Shapes", 1)
doc.add_paragraph("Protected bid generation accepts an optional JSON body:")
add_code(doc, '{\n  "override_reason": "Strategic exception approved by human reviewer."\n}')
doc.add_paragraph("Generated bid responses and bid detail payloads now include:")
add_code(
    doc,
    '"recommendation": "PURSUE | CONSIDER | SKIP",\n"qualification": { "...": "snapshot used at generation time" },\n"override_used": true,\n"override_reason": "..."',
)

add_heading(doc, "Frontend Updates", 1)
add_bullets(
    doc,
    [
        "Added a Matches page for client-tender match review and ADK workflow actions.",
        "Tender detail now loads businesses, requires a selected business, and calls /businesses/{id}/analyse or /businesses/{id}/generate-bid.",
        "Tender detail shows red warnings for SKIP, amber warnings for CONSIDER or incomplete qualification, and lists missing requirements and gaps.",
        "For SKIP tenders, Generate Bid is disabled until an override reason is entered.",
        "Bid detail displays recommendation, override status, override reason, and the stored qualification snapshot.",
        "Profile page now uses /businesses instead of /customers.",
    ],
)

add_heading(doc, "Database and Storage", 1)
add_table(
    doc,
    ["Object", "Change"],
    [
        ["Bid", "Added customer_id and stores safety metadata inside kalkulation JSON."],
        ["TenderMatch", "New table for business-specific fit_score, confidence, recommendation, qualification, and status."],
        ["Digest", "Digest now includes client-specific ADK match data."],
        ["SubmissionJob", "Dry-run logs include approval gate information and still never submit."],
    ],
    widths=[1.5, 5.0],
)
doc.add_paragraph("No additional migration was required for Priority 5 because bid safety metadata is stored in the existing Bid.kalkulation JSON field.")

add_heading(doc, "Verification Results", 1)
add_checklist(
    doc,
    [
        ["Backend tests", r"python -m pytest backend\tests", "15 passed"],
        ["Backend compile", r"python -m compileall backend\app backend\migrations", "Passed"],
        ["Frontend lint", "npm run lint", "Passed"],
        ["Frontend build", "npm run build", "Passed"],
    ],
)

add_heading(doc, "Operational Workflows", 1)
add_heading(doc, "Manual Safe Bid Workflow", 2)
add_bullets(
    doc,
    [
        "Open a tender in the dashboard.",
        "Select the intended business from the Business dropdown.",
        "Click Analyse and review the recommendation, missing requirements, and qualification gaps.",
        "If recommendation is PURSUE or CONSIDER, generate the draft normally.",
        "If recommendation is SKIP, enter an override reason before generation; the reason is stored on the bid.",
        "Review the generated bid, run dry-run if needed, and only mark approved when a human reviewer accepts it.",
    ],
)

add_heading(doc, "ADK Batch Workflow", 2)
add_bullets(
    doc,
    [
        "Run /adk/workflows/evaluate-tenders to score every open tender against every business.",
        "Review /adk/matches for ranked matches and status.",
        "Run /adk/workflows/draft-bids to generate drafts only for PURSUE matches above the configured threshold.",
        "Run dry-run submission checks per bid and use approval only as a readiness marker.",
    ],
)

add_heading(doc, "Troubleshooting", 1)
add_table(
    doc,
    ["Symptom", "Likely Cause", "Fix"],
    [
        ["409 when generating bid", "Qualification recommendation is SKIP and no override reason was sent.", "Analyze the tender, review gaps, then provide override_reason only if a human approves the exception."],
        ["Generate Bid disabled in UI", "Selected tender is SKIP and override reason is empty, or no business is selected.", "Select a business and enter an override reason for SKIP tenders."],
        ["ADK does not draft a match", "Match is CONSIDER/SKIP, below threshold, already drafted, or missing tender/business record.", "Check /adk/matches status and ADK_AUTO_DRAFT_MIN_SCORE."],
        ["Analysis points to wrong business", "Legacy endpoint used without explicit customer_id or stale UI state.", "Use /businesses/{id}/analyse/{tender_id}; refresh tender detail and confirm selected Business dropdown."],
        ["Bid has no qualification snapshot", "Bid was generated before Priority 5 was implemented.", "Regenerate via protected business route if a snapshot is required."],
        ["PDF shows AutoBid instead of business", "Old bid has no customer_id.", "Regenerate after Priority 1 or backfill customer_id manually."],
        ["Missing language or deadline warnings", "Tender parsed_data/deadline lacks those fields.", "Improve tender parser under Priority 4; warnings are expected until data quality improves."],
        ["Frontend NetworkError", "Backend is down, API URL is wrong, or CORS/env config is stale.", "Verify /health, runtime API base URL, and CORS_ORIGINS."],
        ["No module named google.adk", "Backend dependencies not installed/rebuilt.", "Install backend requirements or rebuild the Docker image."],
        ["Playwright dry-run fails", "Browser dependencies are not installed or target portal blocks automation.", "Install Playwright browsers in runtime image and inspect submission logs."],
    ],
    widths=[1.6, 2.45, 2.45],
)

add_heading(doc, "Release Checklist", 1)
add_bullets(
    doc,
    [
        "Back up Postgres before applying migrations.",
        "Install updated backend requirements, including google-adk==1.31.1.",
        "Apply Alembic migrations through c20260427_add_adk_workflow.",
        "Rebuild backend, worker, beat, and frontend images.",
        "Verify /health, /businesses, /adk/matches, tender analysis, protected generation, bid downloads, and dry-run submission.",
        "Confirm production secrets are rotated and not committed.",
    ],
)

add_heading(doc, "Known Limits and Next Priorities", 1)
add_bullets(
    doc,
    [
        "Priority 2 is still needed for richer business profile fields such as team capacity, licenses, languages, and exclusions.",
        "Priority 4 is still needed for stronger tender parsing: description, award criteria, language, submission requirements, and required certificates.",
        "Priority 6 and beyond are still needed for database-backed master management, provisioning, monitoring, and tenant isolation.",
        "Priority 10 is still needed for full audit tables, user attribution, and override audit trails.",
    ],
)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(OUT)
