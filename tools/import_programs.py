"""Turn the program outlines in a draft catalog (pandoc Markdown of the Word file) into content/programs/*.json.

Used by tools/import_draft.py. Each outline becomes a program file that lists course codes only, so titles and
credits come from FileMaker and the build report flags any course or total that doesn't match.
"""
from __future__ import annotations

import html
import re

TITLE_RE = re.compile(r"^\*{1,3}(.+?\(([A-Z][A-Z0-9]*)\s+([DC])\s*(\d{3})\))\s*\*{1,3}\s*$")


class _Title:
    @staticmethod
    def match(line: str):
        return TITLE_RE.match(re.sub(r"</?span[^>]*>", "", line).strip())


TITLE = _Title()
TERM_RE = re.compile(r"^(.+?)\s+Credit Hours\s+([\d.]+)$")


class _Term:
    @staticmethod
    def match(raw: str):
        if "**" not in raw:
            return None
        return TERM_RE.match(re.sub(r"\s+", " ", re.sub(r"</?u>|\*", "", raw)).strip())

    @staticmethod
    def search(text: str):
        return any(_Term.match(ln) for ln in text.splitlines())


TERM = _Term()
TOTAL = re.compile(r"Total Credit Hours\s+([\d.]+)")
CREDIT = re.compile(r"\s+(V?\d+(?:\.\d+)?)$")
COURSE = re.compile(r"^([A-Z]{3,4})\s?(\d{4})\b\s*(.*)$")
AWARDS = [("Associate in Applied Science Degree", "Associate in Applied Science"),
          ("Associate in Applied Science", "Associate in Applied Science"),
          ("Associate Degree", "Associate in Applied Science"), ("Certificate", "Certificate")]
SUP1 = ("<sup>1</sup>", "¹")


