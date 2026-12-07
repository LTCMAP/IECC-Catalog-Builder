"""Where catalog text comes from: content/sources/source-map.csv.

Each row names a piece of the catalog (by heading) and where its text is kept: a page on iecc.edu (a Drupal
node, and which part of it), FileMaker, a Board policy, or text written only for the catalog.

For rows with check=yes, every build reads that part of the live page and compares it with the copy saved in
content/sources/web/<id>.md the last time someone reviewed it. If the website has changed, the build report says
so, so the catalog text can be updated. Run build.py with --update-web-sources after reviewing, to save the new
copies. A section file can also take a saved copy as-is with a line containing only {{web <id>}}.

Which part of a page (the "part" column; several, separated by ";"):
  all                       the page's main content
  body:1   body:2,3   body:last          numbered "body sections" (paragraphs of text), in page order
  accordion:3   accordion:1-2            numbered accordion items, counted across the page
  accordion:Academic Calendar {year}     the accordion item with that title ({year} = the catalog year)
  paragraphs:1-2   paragraphs:2..-2      then keep only those paragraphs (negative counts from the end)
  until:7/1/2022                         then stop at the first paragraph containing that text
  heading:Transfer Students              then keep that heading and what follows it, up to the next heading of its level
"""
from __future__ import annotations

import csv
import difflib
import hashlib
import html
import re
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

DEFAULT_BASE = "https://iecc.edu"
COLUMNS = ["id", "section", "heading", "source", "policy", "node", "url", "part", "check", "matches_web", "notes"]
SOURCE_LABELS = {"web": "Website", "policy+web": "Board policy + website", "policy": "Board policy",
                 "filemaker": "FileMaker", "written": "Written for the catalog", "note": "Note"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "dt", "dd", "blockquote", "pre", "caption"}


# ---------------------------------------------------------------- a small HTML tree (standard library only)
class Node:
    __slots__ = ("tag", "attrs", "kids", "parent")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.kids, self.parent = tag, dict(attrs or {}), [], parent

    @property
    def classes(self):
        return (self.attrs.get("class") or "").split()

    def has(self, cls):
        return cls in self.classes

    def iter(self):
        for k in self.kids:
            if isinstance(k, Node):
                yield k
                yield from k.iter()

    def find(self, cls):
        return next((n for n in self.iter() if n.has(cls)), None)

    def find_all(self, cls):
        return [n for n in self.iter() if n.has(cls)]

    def closest(self, cls):
        p = self.parent
        while p is not None:
            if isinstance(p, Node) and p.has(cls):
                return p
            p = p.parent
        return None


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def parse_html(text: str) -> Node:
    b = _TreeBuilder()
    b.feed(text)
    b.close()
    return b.root


# ---------------------------------------------------------------- HTML -> plain text blocks
def blocks(node: Node) -> list[str]:
    """Paragraph-level text, links reduced to their words (the catalog is print). Headings start with '#'."""
    out, buf = [], []

    def flush(prefix=""):
        t = re.sub(r"\s+", " ", "".join(buf)).strip()
        buf.clear()
        if t:
            out.append(prefix + t)

    def walk(n):
        for k in n.kids:
            if isinstance(k, str):
                buf.append(k)
                continue
            if k.tag in ("script", "style", "noscript", "button") or k.has("sr-only") or k.has("visually-hidden"):
                continue
            if k.tag == "br":
                buf.append(" ")
                continue
            if k.tag in ("td", "th"):
                walk(k)
                buf.append(" | ")
                continue
            if k.tag in BLOCK or k.tag in ("div", "section", "ul", "ol", "table", "tbody", "thead"):
                flush()
                walk(k)
                prefix = "#" * int(k.tag[1]) + " " if re.fullmatch(r"h[1-6]", k.tag) else ("- " if k.tag == "li" else "")
                flush(prefix)
                continue
            walk(k)

    walk(node)
    flush()
    return [re.sub(r"\s*\|\s*$", "", b) for b in out]


# ---------------------------------------------------------------- page structure
def _inside(node: Node, container: Node) -> bool:
    p = node
    while p is not None:
        if p is container:
            return True
        p = p.parent
    return False


