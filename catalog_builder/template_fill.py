"""Fill Marketing's InDesign template (an IDML saved from their .indd) with this build's content.

The template keeps every page, master, frame and style as Marketing designed it. Only the text of stories this
module knows is replaced, so the design stays theirs and the content stays FileMaker's:

  * Course Information: the story whose Section Title is "Course Information" gets every course from the
    course export, in the same styles the builder already writes (Subject Head, Course Head, ...).
  * Program pages: each program page's body story (it holds "Feature Pages:Degree Detail") is matched to a
    program by the code at the start of that line, e.g. "WELD C276", and rebuilt from the program export:
    description, degree line, one requirement table per semester, total, footnotes. The page's title story is
    left alone, so a title Marketing shortened stays as they set it.

Anything else in the template is left exactly as it is. The result is a report of what was filled and what
could not be matched, so nothing goes missing quietly.
"""
from __future__ import annotations

import html
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape as xesc

from .model import CAMPUSES, Course
from .idml import course_blocks, _content

NOSTYLE = "CharacterStyle/$ID/[No character style]"
FP = "Feature Pages%3a"
_TAG = re.compile(r"<(/?)ParagraphStyleRange\b[^>]*?(/?)>")


def top_paras(xml: str) -> list[tuple[int, int]]:
    """Spans of the story's top-level paragraph ranges (a table's cells hold paragraph ranges of their own)."""
    spans, depth, start = [], 0, 0
    for m in _TAG.finditer(xml):
        if m.group(2):  # <ParagraphStyleRange ... />
            if depth == 0:
                spans.append((m.start(), m.end()))
            continue
        if not m.group(1):
            if depth == 0:
                start = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                spans.append((start, m.end()))
    return spans


def _ps(name: str) -> str:
    return "ParagraphStyle/" + xesc(name.replace(":", "%3a"))


def _runs(runs) -> str:
    """runs: [(text, char style or None)] -> CharacterStyleRanges (no paragraph break)."""
    out = []
    for t, s in runs:
        cs = f"CharacterStyle/{xesc(s)}" if s else NOSTYLE
        out.append(f'<CharacterStyleRange AppliedCharacterStyle="{cs}">{_content(t) if t else ""}</CharacterStyleRange>')
    return "".join(out)


def _para(style: str, runs, br: bool = True) -> str:
    body = _runs(runs)
    if br:  # the paragraph return goes inside the last character range, as InDesign writes it
        body = body[: body.rfind("</CharacterStyleRange>")] + "<Br />" + "</CharacterStyleRange>"
    return f'<ParagraphStyleRange AppliedParagraphStyle="{_ps(style)}">{body}</ParagraphStyleRange>'


def _text(xml: str) -> str:
    return html.unescape("".join(re.findall(r"<Content>(.*?)</Content>", xml, re.S)))


def _style_of(psr: str) -> str:
    m = re.search(r'AppliedParagraphStyle="ParagraphStyle/([^"]+)"', psr)
    return html.unescape(m.group(1)).replace("%3a", ":") if m else ""


# ------------------------------------------------------------------ program body story
def _cr(x) -> str:
    return f"{float(x):g}"


def _rows_for(p: dict, t: dict, by_code: dict[str, Course]) -> tuple[list, float]:
    """Rows of one semester table: (kind, cells). kind course: (code, [(text, cstyle)], credits text)."""
    rows, total = [], 0.0
    for it in t["items"]:
        notes = sorted({int(n) for n in it.get("notes", [])} | ({1} if it.get("gened") else set()) | ({2} if it.get("diversity") else set()))
        sup = [(",".join(map(str, notes)), "Superscript")] if notes else []
        if "course" in it:
            c = by_code.get(it["course"])
            title = c.title if c else it.get("fm_title") or it["course"]
            if it.get("count") is False:
                rows.append(("course", it["course"], [(title, None)] + sup, "")); continue
            cr = c.credits if c else float(it.get("hours") or 0)
            var = bool(c and c.variable)
            if var and it.get("hours") is not None:
                cr = float(it["hours"])
            rows.append(("course", it["course"], [(title, None)] + sup, ("V" if var else "") + _cr(cr))); total += cr
        elif "any" in it:
            crs = [by_code[k].credits for k in it["any"] if k in by_code]
            cr = float(it["hours"]) if it.get("hours") is not None else (max(crs) if crs else 0.0)
            rows.append(("course", "\u2014", [(" or ".join(it["any"]), None)] + sup, _cr(cr))); total += cr
        elif "label" in it:
            cr = float(it.get("credits") or 0)
            rows.append(("course", "\u2014", [(it["label"], None)] + sup, _cr(cr) if cr else "")); total += cr
        elif "heading" in it:
            rows.append(("note", "Requirement Head", it["heading"]))
        elif "note" in it:
            rows.append(("note", "Requirement Choose Note", it["note"]))
    if t.get("hours") is not None:
        total = float(t["hours"])
    return _condense(rows), total


