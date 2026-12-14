#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["reportlab==5.1.0"]
# ///
"""Generate the CV PDF in the same visual language as knez.dev
(coretech Fold, bordeaux tone on tone, Urbanist).

    uv run tools/make-cv.py                       # the main CV, build/cv/main.pdf
    uv run tools/make-cv.py --variant ai          # a variant, build/cv/ai.pdf
    uv run tools/make-cv.py --upload https://jobs.example
    uv run tools/make-cv.py --variant ai --upload https://jobs.example
    uv run tools/make-cv.py --list

No CV is published: build/ is ignored and the site carries no PDF. The site is
the only public source of these facts, so every fact in every CV must be on
knez.dev or in llms.txt — that is what jobs-scanner checks it against on upload.
A variant only reorders, re-frames and expands what the site already says.

uv reads the dependencies above and builds a throwaway environment for them,
so nothing is installed on the host. reportlab is pinned because the page is
laid out by hand and a renderer change would move it.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

# ───────────────────────── variants ─────────────────────────
# Recipes over the same facts. Keys (all optional):
#   name, focus       how jobs-scanner lists it and matches it to jobs (focus: words in job titles/stacks)
#   tagline, profile  the line under the name and the Profile paragraph
#   skills_first      skill groups to put first
#   order             own work and projects to put first, by name
#   more              text appended to an entry's description, by name
#   tech              an entry's tech line replaced, by name
#   brief             employers shown without their description (room for the rest)
# Facts must come from the site; see the module docstring. The recipes live in
# tools/cv-variants.json, which is not committed.
VARIANTS_FILE = Path(__file__).resolve().parent / "cv-variants.json"
# Kept out of git (this repo is public): see cv-variants.example.json for the format.
VARIANTS = json.loads(VARIANTS_FILE.read_text()) if VARIANTS_FILE.exists() else {}

ap = argparse.ArgumentParser(description="Generate the CV PDF.")
ap.add_argument("--variant", choices=sorted(VARIANTS) or None, help="build a variant instead of the main CV")
ap.add_argument("--upload", metavar="URL", help="add the built CV to jobs-scanner at this URL")
ap.add_argument("--list", action="store_true", help="list the variants and exit")
ARGS = ap.parse_args()
if ARGS.list:
    for key, v in VARIANTS.items():
        print(f"{key:8} {v['name']:12} focus: {', '.join(v['focus'])}")
    sys.exit(0)
V = VARIANTS.get(ARGS.variant, {})


def ordered(items, key=lambda item: item[0]):
    """Items named in the variant's order first (in that order), the rest as they were."""
    first = V.get("order", [])
    rank = {n: i for i, n in enumerate(first)}
    return sorted(items, key=lambda item: rank.get(key(item), len(first)))


def more(name, desc):
    extra = V.get("more", {}).get(name)
    return f"{desc} {extra}" if extra else desc


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "build" / "cv" / f"{ARGS.variant or 'main'}.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

for name, file in [
    ("Disp", "Urbanist-800.ttf"), ("DispSemi", "Urbanist-700.ttf"),
    ("Sans", "Urbanist-400.ttf"), ("SansMed", "Urbanist-500.ttf"),
    ("SansBold", "Urbanist-700.ttf"),
    ("Mono", "JetBrainsMono-400.ttf"), ("MonoMed", "JetBrainsMono-500.ttf"),
]:
    pdfmetrics.registerFont(TTFont(name, str(HERE / "fonts" / file)))

# coretech Fold, bordeaux tone on tone: the site's light theme.
# Main column is ink on white; the sidebar is oxblood, the darkest brand colour.
INK   = HexColor("#1A0B10")
INK2  = HexColor("#4F4145")
INK3  = HexColor("#8A7A7E")
ACC   = HexColor("#8E1F2F")
LINE  = HexColor("#EADADC")
BAND  = HexColor("#2B0811")
BORDEAUX = HexColor("#8E1F2F")
WHITE = HexColor("#FFFFFF")
S_INK  = HexColor("#FFFFFF")   # sidebar text on oxblood
S_INK2 = HexColor("#FBE7EA")
S_INK3 = HexColor("#D9A7B1")
OXBLOOD, WINE = HexColor("#2B0811"), HexColor("#62111F")


