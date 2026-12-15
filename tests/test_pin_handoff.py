"""An export from the offline notes desk can outlive its originating edit."""

import json

import pytest
from PIL import Image

from studio import pin_handoff as pins
from studio.project import digest, fingerprint, read, write
from test_compare_edits import releases as releases, pair as pair, mutate


def sample(path, frames):
    info = pins.film(path).info
    return dict(
        format="pika-review",
        version=2,
        film=dict(
            name="untrusted/old-name.mp4",
            sha256=info["sha256"],
            bytes=info["bytes"],
            duration=info["frames"] / 24,
        ),
        fps=24,
        notes=[
            dict(
                id=f"cue-{f}",
                time=f / 24,
                timecode=pins.timecode(f, 24),
                frame=f,
                text="Check a <script> & a reflection.",
                pin=dict(x=0.41, y=0.23),
                category="Realism",
                severity="Fix",
                resolved=False,
                history=[dict(action="edit", before=dict(text="PRIVATE old text"))],
            )
            for f in frames
        ],
    )


def work(pair, tmp_path, frames):
    a, b = pair
    review = tmp_path / "source.json"
    out = tmp_path / "board"
    write(review, sample(a, frames))
    path = pins.run(review, a, out, b)
    return path, read(out / "handoff.json")


def test_trim_boundaries_and_reorder(pair, tmp_path):
    page, data = work(pair, tmp_path, [0, 1, 2, 19, 20, 24, 27, 28, 45, 46, 47])
    jobs = data["notes"]
    assert all(n["state"] == "trimmed" and n["against"] is None for n in jobs[:-4])
    assert [(n["note"]["frame"], n["against"]["frame"], n["original"]["render"]) for n in jobs[-4:]] == [
        (2, 18, 3),
        (19, 35, 20),
        (28, 0, 5),
        (45, 17, 22),
    ]
    assert all(n["state"] == "same" and "no projected" in n["landmarks"]["status"] for n in jobs[-4:])
    assert jobs[0]["neighbours"][0]["frame"] == 0 and len(jobs[0]["neighbours"]) == 2
    html = page.read_text()
    assert "Before · cut" in html and "&lt;script&gt; &amp;" in html and 'class="pin"' in html
    assert "default-src 'none'" in html and html.count("data:image/jpeg;base64,") == 35
    assert "<script>" not in html and "<script> &" in jobs[0]["note"]["text"]
    for txt in ["PRIVATE old text", str(tmp_path), "untrusted/old-name", pair[1].name]:
        assert txt not in html and txt not in json.dumps(data)
    with pytest.raises(ValueError, match="new output"):
        pins.run(tmp_path / "source.json", pair[0], page.parent)


def test_changed_without_shared_pictures_keeps_the_artist_address(pair, tmp_path):
    a, b = pair

    def change(r):
        for i, row in enumerate(r["inputs"]["shots"]):
            row["recipe_sha256"] = fingerprint(["different", i])

    mutate(b, change)
    page, report = work(pair, tmp_path, [2, 30])
    for note in report["notes"]:
        assert note["state"] == "recipe"
        assert note["against"]["render"] == note["original"]["render"]
        assert note["against"]["recipe_sha256"] != note["original"]["recipe_sha256"]
    assert "Recheck" in page.read_text() and "Recipe changed · identical PNG" in page.read_text()


def test_one_changed_png_among_repeated_pixels(pair, tmp_path):
    a, b = pair

    def shift(r):
        r["png_sha256"][0] = r["source_frames"][0][0] = fingerprint("changed PNG")

    mutate(b, shift)
    _, report = work(pair, tmp_path, [38, 28])
    change, same = report["notes"]
    assert change["original"]["png_sha256"] == same["original"]["png_sha256"]
    assert (change["state"], change["against"]["frame"]) == ("changed", 0)
    assert (same["state"], same["against"]["frame"]) == ("same", 10)


