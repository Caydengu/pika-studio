"""Check a pair of portable PNGs, the matching render record and the exported sheet."""

from base64 import b64decode
import json
import re
import cv2
import numpy as np
import pytest

from studio import material_sheet as sheet, material_stats as stats
from studio.project import digest, write, read

NOTES = [
    ["test", "detail", "Location", "Two views", "Compare the sky.", "Changing one value.", [70, 45]]
]


def setup_pair(p):
    f = p / "camera.blend"
    f.write_bytes(b"camera")
    log = p / "render.log"
    desc = dict(
        source_sha256=digest(f),
        script_sha256=digest(sheet.STUDY),
        version="test",
        materials={},
        samples=40,
        percent=50,
        views={
            "test": dict(
                transform="AgX",
                look="AgX - Medium High Contrast",
                seed=1943,
                size=[320, 160],
                camera=dict(
                    matrix=[1, 0, 0, 3, 0, 1, 0, 3, 0, 0, 1, 4, 0, 0, 0, 1],
                    name="Lens",
                    lens=80,
                    fstop=2.8,
                ),
            )
        },
        renders={},
    )
    for i, tag in enumerate(("finished", "detail")):
        name = "test-" + tag
        plate = p / (name + ".png")
        arr = np.zeros((160, 320, 3), np.uint16)
        arr[:, :, i * 2] = 0xFFFF
        assert cv2.imwrite(str(plate), arr)
        desc["renders"][name] = dict(
            view="test", test=tag, changes=[["one", "socket", 0.0]] if i else [], sha256=digest(plate)
        )
    record(p, desc)
    return f, log


def record(p, desc):
    write(p / "study.json", desc)
    (p / "render.log").write_text(
        "".join("PIKA STUDY " + k + " " + json.dumps(v) + "\n" for k, v in desc["renders"].items())
    )


def test_lossless(tmp_path):
    f, log = setup_pair(tmp_path)
    rec, shots = sheet.assemble(f, tmp_path, log, NOTES)
    for key, raw in shots.items():
        assert b64decode(raw.split(",")[1]) == (tmp_path / (key + ".png")).read_bytes()
    page = sheet.save(tmp_path / "folio.html", NOTES, rec, shots)
    html = page.read_text()
    assert "Light on the Atlantic" in html and "@@" not in html
    assert read(page.with_suffix(".json")) == rec
    assert stats.measure(page)["results"]["test-detail"] == {"mean": 170.0, "p99": 170.0}
    with pytest.raises(ValueError, match="unused"):
        sheet.save(page, NOTES, rec, shots)
    assert not re.search(r"<(?:link|img|script) [^>]*(?:href|src)=.https?", html)


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "changed",
        "camera",
        "dimensions",
        "log",
        "repeat",
        "fatal",
        "pair",
        "pose",
        "seed",
        "generator",
    ],
)
def test_refuses_mismatch(tmp_path, case):
    blend, log = setup_pair(tmp_path)
    report = read(tmp_path / "study.json")
    if case == "missing":
        del report["renders"]["test-detail"]
    if case == "changed":
        (tmp_path / "test-finished.png").write_bytes(b"new")
    if case == "camera":
        blend.write_bytes(b"other file")
    if case == "dimensions":
        report["views"]["test"]["size"][0] = 1000
    if case == "seed":
        report["views"]["test"]["seed"] = 333
    if case == "generator":
        report["script_sha256"] = "0" * 64
    if case == "pose":
        report["views"]["test"]["camera"]["matrix"][3:12:4] = [0] * 3
    if case == "pair":
        f = tmp_path / "test-detail.png"
        f.write_bytes((tmp_path / "test-finished.png").read_bytes())
        report["renders"]["test-detail"]["sha256"] = digest(f)
    record(tmp_path, report)
    if case == "log":
        log.write_text("")
    if case == "repeat":
        log.write_text(log.read_text() * 2)
    if case == "fatal":
        log.write_text(log.read_text() + "Cycles: Out of SVM stack space\n")
    with pytest.raises(ValueError):
        sheet.assemble(blend, tmp_path, log, NOTES)


@pytest.mark.parametrize("wrong", ["../outside", "finished", "test-2", ""])
def test_names(wrong):
    row = list(NOTES[0])
    row[1] = wrong
    with pytest.raises(ValueError):
        sheet.validate([row])
    with pytest.raises(ValueError):
        sheet.validate(NOTES * 2)
    assert len(sheet.validate(read(sheet.COPY))) == 10


def test_pair_metadata_change(tmp_path):
    f, log = setup_pair(tmp_path)
    record, images = sheet.assemble(f, tmp_path, log, NOTES)
    images["test-detail"] = images["test-finished"]
    out = sheet.save(tmp_path / "other.html", NOTES, record, images)
    with pytest.raises(ValueError, match="pixels"):
        stats.measure(out)
    write(out.with_suffix(".json"), {})
    with pytest.raises(ValueError, match="differ"):
        stats.measure(out)
