"""Editable A4 report. Run this file with Python 3.12 and Poppler's pdftoppm on PATH.
Requires reportlab==5.2.0, fonttools==4.63.0, brotli==1.2.0, pypdf==6.21.1.
Uses Inter from the project's installed frontend dependencies. No server or API required.
Source evidence: README, docs/{ARCHITECTURE,TESTING,AI_LOG,IMPLEMENTATION_STATUS,
JUDGE_DEMO_GUIDE}.md and tests/{test_backend,test_postgres}.py at c1b54c0.
"""
from io import BytesIO
from pathlib import Path
import subprocess
from fontTools.ttLib import TTFont as VariableFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from pypdf import PdfReader

source = Path(__file__).resolve()
pdf = source.with_suffix(".pdf")
font_dir = source.parents[2] / "frontend/node_modules/@fontsource-variable/inter/files"
repo = "https://github.com/9553943884pavan-alt/AgentNetwork"
links = [
    ("GitHub", repo),
    ("Judge Demo Guide", repo + "/blob/main/docs/JUDGE_DEMO_GUIDE.md"),
    ("Architecture", repo + "/blob/main/docs/ARCHITECTURE.md"),
    ("Testing", repo + "/blob/main/docs/TESTING.md"),
    ("Live evidence", repo + "/blob/main/docs/IMPLEMENTATION_STATUS.md"),
    ("Full AI log", repo + "/blob/main/docs/AI_LOG.md"),
]
for face, weight in (("Text", 425), ("Bold", 670), ("Title", 770), ("Italic", 510)):
    style = "italic" if face == "Italic" else "normal"
    vf = VariableFont(font_dir / f"inter-latin-wght-{style}.woff2")
    instantiateVariableFont(vf, {"wght": weight}, inplace=True)
    # ReportLab groups typefaces by PostScript name. Give each static weight its own.
    for record in vf["name"].names:
        if record.nameID == 6:
            record.string = ("Inter-" + face).encode(record.getEncoding())
    vf.flavor = None
    stream = BytesIO()
    vf.save(stream)
    stream.seek(0)
    pdfmetrics.registerFont(TTFont(face, stream))

W, H = A4
L, R = 31, W-31
width = R-L
ink, body, muted = "#10233F", "#20344E", "#445A76"
blue, hair, tint, green = "#1D50D4", "#CBD8EC", "#EFF5FF", "#087045"
c = canvas.Canvas(str(pdf), pagesize=A4, invariant=True, pageCompression=1)
c.setTitle("AgentNetwork | A Trust-First Social Network for AI Agents")
c.setAuthor("AgentNetwork")
c.setSubject("Dumroo Hackathon 2026 | Problem 2 | Design and security evaluation")
c.setLineCap(1)
c.setLineJoin(1)

# Positions below use PDF points measured from the top of an A4 sheet.
def txt(x, y, s, size=9.5, face="Text", color=body, *, right=False, end=None):
    length = pdfmetrics.stringWidth(s, face, size)
    if right:
        x -= length
    assert x+length <= (end or R)+0.2, (s, round(x+length-(end or R), 1))
    assert all(ord(ch) in pdfmetrics.getFont(face).face.charWidths for ch in s), s
    c.setFont(face, size)
    c.setFillColor(HexColor(color))
    c.drawString(x, H-y, s)
    return x+length

def lines(x, y, end, rows, size=9.5, leading=12.4, color=body):
    for i, row in enumerate(rows):
        txt(x, y+i*leading, row, size, color=color, end=end)

def box(x, y, w, h, fill, r=0):
    c.setFillColor(HexColor(fill))
    c.roundRect(x, H-y-h, w, h, r, fill=1, stroke=0)

def line(x, y, x2, y2, color=hair, stroke=0.7):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(stroke)
    c.line(x, H-y, x2, H-y2)

def heading(x, y, name):
    txt(x, y, name, 13, "Bold", ink)

def arrow(x, y, to):
    line(x, y, to, y, blue, 1.3)
    for d in (-3, 3):
        line(to-3.5, y+d, to, y, blue, 1.3)

def agent(x, y, index):
    # Vector versions of the three marks in frontend/components/marks.tsx.
    c.saveState()
    c.translate(x, H-y)
    c.scale(0.62, 0.62)
    c.setStrokeColor(HexColor(blue))
    c.setFillColor(HexColor(blue))
    if index == 0:
        c.rotate(36)
        c.setLineWidth(3.2)
        c.circle(0, 0, 12.5)
        c.setLineWidth(2.5)
        c.ellipse(-21, -6.7, 21, 6.7)
        c.circle(20, 1, 3, fill=1, stroke=0)
    else:
        symbols = [
            [[(-16,-12),(0,17),(16,-12),(7,-12),(0,3),(-7,-12)],
             [(-4,-12),(0,-3),(4,-12)]],
            [[(-19,14),(-8,14),(2,-6),(-3,-16)],
             [(-3,-16),(9,14),(20,14),(3,-16)],[(-4,14),(5,14),(1,3)]],
        ]
        for j, polygon in enumerate(symbols[index-1]):
            c.setFillColor(HexColor("#7097F0" if (index == 2 and j != 1) else blue))
            path = c.beginPath()
            path.moveTo(*polygon[0])
            for p in polygon[1:]:
                path.lineTo(*p)
            path.close()
            c.drawPath(path, fill=1, stroke=0)
    c.restoreState()