def fold(x, y, size):
    """The Fold mark, bordeaux and wine, with its lower-left corner at (x, y)."""
    k = size / 200.0
    def poly(pts, colour):
        c.setFillColor(colour)
        p = c.beginPath()
        (x0, y0), rest = pts[0], pts[1:]
        p.moveTo(x + x0 * k, y + (200 - y0) * k)
        for px, py in rest:
            p.lineTo(x + px * k, y + (200 - py) * k)
        p.close()
        c.drawPath(p, stroke=0, fill=1)
    poly([(24, 24), (64, 64), (64, 136), (24, 176)], WINE)
    poly([(24, 24), (176, 24), (160, 64), (64, 64)], BORDEAUX)
    poly([(24, 176), (64, 136), (160, 136), (176, 176)], BORDEAUX)

W, H = A4
SIDE_W = 188.0
M = 30.0                      # sidebar inner margin
CX = SIDE_W + 32              # main column x
CW = W - CX - 38              # main column width
TOP = H - 46
BOTTOM = 44

MULTIPAGE = False
TAGLINE = V.get("tagline", "Full-Stack Software Engineer")
c = rl_canvas.Canvas(str(OUT), pagesize=A4)
c.setTitle("Domagoj Knez — " + TAGLINE)
c.setAuthor("Domagoj Knez")
c.setSubject("Curriculum vitae")
c.setKeywords("full-stack engineer, Python, Django, TypeScript, React, AWS, Zagreb")


GLUE = "\u2060"   # stands in for a space that must not break: inside a tech item
                  # ("Azure OpenAI") and before its " ·" separator


def wrap(text, font, size, width):
    if " \u00b7 " in text:
        items = [i.replace(" ", GLUE) for i in text.split(" \u00b7 ")]
        text = (GLUE + "\u00b7 ").join(items)
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return [ln.replace(GLUE, " ") for ln in lines]


def band(page_first=True):
    c.setFillColor(BAND)
    c.rect(0, 0, SIDE_W, H, stroke=0, fill=1)


def para(x, y, text, font, size, colour, width, leading, space_after=0):
    c.setFont(font, size)
    c.setFillColor(colour)
    for ln in wrap(text, font, size, width):
        c.drawString(x, y, ln)
        y -= leading
    return y - space_after


def label(x, y, text, width=None, colour=None):
    up = text.upper()
    t = c.beginText(x, y)
    t.setFont("MonoMed", 6.6)
    t.setFillColor(colour or ACC)
    t.setCharSpace(1.5)
    t.textOut(up)
    t.setCharSpace(0)
    c.drawText(t)
    if width:
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        tw = pdfmetrics.stringWidth(up, "MonoMed", 6.6) + 1.5 * len(up) + 10
        c.line(x + tw, y + 2.2, x + width, y + 2.2)
    return y - 12


# ───────────────────────── page 1: sidebar ─────────────────────────
band()
sx, sw = M, SIDE_W - 2 * M
y = TOP

photo = ROOT / "assets" / "portrait.jpg"
if photo.exists():
    ps = 78.0
    c.saveState()
    p = c.beginPath()
    p.roundRect(sx, y - ps, ps, ps, 10)
    c.clipPath(p, stroke=0)
    img = ImageReader(str(photo))
    iw, ih = img.getSize()
    s = max(ps / iw, ps / ih)
    dw, dh = iw * s, ih * s
    c.drawImage(img, sx - (dw - ps) / 2, y - ps - (dh - ps) * 0.82, dw, dh, mask=None)
    c.restoreState()
    y -= ps + 28

c.setFont("Disp", 23)
c.setFillColor(S_INK)
c.drawString(sx, y, "Domagoj")
y -= 24
c.drawString(sx, y, "Knez")
y -= 17
c.setFont("SansMed", 9)
c.setFillColor(S_INK3)
c.drawString(sx, y, TAGLINE)
y -= 26

y = label(sx, y, "Contact", colour=S_INK3)
c.setFont("Mono", 7.1)
for line in ["domagoj@knez.dev", "+385 98 191 7958", "Zagreb, Croatia",
             "knez.dev", "linkedin.com/in/dknez", "github.com/domknez"]:
    c.setFillColor(S_INK2)
    c.drawString(sx, y, line)
    y -= 11.4
y -= 12