def _condense(rows: list, at_least: int = 6) -> list:
    """A long run of choices (courses shown without hours) becomes one row per subject, as Marketing lays out the
    transfer degrees: LSC | 1101, 1102, 1104. Note 1 (Gen Ed) is left off there: every choice in such a list is one."""
    out, run = [], []

    def flush():
        if len(run) < at_least:
            out.extend(run)
        else:
            by: dict[str, list] = {}
            for _k, code, title_runs, _cr in run:
                pre, num = code.split(" ", 1)
                sup = next((t for t, s in title_runs if s == "Superscript"), "")
                sup = ",".join(x for x in sup.split(",") if x and x != "1")
                by.setdefault(pre, []).append((num, sup))
            for pre, nums in by.items():
                runs = []
                for i, (num, sup) in enumerate(nums):
                    runs.append((num, None))
                    if sup:
                        runs.append((sup, "Superscript"))
                    if i < len(nums) - 1:
                        runs.append((", ", None))
                out.append(("course", pre, runs, ""))
        run.clear()

    for r in rows:
        if r[0] == "course" and r[3] == "" and r[1] != "\u2014" and " " in r[1]:
            run.append(r)
        else:
            flush()
            out.append(r)
    flush()
    return out


class _Cells:
    """Writes one requirement table in the template's six-column layout: hours | bracket | gap | code | title | credits."""

    WIDTHS = ["26", "8", "8", "47", "134", "20"]
    INSET = 'TextTopInset="1.3" TextLeftInset="{l}" TextBottomInset="1.3" TextRightInset="{l}" ClipContentToTextCell="false"'

    def __init__(self, tid: str):
        self.tid, self.n, self.cells = tid, 0, []

    def cell(self, col, row, cstyle, paras, rs=1, cs=1):
        l = "0" if col == 0 else "2"
        self.cells.append(
            f'<Cell Self="{self.tid}i{self.n}" Name="{col}:{row}" RowSpan="{rs}" ColumnSpan="{cs}" ColumnType="BodyColumn" '
            f'CellType="TextTypeCell" {self.INSET.format(l=l)} AppliedCellStyle="CellStyle/{FP}{cstyle}" '
            f'AppliedCellStylePriority="{self.n + 1}" ClipContentToCell="false">{paras}</Cell>')
        self.n += 1

    def xml(self, nrows: int) -> str:
        rows = "".join(f'<Row Self="{self.tid}Row{r}" Name="{r}" {self.INSET.format(l="0" if r == 0 else "2")} '
                       f'SingleRowHeight="12.4" MinimumHeight="12.4" AutoGrow="true" />' for r in range(nrows))
        cols = "".join(f'<Column Self="{self.tid}Column{i}" Name="{i}" ColumnType="BodyColumn" {self.INSET.format(l="0" if i == 0 else "2")} '
                       f'SingleColumnWidth="{w}" />' for i, w in enumerate(self.WIDTHS))
        return (f'<Table Self="{self.tid}" HeaderRowCount="0" FooterRowCount="0" NumHeaderColumns="0" HeaderColumnsPosition="HeaderColumnsLeft" '
                f'TextTopInset="4" TextLeftInset="4" TextBottomInset="4" TextRightInset="4" ClipContentToTextCell="false" '
                f'BodyRowCount="{nrows}" ColumnCount="6" AppliedTableStyle="TableStyle/{FP}Requirement Group" '
                f'TableDirection="LeftToRightDirection">{rows}{cols}{"".join(self.cells)}</Table>')