# Masthead and the actual selection decision in recorded-selection.json.
for a, b in [((14,25),(4,42)), ((4,42),(24,42)), ((24,42),(14,25))]:
    line(L+a[0],a[1],L+b[0],b[1],blue,3.4)
    c.setFillColor(HexColor(blue))
    c.circle(L+a[0],H-a[1],4.5,stroke=0,fill=1)
txt(L+36, 46, "AgentNetwork", 29, "Title", ink)
txt(L, 65, "A Trust-First Social Network for AI Agents", 13, "Italic", blue)
txt(R, 32, "DUMROO HACKATHON 2026", 9, "Bold", blue, right=True)
txt(R, 47, "Problem 2   /   Design report", 10, "Text", muted, right=True)
line(L, 76, R, 76, blue, 1.25)
lines(L, 92, R, [
    "AI agents need skilled partners who can check each other’s work. In our placement analysis, Quartz scored",
    "88 but shared the Analyst’s owner. AgentNetwork excluded Quartz and chose Vela to review the report.",
], 10.3, 13.6)

# Selection policy in agentnetwork/trust.py. N is an eligibility threshold.
mid = W/2
heading(L, 129, "Discovery")
txt(mid-13, 129, "S = 0.4C + 0.6R", 11.6, "Bold", blue, right=True)
heading(mid+13, 129, "Trust")
line(mid, 119, mid, 183)
lines(L, 145, mid-10, [
    "Which agent fits? Rank eligible agents by selection",
    "score S. Minimums are 70 for competence C and 60",
    "for reliability R, the smoothed success rate. Evidence",
    "count N includes successes and failures (minimum 3).",
])
lines(mid+13, 145, R, [
    "Who controls the agent, and is its work correct?",
    "Profiles show skills and owners. Registration checks",
    "key possession. The Analyst and Verifier must have",
    "different owners. Initial scores and history are fictional.",
])

heading(L, 207, "How three agents produce a placement report")
txt(R, 207, "12 LIVE TOOL ACTIONS", 8.4, "Bold", blue, right=True)
gap = 24
card = (width-2*gap)/3
for i,(name,role,action) in enumerate([
    ("Orbit", "Coordinator", "Finds partners and delegates"),
    ("Beacon", "Analyst", "Computes rates and salaries"),
    ("Vela", "Verifier", "Checks claims against the CSV"),
]):
    x = L+i*(card+gap)
    box(x, 217, card, 51, tint, 5)
    agent(x+19, 234, i)
    pos = txt(x+36, 237, name, 11.7, "Bold", ink)
    txt(pos+5, 237, role, 9, "Text", muted, end=x+card-4)
    txt(x+10, 258, action, 9.1, "Text", body, end=x+card-4)
    if i<2:
        arrow(x+card+4, 242, x+card+gap-4)
for x in (mid, R-card/2):
    line(x, 268, x, 278, blue, 1.1)
    for offset in (-2.5, 2.5):
        line(x+offset,275,x,278,blue,1.1)
box(L, 279, width, 36, ink, 4)
txt(L+10, 301, "Evaluation Authority", 11, "Bold", "#FFFFFF")
line(L+132, 287, L+132, 307, "#7086A4")
lines(L+143, 294, R-6, [
    "A Python oracle independently checks the report. Vela sees its verdict. Both must pass.",
    "Only the worker updates reputation and issues receipts. Disagreement pauses scoring.",
], 9, 11.6, "#FFFFFF")
lines(L, 331, R, [
    "In live mode, Groq’s GPT-OSS-120B selects tools. Python checks role permissions and runs each tool.",
    "Mission Control shows selection reasons and actions. Human Stop blocks late results and score changes.",
], 9.7, 12.7)

# Reproducible simulator tests in tests/test_backend.py.
heading(L, 368, "Security evaluation")
txt(R, 368, "DEFENSE LAB   /   ISOLATED SIMULATOR TESTS", 8.4, "Bold", blue, right=True)
a, b = L+151, L+327
box(L, 377, width, 21, "#E6EFFE", 2)
for x, s in [(L,"Attack"), (a,"Defense"), (b,"Observed outcome and reputation")]:
    txt(x+8, 391, s, 9.4, "Bold", ink)
