"""The material brief must identify the physical sample, current maps and look decisions."""

from copy import deepcopy
import json
from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from studio import material_check as mc
from studio.project import Episode, digest, write


PLAN = Path("examples/materials/habakkuk.json")


@pytest.fixture
def fixture(tmp_path):
    ep = Episode("habakkuk")
    ep.home = tmp_path
    source = tmp_path / "scenes/study.py"
    source.parent.mkdir()
    source.write_text("# example")
    file = tmp_path / "assets/ocean/photo.png"
    file.parent.mkdir(parents=True)
    Image.new("RGB", (32, 32), "#ababab").save(file)
    doc = dict(
        schema="pika-materials-v1",
        source=ep.name,
        bindings={"scenes/study.py": digest(source)},
        sets={
            "print": dict(
                credit="Artist",
                source="https://example.com/print",
                terms="https://example.com/terms",
                patch_mm=[1000, 2000],
                maps={"colour": dict(file="assets/ocean/photo.png", sha256=digest(file), space="sRGB")},
                uses=[
                    dict(
                        label="Desk",
                        maps=["colour"],
                        mapping="Planar",
                        cycles_per_m=[1, 0.5],
                        intent="Same size as the physical print.",
                    )
                ],
            )
        },
    )
    return ep, doc


def test_check_file_bindings_and_declared_scale(fixture):
    ep, doc = fixture
    saved = deepcopy(doc)
    data = mc.inspect(ep, doc)
    assert doc == saved
    assert data["warnings"] == [] and data["files"] == 1
    group = data["sets"]["print"]
    assert group["maps"]["colour"]["pixels"] == [32, 32]
    assert group["uses"][0]["scale_factor"] == [1, 1]
    assert group["uses"][0]["texels_per_m"] == [32, 16]
    assert "threshold" in group["maps"]["colour"]["declared_by"]
    doc["sets"]["print"]["uses"][0]["cycles_per_m"] = [0.2, 1]
    result = mc.inspect(ep, doc)
    assert len(result["warnings"]) == 1 and result["sets"]["print"]["uses"][0]["scale_factor"] == [
        5,
        0.5,
    ]


def test_unreviewed_changes_and_symlink_rejected(fixture):
    ep, doc = fixture
    f = ep.home / "assets/ocean/photo.png"
    t = f.with_suffix(".orig")
    f.rename(t)
    f.symlink_to(t)
    with pytest.raises(ValueError, match="ordinary"):
        mc.inspect(ep, doc)
    f.unlink()
    t.rename(f)
    with f.open("ab") as file:
        file.write(b"update")
    with pytest.raises(ValueError, match="changed"):
        mc.inspect(ep, doc)


@pytest.mark.parametrize(
    "key,value",
    [
        ("file", "../photo.png"),
        ("file", "assets/../out.png"),
        ("sha256", "b" * 64),
        ("space", "Non-Color"),
    ],
)
def test_wrong_colour_or_input_is_not_advisory(fixture, key, value):
    ep, doc = fixture
    doc["sets"]["print"]["maps"]["colour"][key] = value
    with pytest.raises(ValueError):
        mc.inspect(ep, doc)


@pytest.mark.parametrize(
    "key,value",
    [
        ("credit", ""),
        ("patch_mm", [0, 2]),
        ("patch_mm", [True, 2]),
        ("terms", "http://test.invalid"),
        ("uses", []),
        ("maps", {}),
        ("patch_mm", None),
        ("patch_mm", [1, float("inf")]),
    ],
)
def test_incomplete_sets_fail(fixture, key, value):
    ep, doc = fixture
    doc["sets"]["print"][key] = value
    with pytest.raises(ValueError):
        mc.inspect(ep, doc)


def test_unrecognized_uses_and_stale_code(fixture):
    ep, doc = fixture
    row = doc["sets"]["print"]["uses"][0]
    row["maps"] = ["normal"]
    with pytest.raises(ValueError):
        mc.inspect(ep, doc)
    row["maps"] = ["colour"]
    (ep.home / "scenes/study.py").write_text("# different")
    with pytest.raises(ValueError, match="binding"):
        mc.inspect(ep, doc)