def page_parts(root: Node) -> dict:
    """Body sections and accordion items of a Drupal page, in page order.

    Ordinary pages keep their text in a paragraph section; program pages (…?page_num=1) in a page section."""
    sec = (root.find("field-paragraph-section") or root.find("field--name-field-page-section") or root.find("program-page")
           or next((n for n in root.iter() if n.tag == "main"), None) or root.find("region-content") or root)
    def top_level(p):
        anc = p.closest("paragraph")
        return anc is None or not _inside(anc, sec)
    top = [p for p in sec.find_all("paragraph") if top_level(p)]
    body = [p for p in top if p.has("paragraph-body") or p.has("paragraph-columns") or p.has("paragraph-cards")] or [sec]
    acc = []
    for grp in (p for p in top if p.has("paragraph-accordions")):
        for item in grp.find_all("paragraph-accordion"):
            t = item.find("field--name-field-title")
            acc.append((" ".join(blocks(t)) if t else "", item.find("field--name-field-body") or item))
    return {"main": sec, "body": body, "accordions": acc}


def _numbers(spec: str, n: int) -> list[int]:
    picks = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if chunk == "last":
            picks.append(n)
        elif "-" in chunk and not chunk.startswith("-"):
            a, b = chunk.split("-", 1)
            picks.extend(range(int(a), int(b) + 1))
        elif chunk:
            picks.append(int(chunk))
    return picks


