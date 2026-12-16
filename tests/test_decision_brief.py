"""Optional PDF edition for the history stack study."""

import pytest
from studio.project import ROOT


def test_offline_reader_and_pdf_use_the_same_studies(tmp_path):
    pdf = pytest.importorskip("pypdf")
    pytest.importorskip("reportlab")
    pytest.importorskip("fontTools")
    from research.audit import brief

    path = tmp_path / "Decision.pdf"
    brief.create(path)
    report = pdf.PdfReader(path)
    assert len(report.pages) == 8
    text = " ".join(p.extract_text() for p in report.pages)
    for expected in (
        "Blender Cycles",
        "291 of 385",
        "80-G-2411",
        "14.14",
        "OpenMontage",
        "studio.history",
        "no audience",
    ):
        assert expected in text
    assert str(ROOT) not in text and "@" + "@" not in text
    for p in report.pages:
        assert p.get("/Annots")
        for ref in p["/Annots"]:
            a = ref.get_object()
            assert a["/A"]["/URI"].startswith("https://")
            assert all(0 <= v <= 843 for v in a["/Rect"])
    with pytest.raises((FileExistsError, ValueError)):
        brief.create(path)


def test_embedded_fonts_keep_their_original_modification_times():
    """Different build times should not change the delivered PDF."""
    import io

    pdf = pytest.importorskip("pypdf")
    fonts = pytest.importorskip("fontTools.ttLib")
    source = ROOT / "assets/fonts"
    allowed = {
        fonts.TTFont(f, recalcTimestamp=False)["head"].modified
        for f in (source / "SourceSans3.ttf", source / "source-serif/SourceSerif4.ttf")
    }
    release = pdf.PdfReader(ROOT / "research/audit/History-Shorts.pdf")
    found = set()
    for page in release.pages:
        for ref in page["/Resources"]["/Font"].values():
            desc = ref.get_object().get("/FontDescriptor")
            if desc:
                data = desc.get_object()["/FontFile2"].get_data()
                found.add(fonts.TTFont(io.BytesIO(data), recalcTimestamp=False)["head"].modified)
    assert found == allowed