def _empty(style="Requirement Course") -> str:
    return f'<ParagraphStyleRange AppliedParagraphStyle="{_ps(FP + style)}"><CharacterStyleRange AppliedCharacterStyle="{NOSTYLE}" /></ParagraphStyleRange>'


def _cellp(style: str, runs) -> str:
    return _para(FP.replace("%3a", ":") + style, runs, br=False)


def program_story(sid: str, p: dict, by_code: dict[str, Course], keep_description: str | None,
                  note_text: dict) -> tuple[str, float]:
    """The body of a program page: what goes between <Story ...> and </Story>, after its preferences."""
    F = FP.replace("%3a", ":")
    out = []
    desc = keep_description
    if desc is None:
        desc_html = p.get("description_html") or html.escape(p.get("description", ""))
        desc = re.sub(r"<[^>]+>", "", desc_html.replace("<br><br>", "\n\n").replace("<br>", "\n"))
        desc = html.unescape(desc)
    for para in [x.strip() for x in re.split(r"\n+", desc or "") if x.strip()]:  # each line its own paragraph
        out.append(_para(F + "Program Description", [(para, None)]))
    # degree line: award and campus letters, then code and colleges
    award = p.get("award") or ""
    runs = [(award + "  ", None)]
    on = [c for c in CAMPUSES if c[0] in p.get("campuses", [])]
    for i, (code, letter, _name) in enumerate(on):
        runs.append((letter, f"Campus {code}"))
        if i < len(on) - 1:
            runs.append((" ", None))
    out.append(_para(F + "Degree Title", runs))
    names = ", ".join(n for _c, _l, n in on)
    out.append(_para(F + "Degree Detail", [(f"{p['code']} \u00b7 {names}" if names else p["code"], None)]))
    # one table per semester
    total, used, any_var = 0.0, set(), False
    for k, t in enumerate(p.get("terms", [])):
        rows, hours = _rows_for(p, t, by_code)
        total += hours
        tb = _Cells(f"{sid}fill{k}")
        n = 1 + len(rows)
        tb.cell(0, 0, "Requirement Hours", _cellp("Requirement Hours", [(_cr(hours), None)]).replace("</CharacterStyleRange>", "<Br /></CharacterStyleRange>", 1)
                + _cellp("Requirement Hours Label", [("hours", None)]), rs=n)
        tb.cell(1, 0, "Requirement Bracket", _empty(), rs=n)
        tb.cell(2, 0, "Requirement Course", _empty())
        tb.cell(3, 0, "Requirement Course", _cellp("Requirement Head", [(t["name"], None)]), cs=3)
        for r, row in enumerate(rows, start=1):
            tb.cell(2, r, "Requirement Course", _empty())
            if row[0] == "note":
                tb.cell(3, r, "Requirement Course", _cellp(row[1], [(row[2], None)]), cs=3)
                continue
            _, code, title_runs, cr = row
            any_var = any_var or cr.startswith("V")
            for txt, cs in title_runs:
                if cs == "Superscript":
                    used.update(int(x) for x in txt.split(","))
            tb.cell(3, r, "Requirement Course", _cellp("Requirement Course", [(code, "Course Code" if code != "\u2014" else None)]))
            tb.cell(4, r, "Requirement Course", _cellp("Requirement Course", title_runs))
            tb.cell(5, r, "Requirement Credits", _cellp("Requirement Credits", [(cr, None)]))
        out.append(f'<ParagraphStyleRange AppliedParagraphStyle="{_ps(F + "Requirement Table")}">'
                   f'<CharacterStyleRange AppliedCharacterStyle="{NOSTYLE}">{tb.xml(n)}<Br /></CharacterStyleRange></ParagraphStyleRange>')
    out.append(_para("Program Total", [("Total credit hours\x00RIGHTTAB\x00" + _cr(p.get("stated_total") or total), None)]))
    notes = []
    numbered = {str(k): v for k, v in (p.get("footnotes_numbered") or {}).items()}
    for n in sorted(used):
        if n == 1:
            hrs = p.get("gened_hours")
            notes.append(f"1 General Education Hours ({_cr(hrs)})" if hrs is not None else "1 General Education Hours")
        elif str(n) in numbered:
            notes.append(f"{n} {numbered[str(n)]}")
        elif str(n) in note_text:
            notes.append(f"{n} {note_text[str(n)]}")
    if any_var:
        notes.append("V = variable credit")
    notes += list(p.get("footnotes", []))
    for i, n in enumerate(notes):
        out.append(_para(F + "Program Notes", [(n, None)], br=i < len(notes) - 1))
    if not notes:  # the story's last paragraph takes no return
        out[-1] = out[-1].replace("<Br /></CharacterStyleRange></ParagraphStyleRange>", "</CharacterStyleRange></ParagraphStyleRange>")
    return "".join(out), total


