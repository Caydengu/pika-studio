"""Selections are explicit, the guide is offline, and split links identify the actual bytes."""

from hashlib import sha256
import json
import subprocess

from PIL import Image
import pytest

from studio import collection
from studio.project import digest, executable, write


def example():
    return dict(
        title="North",
        kicker="Short films",
        intro="Watch the ice at sea.",
        hero="Sea.jpg",
        repository="Example/Shorts",
        tag="v1.0",
        films=[["1 second", "Cut.mp4", "On the sea.", 0, 50]],
        stills=[["Ocean", "Sea.jpg"], ["Across the bow", "Sky.png"]],
        links=[["Notes", "Notes.txt"]],
        resources=[["See sources", "docs/EVIDENCE.md#timing", "About the object."]],
        files=[
            ["Cut.mp4", "Films"],
            ["Sea.jpg", "Pictures"],
            ["Sky.png", "Pictures"],
            ["Notes.txt", "Notes"],
        ],
    )


def fixture(tmp_path, *, motion=False):
    (tmp_path / "Notes.txt").write_text("Editorial copy.")
    (tmp_path / "private.txt").write_text("Never index every file in this directory.")
    Image.new("RGB", (192, 96), "#135872").save(tmp_path / "Sea.jpg", comment=b"omit this comment")
    Image.new("RGB", (90, 160), "#ddd").save(tmp_path / "Sky.png")
    if motion:
        subprocess.run(
            [
                executable("ffmpeg"),
                "-v",
                "error",
                "-nostdin",
                "-i",
                str(tmp_path / "Sea.jpg"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "24",
                "-frames:v",
                "1",
                str(tmp_path / "Cut.mp4"),
            ],
            check=True,
        )
    else:
        (tmp_path / "Cut.mp4").write_bytes(b"Test bytes for inventory")
    return example()


def parse(path):
    page = path.read_text()
    return json.loads(page.split('id="data" type="application/json">')[1].split("</script>", 1)[0])


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("intro", ""),
        ("tag", "main/latest"),
        ("title", 32),
        ("hero", "../../clock.jpg"),
        ("films", [["North", "Cut.mp4", "A", "1", 40]]),
        ("films", [["North", "Cut.mp4", "A", -1, 40]]),
        ("films", [["North", "Cut.mp4", "A", True, 40]]),
        ("films", [["North", "Cut.mp4", "A", 0, 101]]),
        ("films", [["North", "Cut.mp4", "A", 0, True]]),
        ("films", [["North", "Cut.mp4", "A", float("nan"), 40]]),
        ("films", [["North", "Cut.mp4", "A", 10**400, 40]]),
        ("films", [["North", "Cut.mp4", "A", 1]]),
        ("repository", "github.com/a/b"),
        ("repository", "user/../repo"),
        ("repository", "a:b/project"),
        ("links", [["Read", "missing"]]),
        ("stills", [["One", "Sky.png"], ["Again", "Sky.png"]]),
        ("files", [["/etc/file", "Data"]]),
        ("files", [["folder/video.mp4", "Data"]]),
        ("files", [["Film.mp4", "Data"], ["film.MP4", "Data"]]),
        ("resources", [["One", "javascript:alert(1)", "Do not link"]]),
        ("resources", [["One", "documentation/../thing.md", "Do not link"]]),
    ],
)
def test_disallow(key, value):
    with pytest.raises(ValueError):
        collection.validate(example() | {key: value})


def test_filename_injection(tmp_path):
    plan = fixture(tmp_path)
    plan["title"] = '</script><img src="" alt="x">'
    plan["intro"] = "@@TITLE@@"
    out = tmp_path / "index.html"
    receipt = collection.export(plan, tmp_path, out)
    assert receipt["sha256"] == digest(out) and receipt["files"] == receipt["release_files"] == 4
    data = parse(out)
    assert data["title"] == plan["title"] and data["intro"] == plan["intro"]
    assert set(data["images"]) == {"Sea.jpg", "Sky.png"}
    assert all(x.startswith("data:image/jpeg;base64,") for x in data["images"].values())
    assert len(data["files"]) == 4 and not data["matched"]
    assert data["files"][1]["sha256"] == digest(tmp_path / "Sea.jpg")
    text = out.read_text()
    assert all(x not in text for x in ["private.txt", "omit this comment", str(tmp_path), plan["title"]])
    with pytest.raises(ValueError, match="fresh HTML"):
        collection.export(plan, tmp_path, out)