def _clean(s: str) -> str:
    s = s.replace("<sup>1</sup>", "¹").replace("<sup>2</sup>", "²")
    s = re.sub(r"</?(u|span|sup|em|strong)[^>]*>", "", s)
    s = re.sub(r"\\([*\\.\-#&()\[\]])", r"\1", s)
    s = s.replace("**", "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def _title_award(full: str) -> tuple[str, str]:
    t = re.sub(r"\s*\([^)]*\)\s*$", "", full).strip()
    for words, award in AWARDS:
        m = re.search(re.escape(words), t, flags=re.I)
        if m:
            name = (t[:m.start()] + t[m.end():]).strip(" -–,")
            return name or t, award
    return t, "Certificate" if " C" in full else "Associate in Applied Science"


def _campuses(table: str) -> list[str]:
    marked = re.findall(r"<li>\s*<p>\s*(FCC|LTC|OCC|WVC)\s*</p>", table)
    return marked


def _item(text: str) -> dict | None:
    m = CREDIT.search(text)
    if not m:
        return None
    cr, body = m.group(1), text[:m.start()].strip()
    gened, diversity = "¹" in body, "*" in body
    body = body.replace("¹", "").replace("²", "").replace("*", "").strip()
    c = COURSE.match(body)
    hours = float(cr.lstrip("V"))
    item = {"course": f"{c.group(1)} {c.group(2)}", "hours": hours} if c else {"label": body, "credits": hours}
    if gened:
        item["gened"] = True
    if diversity:
        item["diversity"] = True
    return item


def parse(section_md: str, group: str, registry: dict | None = None) -> tuple[list[dict], str]:
    """Returns (programs, the section's Markdown with the parsed outlines removed)."""
    lines = section_md.splitlines()
    starts = [i for i, ln in enumerate(lines) if TITLE.match(ln.strip())]
    programs, keep, prev_end = [], [], 0
    for n, s in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        block = lines[s:end]
        prog, used = _parse_block(block, group)
        if prog is not None and registry:
            reg = registry.get(prog["code"].split()[-1])
            if reg:
                if not prog["campuses"]:
                    prog["campuses"] = reg["campuses"].split()
                bad = (not prog["title"] or len(prog["title"]) < 6 or prog["title"].lower().startswith(("in ", "associate", "degree")))
                if bad:
                    prog["title"] = re.sub(r"\s*\([A-Z]+\)\s*$", "", reg["title"]).strip()
        if prog is None:
            continue  # a heading with a code but no outline (e.g. a program introduction): stays as text
        keep.extend(lines[prev_end:s])
        keep.extend(block[used:])  # text after the outline (narrative between programs) stays
        prev_end = end
        programs.append(prog)
    keep.extend(lines[prev_end:])
    return programs, "\n".join(keep)


def _parse_block(block: list[str], group: str):
    m = TITLE.match(block[0].strip())
    full = _clean(m.group(1)).strip("* ")
    code = f"{m.group(2)} {m.group(3)}{m.group(4)}"
    title, award = _title_award(full)
    text = "\n".join(block[1:])
    if not TERM.search(text) and "Credit Hours" not in text:
        return None, 0
    camp_tbl = re.search(r"<table.*?</table>", text, flags=re.S)
    campuses = _campuses(camp_tbl.group(0)) if camp_tbl else []
    body = re.sub(r"<table.*?</table>", "", text, flags=re.S)
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    desc, terms, total, notes, electives, gened_hours = [], [], None, [], [], None
    cur, pending, pending_or, mode, consumed_paras = None, "", False, "desc", 0
    for p in paras:
        consumed_paras += 1
        raw = " ".join(p.splitlines())
        tt = TOTAL.search(_clean(raw))
        if tt and raw.lstrip().startswith("**"):
            total = float(tt.group(1)); mode = "notes"; continue
        tm = TERM.match(raw)
        if tm:
            cur = {"name": _clean(tm.group(1)), "items": []}
            terms.append(cur); mode = "term"; pending = ""; continue
        tt = TOTAL.search(_clean(raw))
        if tt and raw.lstrip().startswith("**"):
            total = float(tt.group(1)); mode = "notes"; continue
        if re.search(r"Recommended Electives|Elective Options|Electives\b", _clean(raw)) and raw.lstrip().startswith("**") and mode in ("notes", "term"):
            mode = "electives"; continue
        clean = _clean(raw)
        if mode == "desc":
            if clean and not clean.startswith("I DON"):
                desc.append(clean)
            continue
        if mode == "notes":
            gh = re.search(r"General Education Hours\s*\((\d+(?:\.\d+)?)\)", clean)
            if gh:
                gened_hours = float(gh.group(1))
            elif clean and not clean.startswith("¹") and not re.match(r"^\*?This course satisfies the IECC human diversity", clean):
                heading_like = raw.lstrip().startswith(("**", "#", "<")) or TITLE.match(raw.strip())
                if len(clean) < 250 and not heading_like:
                    notes.append(clean)
                else:
                    consumed_paras -= 1
                    break
            continue
        # term / electives lines: join until a line ends with a credit value; "OR" joins two courses
        line = (pending + " " + clean).strip() if pending else clean
        is_or = bool(re.search(r"\bOR\s*$", line))
        if is_or:
            line = re.sub(r"\s*\bOR\s*$", "", line)
        it = _item(line)
        if it is None and not is_or:
            pending = line
            continue
        if it is None and is_or:
            c = COURSE.match(line.replace("¹", "").replace("*", ""))
            it = {"course": f"{c.group(1)} {c.group(2)}"} if c else {"label": line, "credits": 0}
        pending = ""
        target = cur["items"] if mode == "term" else electives
        if pending_or and target:
            prev = target.pop()
            flags = {f: True for f in ("gened", "diversity") if prev.get(f) or it.get(f)}
            if ("course" in prev or "any" in prev) and "course" in it:
                it = {"any": (prev.get("any") or [prev["course"]]) + [it["course"]], **flags}
            else:  # a course OR an elective slot (or two slots): one slot, worded with both choices
                def words(x):
                    return x.get("label") or " or ".join(x.get("any") or [x.get("course", "")])
                credits = it.get("credits", it.get("hours", prev.get("credits", prev.get("hours", 0))))
                it = {"label": f"{words(prev)} or {words(it)}", "credits": credits, **flags}
        target.append(it)
        pending_or = is_or
    if not terms:
        return None, 0
    prog = {"title": title, "award": award, "code": code, "group": group, "campuses": campuses,
            "stated_total": total, "description": " ".join(desc[:3]), "terms": terms}
    if gened_hours is not None:
        prog["gened_hours"] = gened_hours
    if notes:
        prog["footnotes"] = notes
    if electives:
        prog["option_groups"] = {"title": "Recommended Electives", "groups": [{"name": "", "items": electives}]}
    prog["_source"] = "Imported from the 2027-2028 draft catalog. List course codes only; titles and credits come from FileMaker."
    # where the outline ends: the first paragraph not consumed (narrative that follows) starts there
    if consumed_paras >= len(paras):
        return prog, len(block)
    first = paras[consumed_paras].splitlines()[0]
    used = next((i for i, ln in enumerate(block) if i > 0 and ln == first), len(block))
    return prog, used