def test_radiance_direction_is_area_weighted_and_pixel_centred():
    sky = np.ones((4, 8, 3), np.float32)
    assert mc.sky_stats(sky)["mean_luminance"] == 1
    sky[0, 7, :] = 100
    polar = mc.sky_stats(sky)
    assert polar["peak_xy"] == [7, 0]
    assert polar["elevation_deg"] == 67.5
    sky[0, 7, :] = 1
    sky[1, 0, :] = 100
    equator = mc.sky_stats(sky)
    assert equator["mean_luminance"] > polar["mean_luminance"] and equator["elevation_deg"] == 22.5
    assert mc.column_offset(7, 0, 8) == 45.0
    for bad in (sky[:2], np.zeros_like(sky), sky.astype(np.uint8), sky * np.nan, -sky):
        with pytest.raises(ValueError):
            mc.sky_stats(bad)


def test_lighting_audit_with_real_credits_and_current_maps():
    data = mc.report(Episode("habakkuk@breath"), PLAN)
    assert data["files"] == 12 and len(data["sets"]) == 8
    assert len(data["input_sha256"]) == 64
    asphalt = data["sets"]["asphalt_02"]["uses"][0]
    assert asphalt["repeat_m"][0] == pytest.approx(10.3093, abs=0.0002)
    assert asphalt["scale_factor"][0] == pytest.approx(3.4364, abs=0.0002)
    sky = data["sets"]["industrial_sunset_puresky"]
    assert sky["maps"]["environment"]["radiance"]["peak_xy"] == [2462, 978]
    assert sky["maps"]["environment"]["radiance"]["peak_cap_1deg_pct"] == pytest.approx(
        1.3871, abs=0.0001
    )
    assert sky["uses"][0]["map_column_offset_deg"] == 0
    convoy = next(item for item in sky["uses"] if item["label"] == "Convoy")
    assert convoy["key_minus_peak_deg"] == pytest.approx(3.101, abs=0.02)
    bindings = json.loads(PLAN.read_text())["bindings"]
    assert {"scenes/marine_layer.py", "scenes/bow_wave.py"} <= set(bindings)
    lake = data["sets"]["kloppenheim_06_puresky"]["uses"]
    assert [row["key_altitude_deg"] for row in lake] == pytest.approx(
        [21.88951, 33.67741, 27.60861], abs=0.0001
    )
    assert all(row["map_column_offset_deg"] is None for row in lake)
    assert sky["uses"][0]["key_minus_peak_deg"] == pytest.approx(5.3, abs=0.02)
    assert any("normal" in warning.lower() for warning in data["warnings"])


def test_cli_is_offline_read_only(fixture, tmp_path, monkeypatch, capsys):
    ep, doc = fixture
    monkeypatch.setattr(mc, "Episode", lambda _: ep)
    f = tmp_path / "plan.json"
    write(f, doc)
    before = digest(f)
    mc.main(["--episode", "habakkuk", "--plan", str(f)])
    assert json.loads(capsys.readouterr().out)["files"] == 1 and digest(f) == before


def test_peak_neighbourhood_wraps_at_map_seam_and_integrates_area():
    # 0.5 degree spacing. The two illuminated pixels straddle the equirectangular seam.
    panorama = np.zeros((360, 720, 3), dtype=np.float32)
    panorama[180, 0] = 2
    panorama[180, -1] = 1
    panorama[180, 360] = 3 / 2
    report = mc.sky_stats(panorama)
    assert report["peak_cap_1deg_pct"] == pytest.approx(100 * 3 / 4.5, abs=0.0001)
    panorama[180, 360] = 0
    panorama[0, 360] = 1.5
    expected = 100 * 3 / (3 + 1.5 * np.tan(np.pi / 720))
    assert mc.sky_stats(panorama)["peak_cap_1deg_pct"] == pytest.approx(expected, abs=0.0001)
