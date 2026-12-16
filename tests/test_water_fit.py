"""Numeric checks of the optional ocean adapter. No images, animation or Blender scene."""

from types import SimpleNamespace
import math

import numpy as np
import pytest

from examples.waterline import scaled


class Root:
    def __init__(self, size):
        self.scale = (size,) * 3
        self.delta_scale = (1.0,) * 3
        self.delta_rotation_euler = self.delta_location = self.rotation_euler = self.location = (
            0.0,
        ) * 3
        self.animation_data = self.parent = None
        self.rotation_mode = "XYZ"
        self.constraints = []


def test_equal_dimensions_are_batched_and_the_result_is_in_input_order():
    roots = [Root(1), Root(0.75), Root(1), Root(1.25)]
    batches = []

    def solver(sea, items, *, length, beam, first, last):
        assert sea == "sea" and (first, last) == (4, 10)
        batches.append((length, beam, len(items)))
        values = np.zeros((2, len(items), 3))
        values[:, :, 1] = [roots.index(item) for item in items]
        return [4, 10], values

    frames, values = scaled.couple("sea", roots, length=100, beam=12, first=4, last=10, solver=solver)
    assert list(frames) == [4, 10]
    assert batches == [(100, 12, 2), (75, 9, 1), (125, 15, 1)]
    np.testing.assert_array_equal(values[:, :, 1], [[0, 1, 2, 3], [0, 1, 2, 3]])


def test_axes_use_actual_xy_scale_and_reject_impossible_values_before_solver():
    root = Root(1)
    root.scale = (0.6, 1.2, 0.8)
    assert scaled.dimensions(root, 100, 10) == (120, 6)
    for value in (math.nan, math.inf, 0, -1):
        root.scale = (0.6, value, 0.8)
        with pytest.raises(ValueError):
            scaled.couple(
                "ocean", [Root(1), root], length=100, beam=10, solver=lambda *a, **k: pytest.fail()
            )
    for invalid in ([], [root, root]):
        with pytest.raises(ValueError):
            scaled.couple(None, invalid, length=100, beam=10, solver=lambda *a, **k: pytest.fail())


@pytest.mark.parametrize(
    "prop,value",
    [
        ("parent", True),
        ("constraints", [1]),
        ("delta_scale", (1, 1, 2)),
        ("delta_rotation_euler", (1, 0, 0)),
        ("delta_location", (0, 1, 0)),
        ("rotation_mode", "QUATERNION"),
        (
            "animation_data",
            SimpleNamespace(
                action=SimpleNamespace(fcurves=[SimpleNamespace(data_path="scale")]),
                drivers=[],
                nla_tracks=[],
            ),
        ),
        ("animation_data", SimpleNamespace(drivers=[1], nla_tracks=[])),
    ],
)
def test_dynamic_or_ambiguous_transforms_are_out_of_scope(prop, value):
    bad = Root(1)
    setattr(bad, prop, value)
    with pytest.raises(ValueError):
        scaled.couple("sea", [Root(1), bad], length=110, beam=15, solver=lambda *a, **k: pytest.fail())


def test_mismatch_across_group_clocks_is_not_combined():
    def solver(sea, items, **kw):
        return [1, round(kw["length"])], np.zeros((2, len(items), 3))

    with pytest.raises(ValueError, match="clock"):
        scaled.couple(None, [Root(1), Root(2)], length=110, beam=15, solver=solver)


def test_flat_and_sloped_planes_eliminate_scale_effect_but_curvature_matters():
    from examples.waterline.response import study

    report = study()
    assert report["scales"] == [1.085, 0.93, 0.835, 0.99]
    assert report["max_plane_error"] < 1e-10
    assert report["plane_cases"] >= 36
    assert report["unscaled_metres"] == pytest.approx(0.146, abs=0.001)
    assert report["heave_metres"][2] == pytest.approx(0.328, abs=0.001)
    assert report["heave_metres"][0] == pytest.approx(0.063, abs=0.001)
    assert report["rendered_frames"] == 0


def test_blender_data_api_grouped_fit_with_empty_controls_and_an_analytic_surface(tmp_path):
    import os
    import subprocess
    from studio.project import executable, ROOT

    if os.getenv("PIKA_TEST_BLENDER") != "1":
        pytest.skip("Opt in to a numerical test on four empty controls")
    try:
        executable_path = executable("blender")
    except (OSError, RuntimeError):
        pytest.fail("Requested Blender data validation but missing executable")
    text = ROOT / "examples/waterline/check_blender.py"
    run = subprocess.run(
        [
            executable_path,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "1",
            "--python-exit-code",
            "1",
            "-P",
            str(text),
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stdout[-2500:] + run.stderr[-800:]
    assert "Four controls matched" in run.stdout
    assert not list(tmp_path.iterdir())


def _sample_surface():
    return SimpleNamespace(
        type="MESH",
        matrix_basis=np.eye(4),
        matrix_world=np.eye(4),
        parent=None,
        animation_data=None,
        modifiers=[],
        constraints=[],
        data=SimpleNamespace(shape_keys=None, animation_data=None),
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("matrix_basis", np.diag([2.0, 1.0, 1.0, 1.0])),
        ("matrix_world", np.eye(4) + np.eye(4, k=1)),
        ("parent", object()),
        ("constraints", [1]),
        ("modifiers", [1]),
        ("animation_data", object()),
        ("type", "CURVE"),
        ("data", SimpleNamespace(shape_keys=object(), animation_data=None)),
    ],
)
def test_probe_requires_untransformed_live_mesh(field, value):
    sea = _sample_surface()
    scaled.check_surface(sea)
    setattr(sea, field, value)
    with pytest.raises(ValueError, match="sea"):
        scaled.check_surface(sea)


def test_translated_sea_is_rejected_before_starting_the_blender_solver():
    sea = _sample_surface()
    sea.matrix_world[2, 3] = 2.0
    with pytest.raises(ValueError, match="sea"):
        scaled.couple(sea, [Root(1)], length=110, beam=15)
