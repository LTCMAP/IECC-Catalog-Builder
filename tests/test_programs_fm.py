"""FileMaker program export -> program pages with 1/2/3/4+ notes."""
from pathlib import Path

from catalog_builder import programs_fm
from catalog_builder.book import render_program
from catalog_builder.model import load_export

HERE = Path(__file__).parent


def test_program_export():
    progs, issues = programs_fm.load(HERE / "sample-program-export.xml", HERE.parent / "config")
    assert not issues and len(progs) == 1
    p = progs[0]
    first = p["terms"][0]["items"]
    assert first[0] == {"course": "ENG 1111", "hours": 3.0, "notes": [1]}
    assert first[-1]["any"] == ["PSY 1101", "SOC 1101"]      # OR row merged into the row before it
    assert p["terms"][1]["ge_hours"] == 0                    # Semester Gen Ed OverRide
    assert p["footnotes_numbered"] == {"4": "Sample program-specific footnote."}

    courses, _ = load_export(str(HERE / "sample-export.xml"))
    issues = []
    html, total = render_program(p, {c.code: c for c in courses}, issues)
    assert "<sup>4</sup> Sample program-specific footnote." in html
    assert "General Education Hours" in html
    assert 'class="note">1,3<' in html or "not in FileMaker" in html