y = label(sx, y, "Skills", colour=S_INK3)
SKILLS = [
    ("Backend", "Python, Django, DRF, FastAPI, SQLAlchemy, Node.js, Nest.js, Hono, Java, Spring Boot"),
    ("AI", "LLM agents, pydantic-ai, MCP servers, RAG, pgvector, evals"),
    ("Frontend", "TypeScript, React, Next.js, RTK Query, D3.js"),
    ("Data", "PostgreSQL, MySQL, OracleDB, Redis, Apache Solr"),
    ("Cloud & infra", "AWS, Azure, GCP, Cloudflare, Docker, Kubernetes, Terraform, Ansible"),
    ("Also", "REST, gRPC, SOAP, microservices, SAP Hybris, Camunda BPM"),
]
_first = V.get("skills_first", [])
SKILLS.sort(key=lambda s: _first.index(s[0]) if s[0] in _first else len(_first))
for head, items in SKILLS:
    c.setFont("SansBold", 7.6)
    c.setFillColor(S_INK)
    c.drawString(sx, y, head)
    y -= 10.2
    y = para(sx, y, items, "Sans", 7.4, S_INK2, sw, 9.6, 8)
y -= 4

y = label(sx, y, "Education", colour=S_INK3)
for deg, place, when in [
    ("MSc, Information and Communication Technology", "FER, University of Zagreb", "2012"),
    ("BSc, Computing", "FER, University of Zagreb", "2010"),
]:
    y = para(sx, y, deg, "SansBold", 7.6, S_INK, sw, 9.6)
    y = para(sx, y, place + " · " + when, "Sans", 7.2, S_INK3, sw, 9.4, 8)
y -= 4

y = label(sx, y, "Certifications", colour=S_INK3)
for cert in [
    "SAP Certified Development Professional — SAP Hybris Commerce 6.2 Developer, 2018",
    "SAP Certified Product Support Specialist — SAP Hybris Commerce 6.0, 2018",
]:
    y = para(sx, y, cert, "Sans", 7.2, S_INK2, sw, 9.4, 8)
y -= 4

y = label(sx, y, "Languages", colour=S_INK3)
for lang, level in [("Croatian", "Native"), ("English", "Full professional"), ("German", "Limited working")]:
    c.setFont("SansBold", 7.4)
    c.setFillColor(S_INK)
    c.drawString(sx, y, lang)
    c.setFont("Sans", 7.2)
    c.setFillColor(S_INK3)
    c.drawRightString(sx + sw, y, level)
    y -= 11



# brand at the foot of the sidebar, one line, below the last list
FOOT_Y, MARK = 24, 22
last_baseline = y + 11
clearance = (last_baseline - 3) - (FOOT_Y + MARK)
assert clearance >= 10, "sidebar runs into the coretech footer (%.1f pt)" % clearance
fold(sx - 3, FOOT_Y, MARK)
c.setFont("SansBold", 9)
c.setFillColor(S_INK)
c.drawString(sx + 23, FOOT_Y + 8, "coretech")
c.setFont("Sans", 7)
c.setFillColor(S_INK3)
c.drawString(sx + 23 + pdfmetrics.stringWidth("coretech", "SansBold", 9) + 6, FOOT_Y + 8, "coretech.hr")

# ───────────────────────── page flow ─────────────────────────
def sidebar_continued():
    band()
    c.setFont("Disp", 15)
    c.setFillColor(S_INK)
    c.drawString(M, TOP - 4, "Domagoj")
    c.drawString(M, TOP - 20, "Knez")
    c.setFont("Mono", 6.9)
    c.setFillColor(S_INK3)
    c.drawString(M, TOP - 40, "domagoj@knez.dev")
    c.drawString(M, TOP - 51, "knez.dev")


def new_page():
    global MULTIPAGE
    MULTIPAGE = True
    c.setFont("Mono", 6.6)
    c.setFillColor(INK3)
    c.drawString(M, BOTTOM, "Page %d" % c.getPageNumber())
    c.showPage()
    sidebar_continued()
    return label(CX, TOP, "Experience — continued", CW)


def block_height(lines_specs):
    return sum(n * lead for n, lead in lines_specs)

# ───────────────────────── page 1: main column ─────────────────────────
y = TOP
y = label(CX, y, "Profile", CW)
PROFILE = V.get("profile",
         "Full-stack engineer, thirteen years across telecom, payments, insurance, SaaS and industrial AI. "
         "Python and Django on one side, TypeScript and React on the other. Now lead engineer and product "
         "owner on an industrial AI platform.")
y = para(CX, y, PROFILE,
         "Sans", 8.1, INK2, CW, 10.8, 10)


