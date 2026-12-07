"""One-time import: turn the source comments in a marked-up catalog draft (Word) into content/sources/source-map.csv.

    python tools/import_source_map.py "2027-2028 IECC Draft Catalog Markup for C. Ireland.docx" content/sources/source-map.csv

The comments say where each piece of catalog text comes from ("Node 893 - third accordion", "Written content",
"From FMPro" ...). The tables below hold the corrections made by hand after the first import (Dec 2026); after
that, edit source-map.csv directly instead of re-running this, or your edits will be overwritten.
"""
import csv, re, sys, zipfile
from xml.etree import ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_comments(docx):
    z = zipfile.ZipFile(docx)
    com = {}
    for c in ET.fromstring(z.read("word/comments.xml")).iter(W + "comment"):
        paras = ["".join(t.text or "" for t in p.iter(W + "t")) for p in c.iter(W + "p")]
        com[c.get(W + "id")] = " ".join(x for x in paras if x.strip()).strip()
    active, anchor, order = {}, {}, []
    for el in ET.fromstring(z.read("word/document.xml")).iter():
        if el.tag == W + "commentRangeStart":
            active[el.get(W + "id")] = []; order.append(el.get(W + "id"))
        elif el.tag == W + "commentRangeEnd":
            anchor[el.get(W + "id")] = "".join(active.pop(el.get(W + "id"), []))
        elif el.tag == W + "t":
            for v in active.values():
                v.append(el.text or "")
    return [{"cid": i, "anchor": anchor.get(i, ""), "note": com[i]} for i in order if i in com]


raw = read_comments(sys.argv[1])
out_path = sys.argv[2]

SECTIONS = [(3, "mission-vision-values"), (6, "student-learning"), (9, "academic-calendar"), (12, "board"),
            (14, "administration"), (24, "general-information"), (45, "admission"), (107, "academic-information"),
            (178, "student-rights"), (241, "student-services"), (296, "financial"), (342, "transfer"),
            (379, "health"), (428, "cte"), (465, "courses"), (476, "appendices")]

def section(cid):
    s = None
    for start, name in SECTIONS:
        if cid >= start:
            s = name
    return s

