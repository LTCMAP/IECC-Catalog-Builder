"""Read program outlines from a FileMaker export (PRGM / PRGS / PRGC), when there is one.

FileMaker keeps a program in three tables: PRGM (the program), PRGS (its semesters) and PRGC (the course rows), and
works out each row's notes from the course record (CRSM): 1 Gen Ed, 2 Human Diversity, 3 lab science, 4+ typed per
program, V variable credit. See docs/FILEMAKER-PROGRAM-EXPORT.md for the export to set up.

The export is one FMPXMLRESULT file with one row per course row (PRGC), carrying its semester's and program's fields
through the relationships. Field names are read through config/program-export-fields.json, so they can be matched
to whatever FileMaker calls them without changing code.

Each program becomes the same dict a content/programs/*.json file holds, with "notes" on each course row:
  {"title","award","code","group","campuses","description","stated_total","gened_hours","type",
   "terms":[{"name","items":[{"course","notes":[1,2],"hours"} | {"label","credits","notes"} | {"any":[...]}],"ge_hours"}],
   "footnotes_numbered":{"4":"Must earn a C or better ..."}, "_source":"FileMaker"}
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {"f": "http://www.filemaker.com/fmpxmlresult"}

# What the builder looks for -> the FileMaker field name. Overridden by config/program-export-fields.json.
DEFAULT_FIELDS = {
    "program_code": "PRGM::PRGM_CODE",            # e.g. NUR D350 (or the code alone, D350, with program_prefix)
    "program_prefix": "PRGM::PRGM_PREFIX",
    "program_title": "PRGM::PRGM_TITLE",
    "program_type": "PRGM::PRGM_TYPE",             # Transfer, Degree or Certificate
    "program_award": "PRGM::PRGM_AWARD",           # e.g. Associate in Applied Science (optional)
    "program_overview": "PRGM::PRGM_OVERVIEW",
    "program_total": "PRGM::PRGM_TOTAL",
    "program_ge_hours": "PRGM::PRGM_GE_HOURS",
    "program_footnotes": "PRGM::PRGM_FOOTNOTES",   # "4 Must earn a C or better ..." one per line
    "program_campuses": "PRGM::PRGM_CAMPUSES",     # FCC LTC OCC WVC, or one field per college (below)
    "program_fcc": "PRGM::PRGM_COLLEGE_FCC", "program_ltc": "PRGM::PRGM_COLLEGE_LTC",
    "program_occ": "PRGM::PRGM_COLLEGE_OCC", "program_wvc": "PRGM::PRGM_COLLEGE_WVC",
    "program_term": "PRGM::PRGM_TERM",             # catalog term, e.g. 202760 (optional)
    "semester_name": "PRGS::PRGS_NAME",
    "semester_order": "PRGS::PRGS_ORDER",
    "semester_ge_override": "PRGS::PRGS_GE_HOURS_OR",
    "row_order": "PRGC_ORDER",
    "row_course": "PRGC_SUBNUM",                   # e.g. ENG 1111; blank for an elective slot
    "row_label": "PRGC_LABEL",                     # e.g. Humanities Gen Ed Elective
    "row_credits": "PRGC_CREDITS",
    "row_or": "PRGC_OR",                           # marks a row that is an alternative to the row before it
    "row_notes": "PRGC_NOTES_ALL",                 # e.g. "1,2" (automatic + manual)
    "row_variable": "PRGC_VARIABLE",
}
GLOBAL_NOTES = {  # GLOB_NOTE_1 - 3; overridden by catalog.json "note_text"
    "2": "This course satisfies the Human Diversity (HD) requirement – one HD course is required.",
    "3": "This course satisfies the laboratory science requirement – one lab course is required.",
}


def field_map(config_dir: Path) -> dict:
    f = config_dir / "program-export-fields.json"
    m = dict(DEFAULT_FIELDS)
    if f.exists():
        m.update({k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if not k.startswith("_")})
    return m


def _rows(path: Path) -> list[dict]:
    root = ET.parse(path).getroot()
    names = [f.get("NAME") for f in root.findall(".//f:METADATA/f:FIELD", NS)]
    out = []
    for row in root.findall(".//f:RESULTSET/f:ROW", NS):
        vals = []
        for col in row.findall("f:COL", NS):
            d = col.findall("f:DATA", NS)
            vals.append((d[0].text or "").strip() if d else "")
        out.append(dict(zip(names, vals)))
    return out


def _num(s: str):
    try:
        return float(re.sub(r"[^\d.]", "", s)) if s and re.search(r"\d", s) else None
    except ValueError:
        return None


def _notes(s: str) -> list[int]:
    return sorted({int(x) for x in re.findall(r"\d+", s or "")})


def _yes(s: str) -> bool:
    return (s or "").strip().upper() in ("Y", "YES", "X", "1", "TRUE", "OR")


AWARD = {"Transfer": "Associate in Arts/Science", "Degree": "Associate in Applied Science", "Certificate": "Certificate"}


def load(path: Path, config_dir: Path) -> tuple[list[dict], list[tuple]]:
    """Programs from the export, and issues about the export itself."""
    if Path(path).is_dir():  # a folder with PRGM.mer, PRGS.mer and PRGC.mer
        return load_mer(Path(path))
    fm = field_map(config_dir)
    rows = _rows(path)
    issues = []
    if rows:
        missing = [k for k in ("program_code", "program_title", "semester_name", "row_course") if fm[k] not in rows[0]]
        if missing:
            issues.append(("error", "Program export fields not found", path.name,
                           "The program export has no " + ", ".join(f"{k} ({fm[k]})" for k in missing)
                           + ". Match the names in config/program-export-fields.json."))
            return [], issues
    get = lambda r, k: r.get(fm[k], "")
    progs: dict[str, dict] = {}
    for r in rows:
        code = get(r, "program_code")
        if get(r, "program_prefix") and not re.match(r"^[A-Z0-9]+ ", code):
            code = f"{get(r, 'program_prefix')} {code}"
        if not code:
            continue
        p = progs.get(code)
        if p is None:
            camps = get(r, "program_campuses").upper().split()
            camps += [c for c in ("FCC", "LTC", "OCC", "WVC") if _yes(get(r, f"program_{c.lower()}"))]
            foot = {}
            for line in (get(r, "program_footnotes") or "").splitlines():
                m = re.match(r"^\s*(\d+)[.)]?\s+(.*\S)", line)
                if m:
                    foot[m.group(1)] = m.group(2)
            typ = get(r, "program_type")
            p = progs[code] = {
                "title": get(r, "program_title"), "code": code, "type": typ,
                "award": get(r, "program_award") or AWARD.get(typ, typ),
                "group": "transfer" if typ == "Transfer" else "",
                "campuses": sorted(set(camps), key=["FCC", "LTC", "OCC", "WVC"].index),
                "description": get(r, "program_overview"), "stated_total": _num(get(r, "program_total")),
                "gened_hours": _num(get(r, "program_ge_hours")), "footnotes_numbered": foot,
                "terms": [], "_terms": {}, "_source": "FileMaker program export",
            }
        sem = get(r, "semester_name") or "Courses"
        t = p["_terms"].get(sem)
        if t is None:
            t = p["_terms"][sem] = {"name": sem, "items": [], "_order": _num(get(r, "semester_order")) or len(p["_terms"]), "_rows": []}
            ov = _num(get(r, "semester_ge_override"))
            if ov is not None:
                t["ge_hours"] = ov
        t["_rows"].append(r)
    for p in progs.values():
        for t in sorted(p.pop("_terms").values(), key=lambda t: t["_order"]):
            for r in sorted(t.pop("_rows"), key=lambda r: _num(get(r, "row_order")) or 0):
                course = re.sub(r"\s+", " ", get(r, "row_course")).strip()
                notes = _notes(get(r, "row_notes"))
                cr = _num(get(r, "row_credits"))
                if course:
                    it = {"course": course}
                    if cr is not None:
                        it["hours"] = cr
                else:
                    it = {"label": get(r, "row_label") or "Elective", "credits": cr or 0.0}
                if notes:
                    it["notes"] = notes
                if _yes(get(r, "row_or")) and t["items"]:  # an alternative to the row before it
                    prev = t["items"].pop()
                    if "course" in prev and "course" in it:
                        it = {"any": [prev["course"], it["course"]], "notes": sorted(set(prev.get("notes", []) + notes))}
                    elif "any" in prev and "course" in it:
                        it = {**prev, "any": prev["any"] + [it["course"]], "notes": sorted(set(prev.get("notes", []) + notes))}
                    else:
                        t["items"].append(prev)
                t["items"].append(it)
            t.pop("_order")
            p["terms"].append(t)
    return list(progs.values()), issues


# ------------------------------------------------------------------ three-file export (PRGM.mer, PRGS.mer, PRGC.mer)
# FileMaker "Merge" exports: comma-separated with a header row, one file per table.
#   PRGM  one row per program            PRGM_ID, PRGM_CODE, PRGM_TITLE, PRGM_CURRICULUM, PRGM_DESC, PRGM_STATUS, PGRM_COLL_*, PRGM_FOOTNOTES
#   PRGS  one row per semester/group     PRGS_ID, PRGS_PRGM_ID, PRGS_ORDER, PRGS_TITLE, PRGS_CREDIT_HOURS, PRGS_CREDIT_HOURS_TOTAL
#   PRGC  one row per course row         PRGC_PRGS_ID, PRGC_ORDER, PRGC_CODE, PRGC_TITLE, PRGC_CREDIT_HOURS, PRGC_OR, PRGC_NOTES_DISPLAY
COURSE_CODE = re.compile(r"^[A-Z]{2,5} \d{4}[A-Z]?$")
TRANSFER_DEGREES = {"D100", "D110", "D111", "D595", "C596"}


def _mer(path: Path) -> list[dict]:
    import csv
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # FileMaker on Windows saves merge files as Windows-1252
        text = raw.decode("cp1252", errors="replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    rows = [r for r in csv.reader(text.split("\n")) if r]
    return [dict(zip(rows[0], (v.replace("\x0b", "\n").strip() for v in r))) for r in rows[1:]]


def find_mer(folder: Path) -> dict:
    out = {}
    for f in sorted(folder.iterdir()):
        m = re.search(r"(PRGM|PRGS|PRGC)\.(mer|csv)$", f.name, re.I)
        if m:
            out[m.group(1).upper()] = f
    return out


def _desc_html(s: str) -> str:
    """PRGM_DESC is HTML typed for the website: keep paragraphs and bold, drop the rest."""
    import html as _h
    s = re.sub(r"^\s*(<br\s*/?>\s*)*<strong>\s*Program (Overview|Review):?\s*</strong>:?\s*(<br\s*/?>\s*)*", "", s.replace("\n", " "), flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<(/?)strong>", lambda m: f"\x01{m.group(1)}b\x02", s, flags=re.I)
    s = _h.escape(_h.unescape(re.sub(r"<[^>]+>", "", s)), quote=False).replace("\x01", "<").replace("\x02", ">")
    s = re.sub(r"<b>([^<]*)$", r"\1", s)  # a bold that was never closed
    paras = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n\s*\n", s)]
    return "<br><br>".join(p.replace("\n", "<br>") for p in paras if p)


def load_mer(folder: Path) -> tuple[list[dict], list[tuple]]:
    files, issues = find_mer(folder), []
    lack = [k for k in ("PRGM", "PRGS", "PRGC") if k not in files]
    if lack:
        return [], [("error", "Program export files not found", folder.name, f"{folder} has no {', '.join(k + '.mer' for k in lack)}.")]
    M, S, C = (_mer(files[k]) for k in ("PRGM", "PRGS", "PRGC"))
    sems: dict[str, list] = {}
    for s in S:
        if s.get("PRGS_ID"):
            sems.setdefault(s["PRGS_PRGM_ID"], []).append(s)
    rows: dict[str, list] = {}
    for c in C:
        rows.setdefault(c["PRGC_PRGS_ID"], []).append(c)
    order = lambda r, k: (_num(r.get(k, "")) if _num(r.get(k, "")) is not None else 1e9)
    progs = []
    for m in M:
        num = m["PRGM_CODE"]
        if m.get("PRGM_STATUS", "Y").upper() != "Y" or not m.get("PRGM_TITLE"):
            continue
        tm = re.search(r"\(([A-Z0-9]+)\)\s*$", m["PRGM_TITLE"])
        prefix = (tm.group(1) if tm else m.get("PRGM_CURRICULUM", "").strip("() "))
        title = re.sub(r"\s*\([A-Z0-9]+\)\s*$", "", m["PRGM_TITLE"]).replace(" | ", "/").strip()
        typ = "Transfer" if num.startswith("T") or num in TRANSFER_DEGREES else "Degree" if num.startswith("D") else "Certificate"
        foot, ge = {}, None
        for n, text in re.findall(r"(?:^|\n)\s*(\d+)\s+(.*)", m.get("PRGM_FOOTNOTES", "")):
            g = re.match(r"General Education Hours \(([\d.]+)\)", text)
            if n == "1" and g:
                ge = float(g.group(1))
            else:
                foot[n] = text.strip()
        p = {"title": title, "code": f"{prefix} {num}".strip(), "type": typ,
             "award": "Certificate" if num.startswith("C") else title if typ == "Transfer" and num.startswith("D") else
                      "Transfer Pathway" if typ == "Transfer" else "Associate in Applied Science",
             "group": "transfer" if typ == "Transfer" else "",
             "campuses": [c for c in ("FCC", "LTC", "OCC", "WVC") if m.get(f"PGRM_COLL_{c}") == "1"],
             "description": re.sub(r"<[^>]+>", "", _desc_html(m.get("PRGM_DESC", "")).replace("<br><br>", "\n\n").replace("<br>", "\n")),
             "description_html": _desc_html(m.get("PRGM_DESC", "")),
             "gened_hours": ge, "footnotes_numbered": foot, "terms": [], "_source": "FileMaker program export", "_fm_id": m["PRGM_ID"]}
        for s in sorted(sems.get(m["PRGM_ID"], []), key=lambda r: order(r, "PRGS_ORDER")):
            if p.get("stated_total") is None and _num(s.get("PRGS_CREDIT_HOURS_TOTAL", "")) is not None:
                p["stated_total"] = _num(s["PRGS_CREDIT_HOURS_TOTAL"])
            t = {"name": s["PRGS_TITLE"].strip() or "Courses", "items": []}
            if _num(s.get("PRGS_CREDIT_HOURS", "")) is not None:
                t["hours"] = _num(s["PRGS_CREDIT_HOURS"])
            pending: list[dict] = []  # rows marked OR: alternatives to the row after them
            for c in sorted(rows.get(s["PRGS_ID"], []), key=lambda r: order(r, "PRGC_ORDER")):
                code = re.sub(r"\s+", " ", c["PRGC_CODE"]).strip()
                text, cr, notes = c["PRGC_TITLE"].strip(), _num(c["PRGC_CREDIT_HOURS"]), _notes(c.get("PRGC_NOTES_DISPLAY", ""))
                if not code and not text:
                    continue
                if COURSE_CODE.match(code):
                    it = {"course": code, "fm_title": text}
                    if cr is not None:
                        it["hours"] = cr
                    else:
                        it["count"] = False  # no hours on the row: one choice in a list, not added to the total
                elif "NOTE" in code.upper():
                    it = {"note": text}
                elif code.endswith(":") and not text:
                    it = {"heading": code.rstrip(":").strip().title() if code.isupper() else code.rstrip(":").strip()}
                else:
                    label = text or code
                    if code.endswith(":") and text:
                        label = f"{code} {text}"
                    it = {"label": re.sub(r"\s+", " ", label), "credits": cr or 0.0}
                if notes:
                    it["notes"] = notes
                if c.get("PRGC_OR", "").upper() == "YES" and ("course" in it or "label" in it):
                    pending.append(it)
                    continue
                if pending and ("course" in it or "label" in it):
                    alts = pending + [it]; pending = []
                    hrs = next((a.get("hours", a.get("credits")) for a in alts if a.get("hours", a.get("credits"))), None)
                    merged_notes = sorted({n for a in alts for n in a.get("notes", [])})
                    if all("course" in a for a in alts):
                        it = {"any": [a["course"] for a in alts]}
                        if hrs is not None:
                            it["hours"] = hrs
                    else:
                        it = {"label": " or ".join(a.get("course") or a["label"] for a in alts), "credits": hrs or 0.0}
                    if merged_notes:
                        it["notes"] = merged_notes
                t["items"].append(it)
            t["items"].extend(pending)
            if t["items"]:
                p["terms"].append(t)
        if not p["terms"]:
            issues.append(("warning", "Program has no course rows", p["code"], f"{title} is active in FileMaker but has no semesters or courses in the export."))
            continue
        progs.append(p)
    return progs, issues
