"""Import the catalog text from a Word draft into content/ (sections, calendar, administration).

    python tools/import_draft.py "2027-2028 IECC Draft Catalog Markup for C. Ireland.docx" content

Needs pandoc (https://pandoc.org). What it writes:
  content/sections/<id>.md   the narrative text of each catalog section, converted to the builder's Markdown
  content/calendar.csv       from the "Academic Calendar" pages
  content/catalog.json       "year" set to the draft's catalog year
What it leaves alone: board.md (prints from board.json), course descriptions (FileMaker), and the program outlines
in the Health and CTE sections (programs are pages built from course codes; see content/programs/).

Run it once per new draft, then review the changes (git diff) before building.
"""
from __future__ import annotations

import csv
import html
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_programs import parse as parse_programs  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

# top-level heading in the draft -> section file (None = skip)
SECTIONS = {
    "mission · vision · values": "mission-vision-values",
    "board of trustees": None,                     # board.md + board.json (checked against iecc.edu)
    "administration": "administration",
    "general information": "general-information",
    "admission & registration information": "admission",
    "academic information": "academic-information",
    "student rights & responsibilities": "student-rights",
    "student services": "student-services",
    "financial information": "financial",
    "transfer program information": "transfer",
    "health professions": "health",
    "career and technical program information": "cte",
    "course information": "courses",
    "appendices": "appendices",
    "index of academic programs": None,            # generated from the program registry
}
PROGRAM_TITLE = re.compile(r"\((?:[A-Z]+\s+)?[DC]\s*\d{3}\)\s*$")


def textboxes(docx: Path) -> list[list[str]]:
    root = ET.fromstring(zipfile.ZipFile(docx).read("word/document.xml"))
    out, seen = [], set()
    for tb in root.iter(W + "txbxContent"):
        paras = [re.sub(r"\s+", " ", "".join(t.text or "" for t in p.iter(W + "t"))).strip() for p in tb.iter(W + "p")]
        paras = [p for p in paras if p]
        key = "/".join(paras)
        if paras and key not in seen:
            seen.add(key)
            out.append(paras)
    return out


# ------------------------------------------------------------------ pandoc Markdown -> builder Markdown
def _table(html_table: str) -> list[str]:
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html_table, flags=re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S)]
        if any(cells):
            rows.append([c.replace("|", "/") for c in cells])
    if not rows:
        return []
    if len(rows) == 1 and len(rows[0]) <= 4 and all(c in ("FCC", "LTC", "OCC", "WVC", "") for c in rows[0]):
        return []  # campus boxes: printed from program data
    n = max(len(r) for r in rows)
    rows = [r + [""] * (n - len(r)) for r in rows]
    return ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * n] + ["| " + " | ".join(r) + " |" for r in rows[1:]]


def _inline(s: str) -> str:
    s = re.sub(r'<span id="[^"]*" class="anchor"></span>', "", s)
    s = re.sub(r"<sup>(\d+)</sup>", lambda m: m.group(1).translate(SUP), s)
    s = re.sub(r"</?(span|u|sup|sub|mark)[^>]*>", "", s)
    s = re.sub(r"<img[^>]*>", "", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)                 # links print as their words
    s = re.sub(r"\\([\\`*_{}\[\]()#+\-.!$'\"<>|~^])", r"\1", s)      # pandoc escapes
    s = s.replace("****", "").replace("** **", " ")
    s = re.sub(r"\*\*\s*\*\*", "", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("*", "")).strip()


