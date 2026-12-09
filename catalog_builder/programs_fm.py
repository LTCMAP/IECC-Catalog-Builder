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
