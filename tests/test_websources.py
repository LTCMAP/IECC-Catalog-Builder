"""python -m pytest tests/test_websources.py  (or: python tests/test_websources.py)"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalog_builder import websources as ws  # noqa: E402

PAGE = (Path(__file__).parent / "sample-node.html").read_text(encoding="utf-8")


def test_parts():
    got, _ = ws.extract(PAGE, "body:1")
    assert got[0] == "(Consumer Information Disclosure)" and got[1].startswith("### Credit for Prior Learning")
    assert "learning experiences" in got[2] and "href" not in got[2]
    assert ws.extract(PAGE, "body:last")[0][0].startswith("### Credit for Prior Learning Procedures")
    assert ws.extract(PAGE, "body:3")[0] is None
    assert ws.extract(PAGE, "accordion:2")[0] == ["## Certifications and Licensures", "- Professional license", "- Industry certificate"]
    acc1 = ws.extract(PAGE, "accordion:1")[0]
    assert acc1[0] == "## Military Training/Experience" and "PED 1101 | 1" in acc1
    assert ws.extract(PAGE, "accordion:Academic Calendar {year}", year="2027-2028")[0][1].startswith("Fall classes")
    assert ws.extract(PAGE, "accordion:Academic Calendar {year}", year="2030-2031")[0] is None
    upto = ws.extract(PAGE, "all; until:7/1/2022")[0]
    assert upto[-1] == "Students may be eligible for credit."
    assert ws.extract(PAGE, "body:1; paragraphs:2..-2")[0][0].startswith("### Credit")
    assert ws.extract(PAGE, "body:1; paragraphs:1-2")[0][1].startswith("### ")
    assert "Search Site" not in " ".join(ws.extract(PAGE, "all")[0])
    assert ws.extract(PAGE, "all; heading:Procedures")[0][:2] == ["### Credit for Prior Learning Procedures", "The following outline the eligible learning experiences."]


def test_check_cycle():
    tmp = Path(tempfile.mkdtemp())
    try:
        (tmp / "sources").mkdir()
        (tmp / "sections").mkdir()
        (tmp / "sections" / "admission.md").write_text("## Credit for Prior Learning (500.5)\n\nIECC understands college-level knowledge is obtained from learning experiences.\n\nStudents may be eligible for credit.\n", encoding="utf-8")
        (tmp / "sources" / "source-map.csv").write_text(
            ",".join(ws.COLUMNS) + "\n"
            "credit-for-prior-learning-500-5,admission,Credit for Prior Learning (500.5),web,500.5,893,,all; until:7/1/2022,yes,partly,\n"
            "dual-credit,academic-information,Dual Credit,written,,,,,no,,Written Content\n", encoding="utf-8")
        cat = {"year": "2027–2028", "sections": [{"id": "admission", "text": "sections/admission.md"}]}
        page = {"html": PAGE}
        fetch = lambda url: page["html"]
        issues, table = ws.check(tmp, cat, fetch=fetch)
        assert [i[1] for i in issues] == ["Website sources not saved yet"]
        assert table[0]["similarity"] is not None and table[0]["similarity"] > 60
        ws.check(tmp, cat, update=True, fetch=fetch)
        assert (tmp / "sources" / "web" / "credit-for-prior-learning-500-5.md").exists()
        issues, table = ws.check(tmp, cat, fetch=fetch)
        assert issues == [] and table[0]["status"] == "unchanged"
        page["html"] = PAGE.replace("Students may be eligible for credit.", "Students may now be eligible for credit.")
        issues, table = ws.check(tmp, cat, fetch=fetch)
        assert issues[0][1] == "Website text changed" and table[0]["status"] == "changed"
        def boom(url):
            raise OSError("offline")
        issues, _ = ws.check(tmp, cat, fetch=boom)
        assert issues[0][1] == "Website source unreachable"
        txt = ws.expand("Intro\n{{web credit-for-prior-learning-500-5}}\n", tmp)
        assert "Students may be eligible for credit." in txt
        errs = []
        ws.expand("{{web nope}}\n", tmp, errs, "x.md")
        assert errs and errs[0][0] == "error"
        assert "Where catalog text comes from" in ws.report_html(table)
    finally:
        shutil.rmtree(tmp)


def test_real_map_is_valid():
    rows = ws.load_map(Path(__file__).resolve().parents[1] / "content")
    assert len(rows) > 100
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    for r in rows:
        assert r["source"] in ws.SOURCE_LABELS, r
        if r["check"] == "yes":
            assert ws.page_url(r).startswith("https://"), r


if __name__ == "__main__":
    test_parts(); test_check_cycle(); test_real_map_is_valid(); print("ok")