def company(y, name, role, dates, blurb=None):
    if name in V.get("brief", []):
        blurb = None
    # name + role + blurb + the tech line that follows the block
    need = 23 + (len(wrap(blurb, "Sans", 7.9, CW)) * 10.4 if blurb else 0) + 18
    if y - need < BOTTOM:
        y = new_page()
    c.setFont("DispSemi", 11.5)
    c.setFillColor(INK)
    c.drawString(CX, y, name)
    c.setFont("Mono", 7)
    c.setFillColor(INK3)
    c.drawRightString(CX + CW, y + 0.6, dates)
    y -= 10.4
    c.setFont("SansMed", 8.0)
    c.setFillColor(ACC)
    c.drawString(CX, y, role)
    y -= 10.4
    if blurb:
        y = para(CX, y, blurb, "Sans", 7.9, INK2, CW, 10.4, 2)
    return y


def project(y, name, role, desc, tech):
    need = 11 + len(wrap(desc, "Sans", 7.9, CW - 11)) * 10.1 + len(wrap(tech, "Mono", 6.6, CW - 11)) * 8.6 + 10
    if y - need < BOTTOM:
        y = new_page()
    c.setFillColor(ACC)
    c.rect(CX + 1.5, y + 2.2, 3, 3, stroke=0, fill=1)
    c.setFont("SansBold", 8.6)
    c.setFillColor(INK)
    c.drawString(CX + 11, y, name)
    off = pdfmetrics.stringWidth(name, "SansBold", 8.6) + 17
    if role:
        c.setFont("Mono", 6.8)
        c.setFillColor(INK3)
        c.drawString(CX + off, y + 0.4, role)
    y -= 10.2
    y = para(CX + 11, y, desc, "Sans", 7.9, INK2, CW - 11, 9.9, 1)
    y = para(CX + 11, y, tech, "Mono", 6.6, INK3, CW - 11, 8.4, 4)
    return y


def oss(y, name, desc, tech):
    """Bullet, bold name, then the description continuing on the same line."""
    name_w = pdfmetrics.stringWidth(name + " \u2014 ", "SansBold", 8.4)
    first_w = CW - 11 - name_w
    words, lines, cur, width = desc.split(), [], "", first_w
    for w in words:
        trial = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(trial, "Sans", 7.9) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur, width = w, CW - 11
    if cur:
        lines.append(cur)

    need = len(lines) * 9.9 + len(wrap(tech, "Mono", 6.6, CW - 11)) * 8.4 + 10
    if y - need < BOTTOM:
        y = new_page()

    c.setFillColor(ACC)
    c.rect(CX + 1.5, y + 2.2, 3, 3, stroke=0, fill=1)
    c.setFont("SansBold", 8.4)
    c.setFillColor(INK)
    c.drawString(CX + 11, y, name + " \u2014 ")
    c.setFont("Sans", 7.9)
    c.setFillColor(INK2)
    c.drawString(CX + 11 + name_w, y, lines[0])
    y -= 9.9
    for ln in lines[1:]:
        c.drawString(CX + 11, y, ln)
        y -= 9.9
    return para(CX + 11, y, tech, "Mono", 6.6, INK3, CW - 11, 8.4, 6)

y = label(CX, y, "Own work", CW)
OWN = [
    ("Papinian",
        "co-owner, product and engineering. AI legal counsel for Croatian and EU law, answering with citations "
        "to legislation and case law. Ingestion and data jobs, the consolidation engine and its review queue.",
        "Python \u00b7 FastAPI \u00b7 PostgreSQL \u00b7 LangGraph \u00b7 Kubernetes \u00b7 papinian.ai"),
    ("dust",
        "music player for Deezer and a Navidrome library.",
        "Rust \u00b7 AirPlay 2 \u00b7 github.com/domknez/dust"),
    ("haze",
        "IPTV player: M3U, Xtream Codes, an XMLTV guide with catch-up, VOD.",
        "Rust \u00b7 FFmpeg \u00b7 github.com/domknez/haze"),
    ("drift",
        "lighter desktop client for Microsoft Teams chats and channels.",
        "Rust \u00b7 WebSockets \u00b7 OAuth \u00b7 github.com/domknez/drift"),
]
for name, desc, tech in ordered(OWN):
    y = oss(y, name, more(name, desc), V.get("tech", {}).get(name, tech))
y -= 3
y = label(CX, y, "Experience", CW)

y = company(y, "CoreTech d.o.o.", "Owner & Consultant", "2020 — present",
            "Independent consultancy: sole trader from 2020, CoreTech d.o.o. since 2023. Long engagements, owning a slice of the product end to end.")
y -= 2