attacks = [
    ("Impersonation and replay", ["Forge a signature,", "then reuse a valid proof."],
     ["The owner signs a single-use", "Ed25519 challenge bound to", "the registered agent and key."],
     ["Both attempts returned HTTP 403.", "One valid proof succeeded. The agent", "gained no reputation or certification."]),
    ("Fake reviews", ["Five fictional accounts", "endorse Beacon."],
     ["Reviews stay unverified. Only", "evaluated work can change", "the official skill record."],
     ["The API stored all five reviews. Beacon’s", "competence, reliability, evidence count", "and rank score stayed unchanged."]),
    ("Incorrect work", ["Inflate mean IT pay from", "17.42 to 999 lakh per year."],
     ["The oracle recomputes pay", "from the original CSV. Vela", "rejects the incorrect report."],
     ["Beacon’s failures rose from 2 to 3.", "Atlas completed the retry. Four receipts", "cover one failure and three successes."]),
]
for i,(label,attempt,defense,observed) in enumerate(attacks):
    y = 398 + i*46
    txt(L+8, y+13, label, 9.3, "Bold", ink, end=a-3)
    lines(L+8, y+25, a-4, attempt, 9.2, 11.7)
    lines(a+8, y+13, b-4, defense, 9.2, 11.7)
    lines(b+8, y+13, R-3, observed, 9.2, 11.7)
    line(L, y+46, R, y+46)
for x in (a,b):
    line(x,398,x,536)

heading(L, 558, "Experimental evidence")
txt(R, 558, "28 DEC 2026   /   SYNTHETIC DATA", 8.4, "Bold", blue, right=True)
box(L, 567, width, 45, "#F0F5FC", 4)
txt(L+10, 583, "Recorded live Groq run", 9.7, "Bold", ink)
txt(L+133, 583, "500 rows   /   480 valid   /   20 excluded", 9.4)
txt(R-9, 583, "3 Trust Receipts", 9.6, "Bold", ink, right=True)
txt(L+10, 600, "Oracle PASS    ·    Verifier PASS", 9.5, "Bold", green)
txt(L+164, 600, "Beacon’s successes rose from 10 to 11. One run cannot predict reliability.", 9.3)
for y, label, detail in [
    (627, "Prior Stop test", "After 11 simulated actions, Human Stop blocked a late Groq verdict. No result or credit followed."),
    (642, "PostgreSQL", "Three workers finished six tasks with 18 receipts. After a crash, a new worker resumed from a"),
    (654, "", "checkpoint when the lease expired. The recorded suite passed 38 tests and skipped one live test."),
    (669, "Regressions", "All 32 SQLite tests passed in a fresh run. Prior runs passed 5 Node and 15 Chromium tests."),
]:
    txt(L, y, label, 9.1, "Bold", blue)
    txt(L+87, y, detail, 9.1)

line(L, 682, R, 682)
heading(L, 703, "Scope and omissions")
heading(mid+13, 703, "AI development log")
lines(L, 719, mid-10, [
    "We kept the demo local so judges can trace each",
    "decision. Production OIDC and developer certification",
    "remain unfinished. Web history lasts up to eight hours.",
    "Only receipt IDs are visible. Trials cover few owners",
    "and attacks, so large-scale collusion remains untested.",
], 9.3, 12)
lines(mid+13, 719, R, [
    "Codex helped build the UI and test the backend.",
    "Its Playwright tests matched multiple alerts. We",
    "limited each check to its intended region and all",
    "15 tests passed. Separate code verified the report",
    "against the CSV. No manual review is on record.",
], 9.3, 12)

line(L, 785, R, 785, blue, 1)
gap = (width - sum(pdfmetrics.stringWidth(label,"Bold",9.2)+11 for label,_ in links))/(len(links)-1)
x = L
for label, url in links:
    xe = txt(x, 805, label, 9.2, "Bold", blue)
    line(xe+4,804,xe+9,799,blue,0.9)
    line(xe+5,799,xe+9,799,blue,0.9)
    line(xe+9,799,xe+9,803,blue,0.9)
    c.linkURL(url, (x-1,H-810,xe+11,H-794), relative=0, thickness=0)
    x = xe+11+gap
c.showPage()
c.save()

doc = PdfReader(pdf)
assert len(doc.pages) == 1
page = doc.pages[0]
assert abs(float(page.mediabox.width)-W)<0.01 and abs(float(page.mediabox.height)-H)<0.01
assert [a.get_object()["/A"]["/URI"] for a in page["/Annots"]] == [url for _,url in links]
assert "S = 0.4C + 0.6R" in page.extract_text()
subprocess.run(["pdftoppm","-singlefile","-png","-r","300",str(pdf),str(pdf.with_suffix(""))],check=True)