def _norm_title(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[‐-―–—-]", "-", s)).strip().lower()


def extract(page_html: str, part: str, year: str = "") -> tuple[list[str] | None, str]:
    """Returns (text blocks, problem). part as described at the top of this file."""
    root = parse_html(page_html)
    pp = page_parts(root)
    got: list[str] | None = None
    for step in [s.strip() for s in (part or "all").split(";") if s.strip()]:
        kind, _, arg = step.partition(":")
        kind, arg = kind.strip().lower(), arg.strip()
        if kind == "all":
            got = blocks(pp["main"])
        elif kind == "body":
            idx = _numbers(arg, len(pp["body"]))
            if not idx or max(idx) > len(pp["body"]) or min(idx) < 1:
                return None, f"the page has {len(pp['body'])} body section(s), not {arg}"
            got = [b for i in idx for b in blocks(pp["body"][i - 1])]
        elif kind == "accordion":
            if re.fullmatch(r"[\d,\s\-]+|last", arg):
                idx = _numbers(arg, len(pp["accordions"]))
                if not idx or max(idx) > len(pp["accordions"]) or min(idx) < 1:
                    return None, f"the page has {len(pp['accordions'])} accordion item(s), not {arg}"
                got = [b for i in idx for b in [f"## {pp['accordions'][i - 1][0]}"] + blocks(pp["accordions"][i - 1][1])]
            else:
                want = _norm_title(arg.replace("{year}", year))
                hit = next((a for a in pp["accordions"] if _norm_title(a[0]) == want), None)
                if hit is None:
                    return None, f"no accordion titled “{arg.replace('{year}', year)}” on the page"
                got = [f"## {hit[0]}"] + blocks(hit[1])
        elif kind == "paragraphs":
            got = got if got is not None else blocks(pp["main"])
            if ".." in arg:
                a, b = (int(x) for x in arg.split(".."))
                got = got[a - 1: (b + 1) or None] if b < 0 else got[a - 1: b]
            else:
                idx = _numbers(arg, len(got))
                got = [got[i - 1] for i in idx if 0 < i <= len(got)]
        elif kind == "heading":
            got = got if got is not None else blocks(pp["main"])
            start = next((i for i, b in enumerate(got) if b.startswith("#") and arg.lower() in b.lower()), None)
            if start is None:
                return None, f"no heading “{arg}” on the page"
            lvl = len(got[start]) - len(got[start].lstrip("#"))
            end = next((j for j in range(start + 1, len(got)) if got[j].startswith("#") and len(got[j]) - len(got[j].lstrip("#")) <= lvl), len(got))
            got = got[start:end]
        elif kind == "until":
            got = got if got is not None else blocks(pp["main"])
            cut = next((i for i, b in enumerate(got) if arg.lower() in b.lower()), None)
            if cut is None:
                return None, f"“{arg}” isn't on the page any more"
            got = got[:cut]
        else:
            return None, f"unknown part “{step}”"
    if got is None:
        got = blocks(pp["main"])
    return got, ""


# ---------------------------------------------------------------- the source map
def load_map(content_dir: Path) -> list[dict]:
    f = content_dir / "sources" / "source-map.csv"
    if not f.exists():
        return []
    with f.open(encoding="utf-8-sig") as fh:
        return [r for r in csv.DictReader(fh) if (r.get("id") or "").strip()]


def page_url(row: dict, base: str = DEFAULT_BASE) -> str:
    if row.get("url"):
        return row["url"].replace("&amp;", "&")
    return f"{base.rstrip('/')}/node/{row['node']}" if row.get("node") else ""


def _fetch(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "IECC-Catalog-Builder (+https://github.com/LTCMAP/IECC-Catalog-Builder)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _digest(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]


def _saved_path(content_dir: Path, rid: str) -> Path:
    return content_dir / "sources" / "web" / f"{rid}.md"


def read_saved(content_dir: Path, rid: str) -> list[str] | None:
    f = _saved_path(content_dir, rid)
    if not f.exists():
        return None
    return [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("<!--")]


def save_copy(content_dir: Path, row: dict, url: str, lines: list[str]) -> None:
    f = _saved_path(content_dir, row["id"])
    f.parent.mkdir(parents=True, exist_ok=True)
    head = f"<!-- {row['heading']} | {url} | part: {row.get('part') or 'all'} | saved {date.today().isoformat()} -->"
    f.write_text(head + "\n\n" + "\n\n".join(lines) + "\n", encoding="utf-8")


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9$%.]+", s.lower())


def catalog_text(content_dir: Path, sections: dict, heading: str, section_id: str) -> str | None:
    """The catalog text under a heading (up to the next heading of the same or higher level)."""
    name = sections.get(section_id)
    files = [content_dir / name] if name else []
    files += [p for p in sorted((content_dir / "sections").glob("*.md")) if not name or p != content_dir / name]
    key = _norm_title(re.sub(r"^(Appendix|[A-Za-z ]+):\s*", "", heading) if ":" in heading else heading)
    key = re.sub(r"\s*\(\d{3}\.\d+[^)]*\)", "", key).strip()
    for f in files:
        if not f.exists():
            continue
        lines = f.read_text(encoding="utf-8").splitlines()
        for i, ln in enumerate(lines):
            m = re.match(r"^(#+)\s+(.*)", ln)
            if m and key and key in re.sub(r"\s*\(\d{3}\.\d+[^)]*\)", "", _norm_title(m.group(2))):
                lvl, body = len(m.group(1)), []
                for nxt in lines[i + 1:]:
                    m2 = re.match(r"^(#+)\s", nxt)
                    if m2 and len(m2.group(1)) <= lvl:
                        break
                    body.append(nxt)
                return "\n".join(body)
    return None


def check(content_dir: Path, cat: dict, update: bool = False, base: str = DEFAULT_BASE, fetch=_fetch) -> tuple[list, list]:
    """Returns (issues, rows for the report). Issues are (severity, rule, code, message) tuples."""
    rows = load_map(content_dir)
    if not rows:
        return [], []
    year = re.sub(r"[‐-―–—]", "-", cat.get("year", ""))
    sections = {s["id"]: s["text"] for s in cat.get("sections", []) if s.get("text")}
    pages, failed, issues, table, unsaved = {}, {}, [], [], 0
    for r in rows:
        url = page_url(r, base)
        entry = {**r, "url": url, "status": "", "similarity": None}
        if (r.get("check") or "").lower() != "yes" or not url:
            table.append(entry)
            continue
        if url not in pages and url not in failed:
            try:
                pages[url] = fetch(url)
            except Exception as e:  # offline, blocked, timeout, 404
                failed[url] = e.__class__.__name__
                issues.append(("warning", "Website source unreachable", f"Node {r['node']}" if r.get("node") else url,
                               f"Couldn't read {url} ({failed[url]}). Catalog text that comes from this page wasn't checked."))
        if url in failed:
            entry["status"] = "unreachable"
            table.append(entry)
            continue
        live, problem = extract(pages[url], r.get("part", ""), year)
        if live is None:
            entry["status"] = "not found"
            issues.append(("warning", "Website source not found", r["id"],
                           f"{r['heading']}: {problem} ({url}). The page may have been rearranged; update the part in source-map.csv."))
            table.append(entry)
            continue
        saved = read_saved(content_dir, r["id"])
        if update:
            save_copy(content_dir, r, url, live)
            entry["status"] = "saved"
        elif saved is None:
            unsaved += 1
            entry["status"] = "no saved copy"
        elif _digest(saved) != _digest(live):
            sm = difflib.SequenceMatcher(None, saved, live)
            add = sum(j2 - j1 for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("insert", "replace"))
            rem = sum(i2 - i1 for op, i1, i2, j1, j2 in sm.get_opcodes() if op in ("delete", "replace"))
            entry["status"] = "changed"
            issues.append(("warning", "Website text changed", r["id"],
                           f"{r['heading']} ({url}): {add} paragraph(s) new or edited, {rem} removed since the copy saved "
                           f"in sources/web/{r['id']}.md. Update the catalog text if needed, then run with --update-web-sources."))
        else:
            entry["status"] = "unchanged"
        cat_txt = catalog_text(content_dir, sections, r["heading"], r.get("section", ""))
        if cat_txt is not None:
            a, b = _words(cat_txt), _words(" ".join(live))
            if a and b:
                entry["similarity"] = round(100 * difflib.SequenceMatcher(None, a, b, autojunk=False).ratio())
        table.append(entry)
    if unsaved:
        issues.append(("info", "Website sources not saved yet", "sources/web",
                       f"{unsaved} website source(s) have no saved copy to compare against. Run the builder once with "
                       f"--update-web-sources to save them; later builds will flag any change on the website."))
    if update:
        n = sum(1 for t in table if t["status"] == "saved")
        issues.append(("info", "Website sources saved", "sources/web", f"Saved {n} website source(s) to content/sources/web/."))
    return issues, table


def expand(text: str, content_dir: Path, issues: list | None = None, where: str = "") -> str:
    """{{web <id>}} on a line of its own -> the saved copy of that website source."""
    def sub(m):
        rid = m.group(1)
        saved = read_saved(content_dir, rid)
        if saved is None:
            if issues is not None:
                issues.append(("error", "Missing website source", where or rid,
                               f"{{{{web {rid}}}}} has no saved copy. Run with --update-web-sources, or check the id in source-map.csv."))
            return ""
        return "\n\n".join(saved)
    return re.sub(r"^\{\{web ([a-z0-9\-]+)\}\}\s*$", sub, text, flags=re.M)


def report_html(table: list) -> str:
    """The 'Where catalog text comes from' section of report.html."""
    if not table:
        return ""
    esc = html.escape
    order = ["changed", "not found", "unreachable", "no saved copy", "saved", "unchanged", ""]
    label = {"changed": "Website changed", "not found": "Not found on page", "unreachable": "Couldn't reach",
             "no saved copy": "Not saved yet", "saved": "Saved", "unchanged": "No change", "": ""}
    rows = []
    for t in sorted(table, key=lambda t: (order.index(t["status"]) if t["status"] in order else 9)):
        link = (f"<a href='{esc(t['url'])}'>Node {esc(t['node'])}</a>" if t.get("node") else
                (f"<a href='{esc(t['url'])}'>page</a>" if t.get("url") else "")) if t.get("url") else ""
        where = " · ".join(x for x in [link, esc(t.get("part") or "") if t.get("url") else "",
                                        f"Policy {esc(t['policy'])}" if t.get("policy") else ""] if x)
        sim = f"{t['similarity']}%" if t.get("similarity") is not None else ""
        st = label.get(t["status"], t["status"])
        rows.append(f"<tr><td>{esc(t.get('section') or '')}</td><td><b>{esc(t['heading'])}</b></td>"
                    f"<td>{esc(SOURCE_LABELS.get(t['source'], t['source']))}</td><td>{where}</td>"
                    f"<td class='{'old' if t['status'] in ('changed', 'not found') else ''}'>{esc(st)}</td>"
                    f"<td>{sim}</td><td class='muted'>{esc(t.get('notes') or '')}</td></tr>")
    return ("<h2>Where catalog text comes from</h2><p class='muted'>From content/sources/source-map.csv. Website parts are "
            "read on every build and compared with the copy saved at the last review. “Catalog vs. website” is how much "
            "of the catalog’s wording matches the live page.</p><details><summary><b>All sources</b><span class='n'>"
            f"{len(table)}</span></summary><table><thead><tr><th>Section</th><th>Catalog text</th><th>Source</th><th>Where</th>"
            "<th>Website</th><th>Catalog vs. website</th><th>Notes</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></details>")