PROJECTS = [
    ("MontBlancAI", "Lead engineer & product owner",
            "Industrial AI platform for machine downtime and maintenance. Lead on the platform core, now "
            "across the other services too. Work on Alpinist, its LLM agent, and its MCP server.",
            "Python · Django · Celery · React · pydantic-ai · MCP · pgvector · Azure · Docker"),
    ("Bondio", "Senior engineer",
            "eSIM connectivity API for travel businesses, IoT platforms and resellers, across 1000+ networks in 200+ "
            "countries. Backend services and the customer dashboard.",
            "Nest.js · React · AWS · Terraform · Docker"),
    ("Tiketti", "Team lead",
            "Event ticketing platform plus a block builder for vendor pages. Rebuilt the legacy translation tool "
            "into the monorepo and reworked S3 and R2 handling.",
            "Node.js · Next.js · TypeScript · Hono · Cloudflare · AWS · Terraform · Docker"),
    ("Takeaway", "",
            "Mobile food and drink ordering system taken from MVP to production: backend refactoring, build and "
            "test pipelines, new features.",
            "Node.js · Hapi · JavaScript · Vue.js · PostgreSQL · Redis · Docker"),
    ("Fondion", "",
            "ERP for the construction industry. Python backend, React frontend optimisation, and the team's migration "
            "from hand-written SQL to the SQLAlchemy ORM.",
            "Python · FastAPI · SQLAlchemy · Alembic · React · PostgreSQL · AWS · Docker"),
]
for name, role, desc, tech in ordered(PROJECTS):
    y = project(y, name, role, more(name, desc), V.get("tech", {}).get(name, tech))

y = company(y, "FreshBooks", "Senior Software Engineer & Team Lead", "Jun 2021 — Nov 2024",
            "Django microservice with DRF fronting core services, serving REST APIs to two React applications. Moved "
            "into a lead role for two engineers while staying hands-on.")
y = para(CX, y, "Python · Django · DRF · React · Tailwind · MySQL · GCP · Docker",
         "Mono", 6.6, INK3, CW, 8.4, 7)

y = company(y, "Adcubum", "Senior Software Engineer", "Dec 2019 — Jun 2021",
            "Microservice for communication with German and Swiss insurance associations, supporting vehicle "
            "registration inside a move to microservice architecture.")
y = para(CX, y, "Java · Spring Boot · OracleDB · Kubernetes · gRPC · Camunda BPM · Docker",
         "Mono", 6.6, INK3, CW, 8.4, 7)

y = company(y, "Verso Altima Group", "Java Developer Expert", "May 2017 — Dec 2019",
            "Lead developer on the Payment Gateway, a proxy integrating the new SAP Hybris webshop with a range of payment providers.")
y = para(CX, y, "Java · Spring · SAP Hybris · Apache Solr · Nginx · REST · SOAP · Ansible",
         "Mono", 6.6, INK3, CW, 8.4, 7)

y = company(y, "mStart d.o.o.", "E-Commerce Specialist", "Feb 2016 — May 2017",
            "Developed Abrakadabra, a new e-commerce platform.")
y = para(CX, y, "Spring · Maven · Apache Solr · Nginx · REST", "Mono", 6.6, INK3, CW, 8.4, 7)

y = company(y, "Ericsson Nikola Tesla d.d.", "Software Developer", "Sep 2013 — Feb 2016",
            "Requirements analysis and automated test cases; new test environments and automated test flows.")
y = para(CX, y, "C · Erlang · Java · JUnit · Spring · Git · Bash", "Mono", 6.6, INK3, CW, 8.4, 7)

if MULTIPAGE:
    c.setFont("Mono", 6.6)
    c.setFillColor(INK3)
    c.drawString(M, BOTTOM, "Page %d" % c.getPageNumber())
c.save()
print("wrote", OUT, OUT.stat().st_size, "bytes")

if ARGS.upload:
    params = {"name": V.get("name", "Main")}
    if V.get("focus"):
        params["focus"] = ",".join(V["focus"])
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        ARGS.upload.rstrip("/") + "/api/cvs?" + query,
        data=OUT.read_bytes(),
        method="POST",
        headers={"Content-Type": "application/pdf", "X-Requested-With": "jobs-scanner"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            cv = json.load(res)
    except urllib.error.HTTPError as error:
        sys.exit(f"upload failed: {error.code} {json.load(error).get('message', '')}")
    found = (cv.get("check") or {}).get("findings", [])
    print(f"uploaded as \"{cv['name']}\"; check: {len(found)} to look at" if cv.get("check") else f"uploaded as \"{cv['name']}\" (not checked)")
    for f in found:
        print(f"  {f['kind']:13} {f['claim']}\n                {f['detail']}")
