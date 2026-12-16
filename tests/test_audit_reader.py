"""The optional research edition should work from disk without executing third-party content."""

import re
from html.parser import HTMLParser
import pytest
from studio.project import ROOT, read
from research.audit import inventory

BASE = ROOT / "research/audit"


def test_alternative_index_covers_only_projects_with_source_work():
    records = inventory.inputs()
    extra = read(BASE / "additional.json")["entries"]
    covered = {r["repo"].lower() for r in records["files"]}
    requested = {r["name"].lower() for r in records["entries"]}
    assert len(extra) == 35
    assert {r["name"].lower() for r in extra} == covered - requested - {"caydengu/pika-studio"}
    for row in extra:
        assert row["action"] and row["category"]
        assert "github.com/" + row["name"] + "/blob/" in (BASE / row["detail"]).read_text()


def edition():
    pytest.importorskip("markdown_it")
    from research.audit import publish

    return publish


def test_article_parser_keeps_tables_anchors_and_citations_and_neutralizes_markup():
    pub = edition()
    sample = """# Read me

## Same key

| first | second |
|---|---|
| [room](SIGNAL.md#where-the-clock-was-wrong) | value |

## Same key

<script>outside()</script>
![outside](https://example.org/a.png)
[live](javascript:alert(1))
[workflow](../../docs/HISTORY.md)

[code](../../studio/board.py)
"""
    markup = pub.chapter(BASE / "README.md", sample, pub.documents())
    assert "<table" in markup and 'id="read-audit-readme--same-key-1"' in markup
    assert 'href="#read-audit-signal--where-the-clock-was-wrong"' in markup
    assert 'href="#read-docs-history"' in markup
    assert "/studio/board.py" in markup and "/blob/" in markup
    assert "<script" not in markup and "<img" not in markup and 'href="javascript:' not in markup
    assert str(ROOT) not in markup


def test_standalone_without_review_is_usable_and_has_no_dangling_interactions():
    pub = edition()
    html = pub.build()
    assert "file://" not in html and "Review/Cut-Review.html" not in html
    assert "storyboard-archival-finder" in html and "2132724847721771439" in html
    assert 'id="read-audit-readme"' in html
    assert not re.search(r'<(?:script|link|iframe|img)[^>]+(?:src|href)="https?://', html)
    ids, refs = [], set()

    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            values = dict(attrs)
            if "id" in values:
                ids.append(values["id"])
            if values.get("href", "").startswith("#"):
                refs.add(values["href"][1:])

    Links().feed(html)
    assert len(ids) == len(set(ids))
    assert not refs - set(ids)
    assert not re.search(r"@@[A-Z_]+@@", html)
    assert len(pub.documents()) >= 25


def test_stale_review_cannot_lend_its_pictures(tmp_path):
    pub = edition()
    (tmp_path / "SHA256SUMS").write_text("0" * 64 + "  index.html\n")
    (tmp_path / "index.html").write_text("not the project")
    with pytest.raises(ValueError):
        pub.build(tmp_path)


def test_exclusive_output(tmp_path):
    pub = edition()
    dest = tmp_path / "index.html"
    dest.write_text("prior")
    with pytest.raises((ValueError, SystemExit, FileExistsError)):
        pub.write(dest, "new")
    assert dest.read_text() == "prior"


def test_offline_copies_match_the_original_cut_sheet(monkeypatch, tmp_path):
    pub = edition()
    samples = pub.samples(None)
    assert set(samples) == {486, 487, 699, 700, 1083, 1084}
    from shutil import copytree, copy

    copytree(pub.BASE / "plates", tmp_path / "plates")
    copy(pub.BASE / "pilot.json", tmp_path)
    (tmp_path / "plates/f700.jpg").write_bytes(b"corrupt")
    monkeypatch.setattr(pub, "BASE", tmp_path)
    with pytest.raises(ValueError, match="700"):
        pub.samples(None)
