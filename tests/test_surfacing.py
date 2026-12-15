"""Single-scene and mixed-unit surface corrections keep the same recording."""

from copy import deepcopy
import numpy as np
import pytest

from episodes.habakkuk.art import shore
from studio import angles, reel, surfacing
from studio.project import ROOT, fingerprint, read


def test_fields_follow_geometry_without_moving_wall():
    theta = np.linspace(0, 2 * np.pi, 1024, endpoint=False)
    z = np.linspace(-3, 12, 71)
    radius = 25 * np.ones((len(z), len(theta)), dtype="f")
    radius[(z > 0) & (z < 3), :256] -= 3.2
    co = np.stack(
        (np.cos(theta) * radius, np.sin(theta) * radius, np.broadcast_to(z[:, None], radius.shape)),
        axis=-1,
    ).astype("f")
    original = co.copy()
    weights = shore._signal(co)
    np.testing.assert_array_equal(original, co)
    np.testing.assert_array_equal(weights, shore._signal(co))
    assert np.all(np.isfinite(weights)) and 0 <= weights.min() < weights.max() <= 1
    assert not weights[(z > 0) & (z < 3), :256].any()
    assert weights[(z > 0) & (z < 3), 256:].mean() > 0.08
    assert not weights[(z > 7) | (z < -2)].any()


@pytest.fixture
def pair():
    primary = dict(
        plan=read(ROOT / "episodes/habakkuk/art/angles.json"),
        files={"Views.blend": "a" * 64, "cache/0000/195/block": "b" * 64},
        writers={"motion.py": "d" * 64},
    )
    secondary = deepcopy(primary)
    secondary["files"]["Views.blend"] = "c" * 64
    secondary["revision"] = {
        "parent": fingerprint(primary),
        "cameras": list(surfacing.EXTERIOR),
        "receipt": dict(
            source=primary["files"]["Views.blend"],
            writers=surfacing.writers(),
            ice="1" * 64,
            record=dict(field_sha256="2" * 64, points=110, exposed=20),
        ),
    }
    revision = secondary["revision"]
    revision["evidence_sha256"] = surfacing.evidence(secondary["files"], revision["receipt"])
    return primary, secondary, read(ROOT / "episodes/habakkuk/art/reel.json")


def test_only_affected_cameras_change(pair):
    a, b, plan = pair
    base = reel.Study(a, plan, 3840)
    film = reel.Study(a, plan, 3840, revised=b, revised_samples=96)
    assert film.shots == base.shots and film.mix_samples == base.mix_samples
    for k, want in film.sources.items():
        assert want == (angles.spec(b, k, 3840, 96) if k in surfacing.EXTERIOR else base.sources[k])
    with pytest.raises(ValueError, match="Supply a revised"):
        reel.Study(a, plan, 3840, revised_samples=80)
    subset = dict(plan, shots=plan["shots"][:3])
    with pytest.raises(ValueError, match="No revised camera"):
        reel.Study(a, subset, 640, revised=b)


@pytest.mark.parametrize(
    "part",
    [
        "clock",
        "cache",
        "camera",
        "writer",
        "attachment",
        "base",
        "secondary",
        "new",
        "keys",
        "scope",
        "source",
    ],
)
def test_reject_stale_or_unrelated_changes(pair, part):
    a, b, plan = pair
    if part == "clock":
        b["plan"]["fps"] = 23
    elif part == "cache":
        b["files"]["cache/0000/195/block"] = "d" * 64
    elif part == "camera":
        b["plan"]["angles"][3]["lens"] += 2
    elif part == "writer":
        b["writers"]["motion.py"] = "1" * 64
    elif part == "attachment":
        b["files"]["new"] = "1" * 64
    elif part == "base":
        a["files"]["Views.blend"] = "0" * 64
    elif part == "secondary":
        b["files"]["Views.blend"] = a["files"]["Views.blend"]
    elif part == "new":
        b["revision"]["receipt"]["writers"]["shore.py"] = "9" * 64
    elif part == "keys":
        del b["revision"]
    elif part == "scope":
        b["revision"]["cameras"].append("ground")
    elif part == "source":
        b["revision"]["receipt"]["source"] = "e" * 64
    with pytest.raises(ValueError):
        reel.Study(a, plan, 640, revised=b)


def test_new_file_and_type(tmp_path):
    baseline = tmp_path / "base.blend"
    baseline.write_bytes(b"unchanged")
    variant = tmp_path / "output.blend"
    variant.write_bytes(b"untouched")
    with pytest.raises(ValueError, match="unused"):
        surfacing.prepare(baseline, variant)
    with pytest.raises(ValueError, match="two .blend"):
        surfacing.prepare(baseline, tmp_path / "output")
    assert baseline.read_bytes() == b"unchanged" and variant.read_bytes() == b"untouched"


def test_check_secondary_archive_in_isolation(pair):
    primary, secondary, _ = pair
    surfacing.check_revision(primary)
    surfacing.check_revision(secondary)
    secondary["files"]["cache/0000/195/block"] = "4" * 64
    with pytest.raises(ValueError, match="matched exterior"):
        surfacing.check_revision(secondary)


@pytest.mark.parametrize(
    "key,value", [("points", 1), ("exposed", 0), ("field_sha256", "na"), ("exposed", True)]
)
def test_incomplete_surface_receipt(pair, key, value):
    _, secondary, _ = pair
    secondary["revision"]["receipt"]["record"][key] = value
    with pytest.raises(ValueError, match="Check the ice field"):
        surfacing.check_revision(secondary)


def test_surfaces_use_separate_copies(tmp_path):
    base = tmp_path / "input"
    base.mkdir()
    (base / "recording").write_bytes(b"perfect")
    output = tmp_path / "copy"
    surfacing._copy(base, output)
    (output / "recording").write_bytes(b"new bake")
    assert (base / "recording").read_bytes() == b"perfect"


def test_rehashed_scene_and_incomplete_report(pair):
    a, b, plan = pair
    with pytest.raises(ValueError, match="original cameras"):
        reel.Study(b, plan, 640)
    q = deepcopy(b)
    q["files"]["Views.blend"] = "d" * 64
    with pytest.raises(ValueError, match="file and receipt"):
        surfacing.check_revision(q)
    with pytest.raises(ValueError, match="file and receipt"):
        reel.Study(a, plan, 640, revised=q)
    del b["revision"]["receipt"]["record"]
    with pytest.raises(ValueError, match="revision receipt"):
        reel.Study(a, plan, 640, revised=b)


def test_live_inspection_checks_embedded_result(pair, monkeypatch, tmp_path):
    _, variant, _ = pair
    monkeypatch.setattr(surfacing, "_run", lambda *args: {"wrong": True})
    with pytest.raises(ValueError, match="saved material"):
        surfacing.inspect_blend(tmp_path, variant)