def test_poster(tmp_path):
    plan = fixture(tmp_path, motion=True)
    (tmp_path / "Edition.mp4").write_bytes((tmp_path / "Cut.mp4").read_bytes())
    plan["files"].append(["Edition.mp4", "Films"])
    plan["films"].append(["Second edit", "Edition.mp4", "One second", 0, 24])
    out = tmp_path / "first.html"
    collection.export(plan, tmp_path, out)
    assert parse(out)["images"]["Edition.mp4"].startswith("data:image/jpeg")
    plan["films"][-1][3] = 2
    with pytest.raises(ValueError, match="No frame"):
        collection.export(plan, tmp_path, tmp_path / "later.html")
    assert not (tmp_path / "later.html").exists()


def test_receipt_and_readback(tmp_path):
    plan = fixture(tmp_path)
    good = {name: digest(tmp_path / name) for name, _ in plan["files"]}
    out = tmp_path / "first.html"
    with pytest.raises(ValueError, match="Notes.txt"):
        collection.export(plan, tmp_path, out, good | {"Notes.txt": "a" * 64})
    assert not out.exists()
    p = tmp_path / "plan.json"
    r = tmp_path / "receipts.json"
    write(p, plan)
    write(r, good)
    collection.main([str(p), str(tmp_path), "--out", str(out), "--receipts", str(r)])
    assert parse(out)["matched"]
    assert all(x["sha256"] == good[x["name"]] for x in parse(out)["files"])


def test_byte_ranges(tmp_path):
    block = tmp_path / "Scene.zip"
    block.write_bytes(b"abcdefghijklmn")
    r = collection.inspect(block, part_size=6)
    assert r["sha256"] == digest(block)
    assert [p["size"] for p in r["parts"]] == [6, 6, 2]
    expected = {
        f"Scene.zip.{i:03}": sha256(data).hexdigest()
        for i, data in enumerate([b"abcdef", b"ghijkl", b"mn"], 1)
    }
    assert collection.compare([r], expected) == set(expected)
    with pytest.raises(ValueError, match="002"):
        collection.compare([r], expected | {"Scene.zip.002": r["sha256"]})
    with pytest.raises(ValueError, match="001"):
        collection.compare([r], {block.name: r["sha256"]})
    with pytest.raises(ValueError, match="Conflicting"):
        collection.compare([r, dict(r["parts"][0], parts=[])], None)


def test_no_dangling_links(tmp_path):
    plan = fixture(tmp_path)
    path = tmp_path / "Notes.txt"
    path.unlink()
    with pytest.raises(FileNotFoundError):
        collection.export(plan, tmp_path, tmp_path / "guide.html")
    path.symlink_to("private.txt")
    with pytest.raises(ValueError, match="regular file"):
        collection.export(plan, tmp_path, tmp_path / "guide.html")


def test_output_holds_when_file_changes(tmp_path, monkeypatch):
    plan = fixture(tmp_path)
    out = tmp_path / "guide.html"

    def overwrite(data):
        (tmp_path / "Notes.txt").write_text("new")
        return "draft"

    monkeypatch.setattr(collection, "render", overwrite)
    with pytest.raises(ValueError, match="Source changed"):
        collection.export(plan, tmp_path, out)
    assert not out.exists()


def test_cli_rejects_null_receipts(tmp_path):
    plan = fixture(tmp_path)
    p = tmp_path / "plan.json"
    r = tmp_path / "null.json"
    write(p, plan)
    write(r, None)
    with pytest.raises(SystemExit, match="2"):
        collection.main([str(p), str(tmp_path), "--out", str(tmp_path / "x.html"), "--receipts", str(r)])