def test_no_target_after_parent_change_or_shot_removal(pair):
    a, b = map(pins.film, pair)
    b.by_address = {k: v for k, v in b.by_address.items() if k[0] != "sky"}
    assert pins.pair(a, a.frames[34], b) == ("removed", None)
    b.info["source_sha256"] = fingerprint("other-parent")
    assert pins.pair(a, a.frames[14], b) == ("other-source", None)
    assert pins.pair(a, a.frames[14], None) == ("original", None)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(version=1),
        lambda d: d.update(fps=25),
        lambda d: d["film"].update(duration=2.5),
        lambda d: d["film"].update(sha256=fingerprint("different")),
        lambda d: d["film"].update(bytes=1),
        lambda d: d["notes"][0].update(frame=8),
        lambda d: d["notes"][0].update(timecode="00:00:00:28"),
        lambda d: d["notes"][0].update(time=float("nan")),
        lambda d: d["notes"][0].update(time=-0.001),
        lambda d: d["notes"][0].update(time=2.0),
        lambda d: d["notes"][0]["pin"].update(y=1.01),
        lambda d: d["notes"][0]["pin"].update(x=False),
        lambda d: d["notes"][0].update(resolved=1),
        lambda d: d["notes"][0].update(category="<b>cut</b>"),
        lambda d: d["notes"][0].update(id="cue-9"),
        lambda d: d["notes"][0].update(sourceSha256="old"),
        lambda d: d["notes"][0].update(text="   "),
    ],
)
def test_identity_clock_and_payload(pair, tmp_path, change):
    data = sample(pair[0], [4, 9])
    change(data)
    path = tmp_path / "review.json"
    write(path, data)
    with pytest.raises(ValueError):
        pins.run(path, pair[0], tmp_path / "output")
    assert not (tmp_path / "output").exists()


def test_source_digest_and_prior_history_do_not_retarget_a_pin(pair):
    a, b = map(pins.film, pair)
    data = sample(pair[0], [29, 4])
    data["notes"][0].update(sourceSha256=b.info["sha256"], time=29 / 24 - 0.000001)
    data["notes"][1]["resolved"] = True
    result = pins.handoff(json.dumps(data).encode(), a, b)
    first, last = result["notes"]
    assert first["original"]["frame"] == 29 and first["against"]["frame"] == 1
    assert first["note"]["copied_from"] == b.info["sha256"]
    assert first["note"]["pin"] == data["notes"][0]["pin"]
    assert last["note"]["resolved"] and "history" not in last["note"]


def test_locator_ambiguity_uses_output_pixels_and_verified_cache(tmp_path):
    info = dict(episode="demo", width=1080, height=1920)
    recipe = fingerprint("recipe")
    folder = tmp_path / "demo" / "frames" / "long" / recipe[:16]
    folder.mkdir(parents=True)
    frame = folder / "0008.png"
    Image.new("RGB", (216, 384)).save(frame)
    path = frame.with_suffix(".projection.json")
    row = dict(shot="long", frame=221, render=8, recipe_sha256=recipe, png_sha256=digest(frame))
    pin = dict(x=0.013, y=0.5)

    def sync():
        row["projection_sha256"] = digest(path)

    def result():
        return pins.locator(info, row, pin, tmp_path)

    write(
        path,
        dict(
            frame=8,
            shot="long",
            sha256=digest(frame),
            points={
                "fore": [0.022, 0.5, 4],
                "stanchion": [0.014, 0.493, 4],
                "far": [0.013, 0.52, 2],
                "behind": [0.013, 0.5, -5],
                "outside": [-0.001, 0.5, 3],
            },
        ),
    )
    sync()
    assert pins.locator(info, row, pin, None)["status"].endswith("not supplied")
    marks = result()
    assert marks["status"] == "multiple candidates"
    assert [m["name"] for m in marks["nearby"]] == ["fore", "stanchion"]
    assert marks["nearby"][0]["distance_px"] == 9.72 and marks["radius_px"] == 32.4
    original = read(path)
    write(path, original | dict(points={"fore": [0.013, 0.50, 3]}))
    assert "verify" in result()["status"]
    sync()
    assert result()["status"] == "confirm visually"
    write(path, original | dict(frame=221))
    sync()
    assert "verify" in result()["status"]
    write(path, original)
    sync()
    Image.new("RGB", (216, 384), "red").save(frame)
    assert "verify" in result()["status"]
    frame.unlink()
    assert "verify" in result()["status"]
    assert pin == dict(x=0.013, y=0.5)


def test_legacy_sources_and_variant_identity(pair, tmp_path):
    a, b = pair
    mutate(a, lambda r: r["inputs"].update(variant="wide"))
    data = sample(a, [1, 2, 3])
    data["notes"][0].update(sourceSha256=None)
    data["notes"][1].update(sourceSha256=digest(b).upper())
    review = tmp_path / "input.json"
    write(review, data)
    out = tmp_path / "out"
    page = pins.run(review, a, out, b).read_text()
    index = read(out / "handoff.json")
    assert index["original"]["variant"] == "wide"
    assert index["against"]["variant"] is None
    assert "variant wide" in page and "demo@short" in page
    assert page.count("Unverified source.") == 1 and page.count("another cut.") == 1
    assert [n["note"].get("copied_from", "-") for n in index["notes"]] == [None, digest(b), "-"]


def test_identical_location_is_not_a_second_film(pair, tmp_path):
    review = tmp_path / "original.json"
    write(review, sample(pair[0], [18]))
    with pytest.raises(ValueError, match="distinct"):
        pins.run(review, pair[0], tmp_path / "same", pair[0])