HEADINGS = {
    15: "Administration: academic and college leaders", 22: "Administration: district officers",
    72: "Credit for Prior Learning: procedures sentence", 89: "International Students", 90: "English as a Second Language",
    91: "English as a Second Language: ESL testing sentence", 93: "International Students: Health Insurance",
    130: "Withdrawal Policy: official action sentence", 134: "Distance Education", 136: "Distance Education: Getting Started tutorial",
    137: "Distance Education: availability sentence", 138: "Online Courses", 141: "Advisement: degree evaluation link",
    145: "Financial Aid Satisfactory Academic Progress link", 170: "Educational Guarantee: Appendix E sentence",
    174: "Academic Integrity Policy (500.25)", 175: "Academic Integrity: disciplinary actions sentence",
    184: "FERPA: complete policy sentence", 204: "Weapons and Concealed Firearms Policy (100.28)",
    205: "Weapons: Appendix H sentence", 222: "Hazing: transparency report sentence", 225: "Student Conduct: where to view the code",
    234: "Complaints: D. Students in Distance Delivery Education", 266: "Dining Dollars Meal Plans: intro",
    267: "Dining Dollars Meal Plans", 296: "Tuition", 299: "Universal Fees", 310: "Program & Course Fees: footnotes",
    354: "IAI GECC: link to course list", 362: "Associate in Science (AS D110) and the two outlines after it",
    379: "Nursing: introduction", 382: "Nursing: Application Deadline and Requirements", 385: "Nursing: second-year applicants",
    386: "Nursing: Program Costs", 387: "Associate Degree in Nursing (NUR D350)", 390: "Academic Progress/Nursing",
    393: "Basic Nurse Assistant Training Program", 395: "Health Careers Certificate (HLTH C196)",
    398: "Physical Therapist Assistant (PTA D346)", 399: "PTA: Accreditation and Licensing", 400: "PTA: licensure statement",
    401: "PTA: Application Requirements", 403: "PTA: Requirements after acceptance", 405: "PTA: Program Costs",
    406: "PTA: Program Progression", 409: "Radiography (XRAY D327)", 410: "Radiography: Application Requirements",
    411: "Radiography: Prospective Students", 412: "Radiography: Required Technical Standards",
    413: "Radiography: Accepted Students", 414: "Radiography: Transfer Students", 415: "Radiography: Conduct and Health",
    417: "Radiography: Program Costs", 418: "Radiography curriculum (XRAY D327)", 421: "Medical Laboratory Technician (MLT D249)",
    422: "MLT: how to apply", 423: "MLT: Accreditation", 424: "MLT: Program Costs", 425: "MLT: curriculum",
    428: "Career and Technical Programs", 432: "Career and Technical Programs: introduction", 465: "Course Numbering",
    467: "Course Availability", 476: "Time to Completion for CTE Curricula Policy (800.5)",
    480: "Appendix: Credit for Prior Learning: Military Training/Experience",
    487: "Appendix: Credit for Prior Learning: Certifications and Licensures",
    500: "Appendix: Credit for Prior Learning: Tests/Examinations", 502: "Appendix: Credit for Prior Learning: State Seal of Biliteracy",
    504: "Appendix: Credit for Prior Learning: Portfolio Evaluation", 506: "Appendix: Persistence and Degree Completion",
    508: "Appendix: Educational Guarantee Policies", 512: "Appendix: Family Educational Rights and Privacy Policy (500.11)",
    514: "Appendix: Appropriate Use of Information Technology Resources Policy (200.2)",
    516: "Appendix: Weapons and Concealed Firearms Policy (100.28)", 518: "Appendix: Alcohol-free/Drug-free Campus Policy (100.9)",
    520: "Appendix: Tobacco-free/Smoke-free Campus Policy (100.15)", 522: "Appendix: Preventing Sexual Misconduct Policy (100.31)",
    524: "Illinois Eastern Community College District No. 529",
}
# Which part of the Drupal page the catalog uses (see docs/CONTENT-SOURCES.md for the syntax)
PARTS = {
    3: "accordion:1-2", 6: "accordion:3", 9: "accordion:Academic Calendar {year}", 45: "all; paragraphs:2..-2",
    67: "all; paragraphs:1-2", 71: "all; until:7/1/2022", 78: "body:1", 83: "body:last", 89: "body:1", 93: "body:last",
    107: "body:1", 140: "body:1", 147: "body:1", 169: "body:1", 204: "body:1", 299: "accordion:1", 301: "accordion:2",
    304: "accordion:3", 310: "accordion:3", 351: "body:1", 353: "body:2", 480: "accordion:1", 487: "accordion:2",
    401: "heading:Application Requirements", 403: "heading:Requirements after the Student is Accepted",
    410: "heading:Application Requirements", 413: "heading:Accepted Students", 414: "heading:Transfer Students",
    423: "heading:Accreditation", 500: "accordion:3", 502: "accordion:4", 504: "accordion:5", 508: "body:2", 514: "body:2", 518: "body:1,3", 520: "body:1,3",
}
SOURCE = {  # overrides of the automatic guess
    24: "written", 96: "written", 136: "web", 178: "written", 192: "web", 243: "web", 266: "web", 312: "written",
    342: "web", 359: "written", 362: "written", 385: "written", 387: "filemaker", 390: "filemaker", 393: "filemaker",
    395: "filemaker", 400: "filemaker", 406: "filemaker", 411: "written", 414: "web", 418: "filemaker", 421: "filemaker",
    425: "filemaker", 428: "written", 469: "written", 476: "policy+web", 478: "policy", 480: "web", 512: "policy",
    514: "policy+web", 516: "policy+web", 518: "policy+web", 520: "policy+web", 522: "policy", 180: "policy",
    130: "note", 141: "note", 145: "note", 354: "note", 356: "written", 524: "written", 20: "written",
}
NODES_REF_ONLY = {24: "236", 96: "2668", 178: "1136", 312: "138", 359: "1717", 469: "109", 512: "872"}

def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]

def guess_source(note):
    n = note.lower()
    if "fmpro" in n:
        return "filemaker"
    if re.search(r"node \d+|https?://", n) and not n.startswith("written"):
        return "web"
    if "written" in n:
        return "written"
    if "policy" in n:
        return "policy"
    return "note"

def match(note):
    n = note.lower()
    if re.search(r"differ|different|but there|except|somewhat|but only|similar", n):
        return "partly"
    if re.search(r"same|agree|match|all good|entire webpage", n):
        return "same"
    return ""

rows, seen = [], set()
for r in raw:
    cid = int(r["cid"]); note = re.sub(r"\s+", " ", r["note"]).strip()
    anchor = re.sub(r"\s+", " ", r["anchor"]).strip()
    heading = HEADINGS.get(cid, anchor[:90])
    src = SOURCE.get(cid, guess_source(note))
    nodes = re.findall(r"[Nn]ode (\d+)", note)
    url = (re.findall(r"https?://\S+", note) or [""])[0].rstrip(".:,")
    node = nodes[0] if nodes else ""
    if cid in NODES_REF_ONLY:
        node = NODES_REF_ONLY[cid]
    if node and not url:
        url = f"https://iecc.edu/node/{node}"
    pol = re.findall(r"\((\d{3}\.\d+)", heading) or re.findall(r"[Pp]olicy (\d{3}\.\d+)", note)
    checked = "yes" if src in ("web", "policy+web") and url else "no"
    part = PARTS.get(cid, "all" if checked == "yes" else "")
    rid = slug(heading)
    while rid in seen:
        rid += "-2"
    seen.add(rid)
    rows.append({"id": rid, "section": section(cid), "heading": heading, "source": src, "policy": pol[0] if pol else "",
                 "node": node, "url": url, "part": part, "check": checked, "matches_web": match(note) if node or url else "",
                 "notes": note})

with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
from collections import Counter
print(len(rows), Counter(r["source"] for r in rows), sum(r["check"] == "yes" for r in rows), "checked")