def convert(md: str, toc: set[str]) -> list[str]:
    md = re.sub(r"<table.*?</table>", lambda m: "\n\n" + "\n".join(_table(m.group(0))) + "\n\n", md, flags=re.S)
    md = re.sub(r"\\\n", "\n\n", md)          # hard line breaks -> new paragraph
    md = re.sub(r" {2,}\n", "\n\n", md)
    out = []
    for raw in re.split(r"\n\s*\n", md):
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        if not lines:
            continue
        if lines[0].startswith("|"):
            out.append("\n".join(lines))
            continue
        block = []
        for ln in lines:
            m = re.match(r"^\s*(?:[-*+]|\d+[.)]|\d+\\\.)\s+(.*)", ln)
            if m and re.match(r"^\s*\d", ln):
                num = re.match(r"^\s*(\d+)", ln).group(1)
                block.append(f"{num}. {_inline(m.group(1))}")
            elif m:
                block.append(f"- {_inline(m.group(1))}")
            elif block and re.match(r"^\s{2,}\S", ln):
                block[-1] += " " + _inline(ln)
            else:
                block.append(_inline(ln))
        if all(re.match(r"^(\d+\.|-) ", b) for b in block):
            out.append("\n".join(block))
            continue
        text = " ".join(block).strip()
        if not text:
            continue
        heading = re.match(r"^#{1,6}\s*(.*)", text)
        if heading:
            t = _plain(heading.group(1))
            if t:
                out.append(f"## {t}")
            continue
        plain = _plain(text)
        is_bold = bool(re.fullmatch(r"(\*\*[^*]+\*\*\s*)+[.:]?", text)) or bool(re.fullmatch(r"\*\*\*?[^*]+\*\*\*?", text))
        if plain and (plain.lower() in toc or (is_bold and "smallcaps" in raw and len(plain) < 120)):
            out.append(f"## {plain}")
        elif is_bold and len(plain) < 100 and not re.search(r"[.!?]$", plain.rstrip("*")):
            out.append(f"### {plain}")
        else:
            out.append(text)
    # drop a first heading that repeats the section title, and empty headings
    return [b for b in out if b not in ("##", "###")]


def split_sections(md: str) -> dict[str, str]:
    parts, cur, buf = {}, None, []
    for ln in md.splitlines():
        m = re.match(r"^# (.+)", ln)
        if m:
            if cur:
                parts[cur] = "\n".join(buf)
            cur, buf = _plain(_inline(m.group(1))).lower(), []
        else:
            buf.append(ln)
    if cur:
        parts[cur] = "\n".join(buf)
    return parts


def strip_programs(blocks: list[str]) -> tuple[list[str], list[str]]:
    """Cut the section where its program outlines start (a heading ending in a program code)."""
    for i, b in enumerate(blocks):
        if b.startswith("#") and PROGRAM_TITLE.search(_plain(b.lstrip("# "))):
            return blocks[:i], [x.lstrip("# ") for x in blocks[i:] if x.startswith("#") and PROGRAM_TITLE.search(_plain(x.lstrip("# ")))]
        if not b.startswith("#") and PROGRAM_TITLE.search(_plain(b)) and len(_plain(b)) < 140:
            return blocks[:i], [_plain(x) for x in blocks[i:] if PROGRAM_TITLE.search(_plain(x)) and len(_plain(x)) < 140]
    return blocks, []


# ------------------------------------------------------------------ calendar
def calendar_rows(front: str) -> list[list[str]]:
    rows, term = [], None
    start = front.lower().find("academic calendar")
    for raw in re.split(r"\n\s*\n", front[start:]):
        t = _plain(_inline(raw))
        if re.fullmatch(r"\d{4} [A-Za-z ]+", t):
            term = t
            continue
        if t.startswith("(") and term:
            rows.append([term, "", "", t.strip("()")])
            continue
        m = re.match(r"^(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}(?:\s*[-–]\s*\d{1,2})?) (.+)", t)
        if m and term:
            rows.append([term, m.group(1), m.group(2).replace("-", "–").replace(" ", ""), m.group(3)])
        elif term and rows and re.match(r"^#|^\*\*?<span", raw.strip()):
            break
    return rows


