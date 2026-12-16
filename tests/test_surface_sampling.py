"""Separate physical repeat size from how many pixels a mapped patch can cover."""

from copy import deepcopy

import numpy as np
import pytest

from studio import material_check
from studio.project import Episode, ROOT, read


PLAN = ROOT / "examples/materials/habakkuk.json"
PROBE = ROOT / "examples/materials/runway.json"


@pytest.fixture(scope="module")
def maps():
    return material_check.report(Episode("habakkuk@breath"), PLAN)


def test_existing_runway_measures_both_ends_and_both_resolutions(maps):
    from studio import surface_sampling as tool

    doc = read(PROBE)
    result = tool.measure(Episode("habakkuk@breath"), maps, doc)
    assert result["frame"] == 54 and result["source_frame"] == 1
    assert result["images"] == 0 and result["visibility_checked"] is False
    assert result["density"] == pytest.approx([198.656] * 2)
    assert result["scale_factor"] == pytest.approx([3.43643] * 2)
    near, far = result["samples"]
    assert near["master"]["pixels_per_m"] == pytest.approx([68.03, 136.87], abs=0.01)
    assert near["source"]["pixels_per_m"] == pytest.approx([136.07, 273.73], abs=0.01)
    assert near["source"]["at_px"] == pytest.approx([1020.62, 2932.40], abs=0.01)
    assert near["source"]["max_px_per_texel"] == pytest.approx(1.46716, abs=1e-5)
    assert near["master"]["max_px_per_texel"] == pytest.approx(0.73358, abs=1e-5)
    assert near["source"]["magnified"] and not near["master"]["magnified"]
    assert not far["source"]["magnified"] and far["source"]["max_px_per_texel"] < 1
    assert near["source"]["size"] == [2160, 3840]
    assert result["probe_sha256"] and result["plan_sha256"] == maps["input_sha256"]
    assert read(PROBE) == doc
    assert read(ROOT / "research/audit/sampling.json") == result


@pytest.mark.parametrize(
    "key,value",
    [
        ("source_frame", 0),
        ("source_frame", 68),
        ("source_frame", True),
        ("shot", "nowhere"),
        ("use", "invented"),
        ("set", "invalid"),
        ("source_scale", 201),
        ("v", [0, 0, 0]),
        ("u", [1, 1, 0]),
        ("u", [2, 0, 0]),
        ("bindings", {"scenes/camera.py": "a" * 64}),
        ("material_sha256", "a" * 64),
        ("samples", []),
        ("samples", [dict(label="hidden", point=[40, -236, 60])]),
        ("samples", [dict(label="offscreen", point=[-100, 500, 10])]),
    ],
)
def test_unusable_or_unretained_studies_are_rejected(maps, key, value):
    from studio import surface_sampling as tool

    with pytest.raises(ValueError):
        tool.measure(Episode("habakkuk@breath"), maps, read(PROBE) | {key: value})


def test_true_peak_stretch_is_detected_off_axis():
    from studio import surface_sampling as tool

    # Both columns are shorter than one, but a diagonal vector spans >1 pixel.
    j = np.array([[0.85, 0.85], [0.1, -0.1]])
    out = tool.density(j, [1, 1])
    assert out["max_px_per_texel"] == pytest.approx(np.sqrt(2) * 0.85, abs=1e-5)
    assert out["magnified"]


def test_simple_frontal_and_rolled_camera_preserve_distances():
    from studio import surface_sampling as tool

    camera = dict(eye=[0, -10, 0], aim=[0, 0, 0], roll_deg=0, lens_mm=50, height_mm=25)
    for angle in (0, 12, -90):
        xy, j = tool.project(
            camera | {"roll_deg": angle}, [800, 1000], [0, 0, 0], [[1, 0, 0], [0, 0, 1]]
        )
        np.testing.assert_allclose(xy, [400, 500])
        np.testing.assert_allclose(np.linalg.norm(j, axis=0), [200, 200])


@pytest.mark.parametrize(
    "change",
    [
        dict(eye=[0, 0, 0], aim=[0, 0, 0]),
        dict(aim=[34.26, -231, 100]),
        dict(lens_mm=0),
        dict(height_mm=-1),
        dict(roll_deg=float("nan")),
        dict(offset=[0.3, -0.1]),
    ],
)
def test_unsupported_or_degenerate_cameras_fail(maps, change):
    from studio import surface_sampling as tool

    doc = deepcopy(read(PROBE))
    doc["camera"].update(change)
    with pytest.raises(ValueError):
        tool.measure(Episode("habakkuk@breath"), maps, doc)


def test_cli_optional_probe_preserves_original_report(maps, capsys):
    import json

    material_check.main(["--episode", "habakkuk@breath", "--plan", str(PLAN), "--probe", str(PROBE)])
    report = json.loads(capsys.readouterr().out)
    assert report.pop("sampling")["frame"] == 54 and report == maps


def test_independent_blender_projection_and_finite_differences(maps, tmp_path):
    import json
    import os
    import subprocess
    from studio import surface_sampling as tool
    from studio.project import executable

    if os.environ.get("PIKA_TEST_BLENDER") != "1":
        pytest.skip("Opt in to the numerical camera check")
    doc = read(PROBE)
    obj = tool.measure(Episode("habakkuk@breath"), maps, doc)
    report = tmp_path / "projection.json"
    report.write_text(json.dumps(obj))
    run = subprocess.run(
        [
            executable("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "1",
            "--python-exit-code",
            "2",
            "-P",
            str(PROBE.with_name("check_blender.py")),
            "--",
            str(PROBE),
            str(report),
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
    )
    assert run.returncode == 0 and "4 projections" in run.stdout, run.stdout