# ------------------------------------------------------------------ course story
def course_story_xml(courses: list[Course], prefixes: dict) -> str:
    blocks = course_blocks(courses, prefixes)
    out = []
    for i, (_kind, style, runs) in enumerate(blocks):
        out.append(_para(style, runs, br=i < len(blocks) - 1))
    return "".join(out)


# ------------------------------------------------------------------ the fill
def fill(template: Path, out_path: Path, courses: list[Course], prefixes: dict, programs: list[dict],
         note_text: dict | None = None, keep_template_descriptions: bool = False) -> dict:
    from .book import NOTE_TEXT
    note_text = {**NOTE_TEXT, **(note_text or {})}
    by_code = {c.code: c for c in courses}
    progs = {p["code"]: p for p in programs if p.get("terms")}
    report = {"courses": 0, "filled": [], "kept": [], "no_program": [], "no_page": [], "issues": []}
    zin = zipfile.ZipFile(template)
    stories = {}
    for name in zin.namelist():
        if name.startswith("Stories/"):
            stories[name] = zin.read(name).decode("utf-8")
    new = {}
    for name, xml in stories.items():
        spans = top_paras(xml)
        if not spans:
            continue
        paras = [xml[a:b] for a, b in spans]
        styles = [_style_of(x) for x in paras]
        sid = re.search(r'<Story Self="([^"]+)"', xml).group(1)
        head_end, tail_start = spans[0][0], spans[-1][1]
        # Course Information: keep the kicker and title, replace the rest
        if "Section Title" in styles and _text(paras[styles.index("Section Title")]).strip() == "Course Information":
            keep = paras[: styles.index("Section Title") + 1]
            body = course_story_xml(courses, prefixes)
            new[name] = xml[:head_end] + "".join(keep) + body + xml[tail_start:]
            report["courses"] = len(courses)
            continue
        # program page body
        if "Feature Pages:Degree Detail" in styles:
            detail = _text(paras[styles.index("Feature Pages:Degree Detail")])
            m = re.match(r"\s*([A-Z0-9]+ [A-Z]\d{3})", detail)
            code = m.group(1) if m else None
            p = progs.get(code)
            if not p:
                report["no_program"].append((code or detail.strip()[:40], sid))
                continue
            keep_desc = None
            if keep_template_descriptions or not (p.get("description") or "").strip():
                keep_desc = "\n\n".join(_text(x).strip() for x, s in zip(paras, styles)
                                        if s in ("Feature Pages:Program Description", "Placeholder"))
            body, _total = program_story(sid, p, by_code, keep_desc, note_text)
            new[name] = xml[:head_end] + body + xml[tail_start:]
            report["filled"].append(code)
    for code in sorted(set(progs) - set(report["filled"])):
        report["no_page"].append((code, progs[code]["title"]))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w") as zout:
        for item in zin.infolist():
            data = new[item.filename].encode("utf-8") if item.filename in new else zin.read(item.filename)
            ct = zipfile.ZIP_STORED if item.filename == "mimetype" else zipfile.ZIP_DEFLATED
            zout.writestr(item, data, compress_type=ct)
    report["path"] = out_path
    return report