def main(docx: Path, content: Path) -> None:
    md = subprocess.run(["pandoc", str(docx), "-t", "gfm", "--wrap=none", "--track-changes=accept"],
                        capture_output=True, text=True, check=True).stdout
    tbs = textboxes(docx)
    toc = {p.lower() for box in tbs if len(box) >= 3 for p in box}
    parts = split_sections(md)
    sections_dir = content / "sections"
    written, programs = [], {}
    reg_file = content / "programs" / "program-registry.csv"
    registry = {r["code"]: r for r in csv.DictReader(reg_file.open(encoding="utf-8"))} if reg_file.exists() else {}

    # Mission/Vision/Values and Student Learning share the first part of the draft
    front = parts.get("mission · vision · values", "")
    mvv, _, rest = front.partition("Student Learning</span>**")
    learning = rest.split("**<span class=\"smallcaps\">Contents</span>**")[0]
    for name, text, title in (("mission-vision-values", mvv, "Mission · Vision · Values"), ("student-learning", learning, "Student Learning")):
        blocks = [b for b in convert(text, toc) if _plain(b.lstrip("# ")).lower() != title.lower()]
        _write(sections_dir / f"{name}.md", title, [f"# {title}"] + blocks); written.append(name)  # front pages take their title from "# "

    cal = calendar_rows(front)
    if cal:
        with (content / "calendar.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["term", "month", "days", "event"]); w.writerows(cal)
        written.append(f"calendar.csv ({len(cal)} dates)")
    ym = re.search(r"Academic Calendar</span>\*\*\s*\*\*(\d{4})\s*[-–]\s*(\d{4})", front)

    for key, text in parts.items():
        name = SECTIONS.get(key)
        if not name or name in ("mission-vision-values",):
            continue
        if name in ("health", "cte"):
            progs, text = parse_programs(text, name, registry)
            programs[name] = write_programs(content / "programs", progs)
        blocks = convert(text, toc)
        blocks = [b for b in blocks if _plain(b.lstrip("# ")).lower() != key]
        if name == "administration":
            leaders = [b for b in tbs if len(b) >= 2 and re.search(r"Chancellor|President", " ".join(b[1:]))]
            if leaders:
                table = ["## District and College Leadership", "", "| Name | Title |", "|---|---|"]
                table += [f"| {b[0]} | {' '.join(b[1:]).replace(' & ', ' & ').replace('  ', ' ')} |" for b in leaders]
                blocks = table + [""] + blocks
        _write(sections_dir / f"{name}.md", key.title().replace("&", "&"), blocks)
        written.append(name)

    cat_file = content / "catalog.json"
    cat = json.loads(cat_file.read_text(encoding="utf-8"))
    if ym:
        cat["year"] = f"{ym.group(1)}–{ym.group(2)}"
    for s in cat["sections"]:
        if s["id"] in ("health", "courses") and (sections_dir / f"{s['id']}.md").exists():
            s["text"] = f"sections/{s['id']}.md"
    cat_file.write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("Wrote:", ", ".join(written))
    for k, v in programs.items():
        print(f"{k}: {len(v)} program files written to content/programs/")


def write_programs(folder: Path, progs: list[dict]) -> list[str]:
    """One JSON file per program. A hand-made file for the same program code (no "_source") is kept."""
    folder.mkdir(exist_ok=True)
    existing = {}
    for f in folder.glob("*.json"):
        try:
            existing[json.loads(f.read_text(encoding="utf-8"))["code"]] = f
        except (KeyError, ValueError):
            pass
    out = []
    for p in progs:
        old = existing.get(p["code"])
        if old and "_source" not in json.loads(old.read_text(encoding="utf-8")):
            continue
        award = "aas" if p["award"].startswith("Associate") else "cert"
        name = re.sub(r"[^a-z0-9]+", "-", f"{p['title']} {award} {p['code'].split()[-1]}".lower()).strip("-")
        f = old or folder / f"{name}.json"
        f.write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        out.append(f.name)
    return out


def _write(path: Path, title: str, blocks: list[str]) -> None:
    head = (f"<!-- {title}: imported from the 2027-2028 draft catalog. Edit freely; see docs/CONTENT-SOURCES.md for where each "
            "part of this text also lives (website, policy, FileMaker). -->")
    merged: list[str] = []
    for b in (b for b in blocks if b.strip()):
        kind = "ol" if re.match(r"^\d+\. ", b) else "ul" if b.startswith("- ") else ""
        prev = merged[-1] if merged else ""
        pkind = "ol" if re.match(r"^\d+\. ", prev) else "ul" if prev.startswith("- ") else ""
        if kind and kind == pkind:
            merged[-1] = prev + "\n" + b  # consecutive items stay one list
        else:
            merged.append(b)
    body = "\n\n".join(merged)
    path.write_text(head + "\n\n" + body + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
