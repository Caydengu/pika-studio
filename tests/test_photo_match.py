"""Fit supplied controls in metres and pixels. No pictures or renderer needed."""

import json
import os
import subprocess
import sys

import numpy as np
import pytest

from studio.lens_match import project
from studio.photo_match import solve
from studio.project import ROOT, fingerprint, read

EXAMPLE = ROOT / "examples/photo_match/synthetic.json"


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "studio.photo_match", *args], cwd=ROOT, capture_output=True, text=True
    )


def test_blind_pose_matches_waterline_metadata():
    # Saved ground truth is deliberately absent from the solver input.
    data = read(EXAMPLE)
    result = run_cli(EXAMPLE)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["schema"] == "pika-photo-pose-v1"
    assert report["status"] == "pass"
    assert report["input_sha256"] == fingerprint(data)
    assert report["reference"] == data["reference"]
    assert report["reference_verified"] is False
    assert report["fit"]["count"] == 6
    assert report["check"]["count"] == 2
    assert report["check"]["max_px"] < 0.005
    assert report["fit"]["max_px"] < 0.005
    camera = report["camera"]
    assert camera["type"] == "PERSP"
    assert camera["sensor_fit"] == "HORIZONTAL"
    assert camera["gate_mm"] == pytest.approx([36, 18])
    assert camera["lens_mm"] == pytest.approx(52)
    assert camera["shift"] == pytest.approx([0.05, -0.039])
    assert camera["size_px"] == [3840, 1920]
    assert camera["pixel_aspect"] == [1, 1]
    np.testing.assert_allclose(camera["position"], [63.3, -315, 2.73], atol=0.0005)
    np.testing.assert_allclose(
        np.array(camera["world"])[:3, 2], [0.16221371, -0.98600483, -0.03848610], atol=0.00001
    )
    targets = [q["world_m"] for q in data["controls"]]
    expected = [q["observed_px"] for q in data["controls"]]
    np.testing.assert_allclose(project(camera, camera["size_px"], 36, targets), expected, atol=0.005)


@pytest.mark.parametrize(
    ("path", "value", "reason"),
    [
        (["schema"], "typo", "schema"),
        (["world_basis"], "  ", "world"),
        (["reference", "kind"], "video", "kind"),
        (["reference", "label"], "", "label"),
        (["reference", "sha256"], "a" * 63, "SHA-256"),
        (["reference", "size_px"], [3840.0, 1920], "size"),
        (["size_px"], [True, 1920], "size"),
        (["crop_xywh_px"], [-1, 0, 3840, 1920], "crop"),
        (["crop_xywh_px"], [0, 0, 0, 1920], "crop"),
        (["crop_xywh_px"], [1, 0, 3840, 1920], "crop"),
        (["size_px"], [3841, 1920], "resize"),
        (["calibration", "basis"], "", "calibration"),
        (["calibration", "focal_px"], 0, "focal"),
        (["calibration", "focal_px"], float("nan"), "focal"),
        (["calibration", "principal_px"], [0, "3"], "principal"),
        (["calibration", "sensor_width_mm"], True, "sensor"),
        (["calibration", "model"], "fisheye", "model"),
        (["calibration", "distortion"], [0.1] * 5, "distortion"),
        (["controls", 0, "use"], "unassigned", "fit or check"),
        (["controls", 0, "id"], "P2", "unique"),
        (["controls", 0, "id"], "", "id"),
        (["controls", 0, "tolerance_px"], -2, "tolerance"),
        (["controls", 0, "tolerance_px"], "1", "tolerance"),
        (["controls", 0, "world_m"], [1, 2, float("inf")], "world_m"),
        (["controls", 0, "world_m"], [1, 2, 1e150], "world_m"),
        (["controls", 0, "world_m"], [1, 2], "world_m"),
        (["controls", 0, "observed_px"], [3840, 80], "on screen"),
        (["controls", 0, "observed_px"], [1, -0.1], "on screen"),
        (["controls", 0, "observed_px"], [True, 8], "observed_px"),
    ],
)
def test_reject_incomplete_or_inconsistent_declarations(path, value, reason):
    data = read(EXAMPLE)
    obj = data
    for key in path[:-1]:
        obj = obj[key]
    obj[path[-1]] = value
    with pytest.raises(ValueError, match=reason):
        solve(data)


@pytest.mark.parametrize(
    "bad", ["thin", "line", "too_few_fit", "too_few_check", "world_m", "observed_px", "unobserved"]
)
def test_support_and_split_are_independent(bad):
    data = read(EXAMPLE)
    points = data["controls"]
    if bad == "thin":
        for q in points[1:7]:
            q["world_m"][2] *= 1e-5
    elif bad == "line":
        for q in points[1:7]:
            q["observed_px"][1] = 300
    elif bad == "too_few_fit":
        points[1]["use"] = "check"
    elif bad == "too_few_check":
        points[0]["use"] = "fit"
    elif bad == "unobserved":
        points[0]["visible"] = False
    else:
        points[0][bad] = points[1][bad]
    with pytest.raises(ValueError, match="spread|six fit|two check|unique|visible"):
        solve(data)


@pytest.mark.parametrize(
    ("point", "reason"),
    [([63.3, -320, 2.73], "front"), ([260, -220, 2.73], "on screen")],
)
def test_holdout_must_project_in_front_and_inside_frame(point, reason):
    data = read(EXAMPLE)
    data["controls"][0]["world_m"] = point
    with pytest.raises(ValueError, match=reason):
        solve(data)


@pytest.mark.parametrize(
    "bad", ["no crop", "typo key", "no calibration", "no controls", "missing visible"]
)
def test_no_silent_defaults(bad):
    data = read(EXAMPLE)
    if bad == "no crop":
        data.pop("crop_xywh_px")
    elif bad == "typo key":
        data["calibration"]["distortions"] = [0.1] * 5
    elif bad == "no calibration":
        data["calibration"] = None
    elif bad == "no controls":
        data["controls"] = []
    else:
        data["controls"][0].pop("visible")
    with pytest.raises(ValueError):
        solve(data)


def portrait(distorted=False):
    """A hand-projected tilted camera. Raw calibration is before crop and resize."""
    pose = np.array(
        [[0.8, -0.36, 0.48, 1.5], [0, 0.8, 0.6, 2.0], [-0.6, -0.48, 0.64, 3.25], [0, 0, 0, 1]]
    )
    # x/z, y/z and axial distance. OpenCV camera axes point right, down, forward.
    marks = [
        (0.14, -0.31, 7),
        (-0.16, 0.11, 4),
        (-0.06, -0.24, 15),
        (0.01, 0.25, 8),
        (-0.17, -0.15, 30),
        (0.13, 0.18, 12),
        (0.06, -0.1, 20),
        (-0.11, 0.29, 6),
        (0.15, -0.08, 11),
        (0.15, 0.32, 25),
    ]
    data = read(EXAMPLE)
    data["reference"].update(label="Tilted test", size_px=[4000, 2400], sha256=fingerprint(marks))
    data.update(crop_xywh_px=[1370, 180, 1080, 1920], size_px=[540, 960], controls=[])
    data["calibration"].update(basis="Simulated pinhole", focal_px=2400, principal_px=[1950, 1090])
    if distorted:
        data["calibration"].update(model="opencv5", distortion=[-0.19, 0.05, 0.002, 0.003, 0.12])
    ideal = []
    for i, (x, y, z) in enumerate(marks):
        world = pose @ [x * z, -y * z, -z, 1]
        ideal.append([290 + 1200 * x, 455 + 1200 * y])
        if distorted:
            r2 = x * x + y * y
            radial = 1 - 0.19 * r2 + 0.05 * r2**2 + 0.12 * r2**3
            x, y = (
                x * radial + 0.004 * x * y + 0.003 * (r2 + 2 * x * x),
                y * radial + 0.006 * x * y + 0.002 * (r2 + 2 * y * y),
            )
        data["controls"].append(
            dict(
                id=str(i),
                use="check" if i in (0, 7) else "fit",
                visible=True,
                world_m=world[:3].tolist(),
                observed_px=[290 + 1200 * x, 455 + 1200 * y],
                tolerance_px=0.1,
            )
        )
    return data, pose, ideal


@pytest.mark.parametrize("distorted", [False, True])
def test_source_calibration_survives_shifted_portrait_crop(distorted):
    data, pose, ideal = portrait(distorted)
    result = solve(data)
    assert result["status"] == "pass"
    assert result["effective_intrinsics"]["focal_px"] == 1200
    assert result["effective_intrinsics"]["principal_px"] == [290, 455]
    assert result["calibration"] == data["calibration"]
    assert result["crop_xywh_px"] == data["crop_xywh_px"]
    assert result["max_projection_delta_px"] < 1e-6
    assert result["check"]["max_px"] < 1e-5
    camera = result["camera"]
    assert camera["gate_mm"] == pytest.approx([9.72, 17.28])
    assert camera["lens_mm"] == pytest.approx(21.6)
    assert camera["shift"] == pytest.approx([-20 / 540, -25 / 540])
    np.testing.assert_allclose(camera["world"], pose, atol=1e-7)
    for q, p, expected in zip(data["controls"], result["residuals"], ideal, strict=True):
        assert p["depth_m"] > 0
        np.testing.assert_allclose(p["ideal_px"], expected, atol=1e-5)
        np.testing.assert_allclose(p["projected_px"], q["observed_px"], atol=1e-5)


@pytest.mark.parametrize("coeffs", [[], [0] * 4, [0] * 6, [0, 0, 0, 0, None]])
def test_require_five_declared_distortion_coefficients(coeffs):
    data, *_ = portrait(True)
    data["calibration"]["distortion"] = coeffs
    with pytest.raises(ValueError, match="distortion"):
        solve(data)


def test_check_points_are_never_solver_inputs_or_silently_discarded():
    data = read(EXAMPLE)
    original = solve(data)
    data["controls"][0]["observed_px"][0] += 4
    changed = solve(data)
    assert changed["status"] == "review"
    assert changed["camera"] is None
    assert changed["fit"] == original["fit"]
    assert changed["check"]["worst_id"] == "P1"
    assert changed["check"]["max_px"] == pytest.approx(4, abs=0.001)
    assert changed["check"]["rms_px"] == pytest.approx(4 / 2**0.5, abs=0.001)
    assert changed["input_sha256"] != original["input_sha256"]
    for before, after in zip(original["residuals"], changed["residuals"], strict=True):
        assert before["projected_px"] == after["projected_px"]
    row = changed["residuals"][0]
    assert row["id"] == "P1" and row["use"] == "check"
    assert row["delta_px"] == pytest.approx([-4, 0], abs=0.001)
    assert row["error_px"] == pytest.approx(4, abs=0.001)
    assert row["tolerance_px"] == 0.25
    assert row["within_tolerance"] is False
    data["controls"][0]["tolerance_px"] = 4.2
    assert solve(data)["status"] == "pass"


def test_fit_failure_also_withholds_pose():
    data = read(EXAMPLE)
    data["controls"][2]["observed_px"][0] += 1.0
    for q in data["controls"]:
        if q["use"] == "check":
            q["tolerance_px"] = 3
    report = solve(data)
    assert report["status"] == "review"
    assert report["camera"] is None
    assert not all(p["within_tolerance"] for p in report["residuals"] if p["use"] == "fit")
    assert all(p["within_tolerance"] for p in report["residuals"] if p["use"] == "check")


@pytest.mark.parametrize("bad", ["wrong_crop", "wrong_model", "wrong_focal"])
def test_unexplained_camera_model_changes_force_review(bad):
    data, *_ = portrait(True)
    if bad == "wrong_crop":
        data["crop_xywh_px"][0] += 20
    elif bad == "wrong_model":
        data["calibration"].update(model="pinhole", distortion=[])
    else:
        data["calibration"]["focal_px"] *= 1.02
    report = solve(data)
    assert report["status"] == "review"
    assert report["camera"] is None


@pytest.mark.parametrize("bad", ["resolution", "sensor", "focal", "fold"])
def test_reject_incompatible_lens_or_gate(bad):
    data, *_ = portrait(True)
    if bad == "resolution":
        data["size_px"] = [65538, 116512]
    elif bad == "sensor":
        data["calibration"]["sensor_width_mm"] = 2
    elif bad == "focal":
        data["calibration"]["focal_px"] = 10
    else:
        data["calibration"]["distortion"][0] = -2
    with pytest.raises(ValueError, match="Blender|distortion"):
        solve(data)


def test_uncertainty_is_local_and_fit_only():
    data, *_ = portrait(True)
    report = solve(data)
    single = report["sensitivity"]
    assert single["one_control_position_m"] > 0
    assert single["one_control_rotation_deg"] > 0
    for point in data["controls"]:
        if point["use"] == "check":
            point["tolerance_px"] *= 6
    assert solve(data)["sensitivity"] == single
    for point in data["controls"]:
        if point["use"] == "fit":
            point["tolerance_px"] *= 2
    double = solve(data)["sensitivity"]
    for key in ("one_control_position_m", "one_control_rotation_deg"):
        assert double[key] == pytest.approx(2 * single[key])
    data["controls"][2]["observed_px"][0] += 0.1
    moved = np.array(solve(data)["camera"]["position"])
    assert 0 < np.linalg.norm(moved - report["camera"]["position"]) <= single["one_control_position_m"]


def test_scale_ambiguity_is_visible_in_distance_but_not_projection():
    data, *_ = portrait()
    baseline = solve(data)
    for q in data["controls"]:
        q["world_m"] = [100 * c for c in q["world_m"]]
    changed = solve(data)
    assert changed["check"]["max_px"] < 1e-6
    np.testing.assert_allclose(
        changed["camera"]["position"], np.array(baseline["camera"]["position"]) * 100
    )
    assert changed["sensitivity"]["one_control_position_m"] == pytest.approx(
        100 * baseline["sensitivity"]["one_control_position_m"]
    )
    assert changed["sensitivity"]["one_control_rotation_deg"] == pytest.approx(
        baseline["sensitivity"]["one_control_rotation_deg"]
    )
    data["calibration"]["sensor_width_mm"] = 18
    other = solve(data)
    assert other["camera"]["lens_mm"] == pytest.approx(0.5 * changed["camera"]["lens_mm"])
    assert other["check"] == changed["check"]


def test_reference_identity_is_verified_against_local_bytes_only(tmp_path):
    from studio.project import digest

    data = read(EXAMPLE)
    original = tmp_path / "source.json"
    original.write_text('{"synthetic":true}')
    with pytest.raises(ValueError, match="SHA-256"):
        solve(data, reference=original)
    data["reference"]["sha256"] = digest(original)
    assert solve(data, reference=original)["reference_verified"] is True
    data["reference"]["kind"] = "photograph"
    with pytest.raises(ValueError, match="reference"):
        solve(data)
    with pytest.raises(ValueError, match="image"):
        solve(data, reference=original)


def test_real_reference_metadata_only():
    # Exercise the header check on an existing file. No pose or controls asserted for this photo.
    from studio.photo_match import _verify_reference
    from studio.project import digest

    path = ROOT / "episodes/habakkuk/assets/atlantic/G2411_troopship_convoy_1942.jpg"
    ref = dict(kind="photograph", sha256=digest(path), size_px=[740, 505], label="header only")
    assert _verify_reference(ref, path)
    with pytest.raises(ValueError, match="size"):
        _verify_reference(ref | dict(size_px=[505, 740]), path)


def test_cli_review_exit_and_immutable_output(tmp_path):
    bad = read(EXAMPLE)
    bad["controls"][0]["observed_px"][0] += 4
    file = tmp_path / "changed.json"
    file.write_text(json.dumps(bad))
    out = tmp_path / "result.json"
    result = run_cli(file, "--out", out)
    assert result.returncode == 1, result.stderr
    review = read(out)
    assert review["status"] == "review"
    assert review["camera"] is None
    again = run_cli(EXAMPLE, "--out", out)
    assert again.returncode == 2
    assert "exists" in again.stderr
    assert read(out) == review


def test_cli_receipt_identifies_algorithm_and_verified_source(tmp_path):
    from studio.project import digest

    d = read(EXAMPLE)
    d["reference"]["sha256"] = digest(EXAMPLE)
    path = tmp_path / "measurements.json"
    path.write_text(json.dumps(d))
    result = run_cli(path, "--reference", EXAMPLE)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["reference_verified"] is True
    assert report["solver"]["method"] == "SOLVEPNP_ITERATIVE"
    assert report["solver"]["opencv"]
    assert report["solver"]["numpy"]
    assert report["solver"]["tool_sha256"] == digest(ROOT / "studio/photo_match.py")
    assert report["solver"]["projection_sha256"] == digest(ROOT / "studio/lens_match.py")


def test_cli_invalid_measurements_leave_no_output(tmp_path):
    invalid = read(EXAMPLE)
    invalid["controls"][0]["visible"] = False
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(invalid))
    out = tmp_path / "result.json"
    result = run_cli(path, "--out", out)
    assert result.returncode == 2
    assert "visible" in result.stderr and "Traceback" not in result.stderr
    assert not result.stdout and not out.exists()


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Opt in to Blender projection only")
def test_blender_independently_checks_landscape_and_distorted_portrait(tmp_path):
    reports = [solve(read(EXAMPLE)), solve(portrait(True)[0])]
    files = [tmp_path / f"report-{i}.json" for i in range(2)]
    for report, path in zip(reports, files, strict=True):
        path.write_text(json.dumps(report))

    def check():
        return subprocess.run(
            [
                os.getenv("BLENDER", "blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python",
                ROOT / "examples/photo_match/check_blender.py",
                "--",
                *files,
            ],
            cwd=tmp_path,
            text=True,
            capture_output=True,
            timeout=60,
        )

    result = check()
    assert result.returncode == 0, result.stdout + result.stderr
    stats = [json.loads(s[6:]) for s in result.stdout.splitlines() if s.startswith("CHECK ")]
    assert [s["controls"] for s in stats] == [8, 10]
    assert all(s["max_ideal_error_px"] < 0.01 for s in stats)
    assert all(s["max_axis_element_error"] < 1e-5 for s in stats)
    reports[1]["camera"]["position"][1] += 1
    files[1].write_text(json.dumps(reports[1]))
    assert check().returncode != 0
    reports[1]["camera"]["position"][1] -= 1
    reports[1]["camera"]["shift"][0] += 0.05
    files[1].write_text(json.dumps(reports[1]))
    assert check().returncode != 0


def test_report_is_a_snapshot_when_reusing_the_measurements():
    data = read(EXAMPLE)
    report = solve(data)
    before = fingerprint(report)
    data["reference"]["label"] = "Next view"
    data["calibration"]["principal_px"][0] += 1
    data["controls"][0]["observed_px"][1] += 1
    data["size_px"][1] //= 2
    assert fingerprint(report) == before


@pytest.mark.parametrize("origin", [[450000, 4000000, 0], [1000000, 4000000, 1100000]])
def test_large_survey_origin_can_destroy_blender_precision(origin):
    data = read(EXAMPLE)
    for q in data["controls"]:
        q["world_m"] = (np.array(q["world_m"]) + origin).tolist()
    report = solve(data)
    assert report["status"] == "review"
    assert report["camera"] is None
    assert report["check"]["max_px"] < 0.005
    assert report["max_float32_drift_px"] > 0.25
    assert all(p["within_tolerance"] for p in report["residuals"])
    assert any(p["float32_drift_px"] > p["tolerance_px"] for p in report["residuals"])


def test_cli_declines_duplicate_json_keys(tmp_path):
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text(EXAMPLE.read_text().replace('"model":', '"model": "fisheye", "model":'))
    result = run_cli(duplicate)
    assert result.returncode == 2
    assert "Duplicate" in result.stderr and not result.stdout


def test_waterline_benchmark_requires_the_original_record(tmp_path):
    target = tmp_path / "reports"
    result = subprocess.run(
        [sys.executable, "-m", "examples.photo_match.waterline", EXAMPLE, "--reports", target],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 2 and "SHA-256" in result.stderr
    assert not target.exists()


@pytest.mark.skipif(not os.getenv("PIKA_WATERLINE_JSON"), reason="Supply the original camera metadata")
def test_each_waterline_sample_is_recovered_independently(tmp_path):
    target = tmp_path / "reports"
    args = [
        sys.executable,
        "-m",
        "examples.photo_match.waterline",
        os.environ["PIKA_WATERLINE_JSON"],
        "--reports",
        target,
    ]
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert summary["poses"] == 54 and summary["checks"] == 108
    assert summary["max_position_error_m"] < 0.0005
    assert summary["max_axis_element_error"] < 1e-5
    assert summary["max_check_error_px"] < 0.005
    assert summary["max_fit_error_px"] < 0.005
    reports = sorted(target.glob("*.json"))
    assert len(reports) == 54
    assert read(reports[0])["reference_verified"] is True
    assert read(reports[0])["input_sha256"] == fingerprint(read(EXAMPLE))
    assert subprocess.run(args, cwd=ROOT, capture_output=True).returncode == 2


def test_click_residual_and_world_rounding_can_combine_to_exceed_tolerance():
    data = read(EXAMPLE)
    for q in data["controls"]:
        q["world_m"] = (np.array(q["world_m"]) + [30000, 33000, 0]).tolist()
    data["controls"][7]["observed_px"][0] += 0.24
    report = solve(data)
    assert report["check"]["max_px"] < 0.25
    assert report["max_float32_drift_px"] < 0.25
    assert report["status"] == "review" and report["camera"] is None
    assert report["residuals"][7]["float32_error_px"] > 0.3
    assert report["review_ids"] == ["P8"]


def test_false_holdouts_that_collapse_onto_fit_points_in_blender():
    data = read(EXAMPLE)
    rows = data["controls"]
    for test, fit in ((0, 1), (7, 2)):
        for key in ("world_m", "observed_px"):
            rows[test][key] = [value + 1e-9 for value in rows[fit][key]]
    with pytest.raises(ValueError, match="distinct.*float32"):
        solve(data)


def test_explain_where_a_camera_is_extrapolating():
    from studio.photo_match import _coverage

    xy = np.array([[1, 1], [5, 1], [5, 4], [1, 4], [3, 3], [4, 3], [3, 1], [8, 2], [2, 2]], float)
    z = np.array([2, 3, 4, 5, 6, 7, 2, 5, 10], float)
    fit = np.arange(9) < 6
    result = _coverage(xy, z, fit, [10, 6], np.array(list("abcdefghi")))
    assert result["fit_hull_fraction"] == pytest.approx(12 / 60)
    assert result["fit_depth_range_m"] == [2, 7]
    assert result["checks_outside_hull"] == ["h"]
    assert result["checks_outside_depth"] == ["i"]


def test_report_distinguishes_conditioning_from_historical_proof():
    result = solve(read(EXAMPLE))
    assert result["coverage"]["fit_hull_fraction"] > 0
    assert result["coverage"]["fit_count"] == 6
    assert result["coverage"]["check_count"] == 2
    assert result["coverage"]["review"]
    assert result["status"] == "pass"


def test_clustered_checks_prompt_edge_review_even_with_enough_points():
    from studio.photo_match import _coverage

    fit = np.arange(16) < 12
    xy = np.vstack((np.array([[0, 0], [14, 0], [14, 14], [0, 14]]), np.tile([6, 6], (12, 1))))
    z = np.array([10, 20] + [15] * 14)
    record = _coverage(xy, z, fit, [3840, 1920], np.arange(16))
    assert record["fit_hull_fraction"] < 0.00003
    assert record["checks_outside_hull"] == [] and record["checks_outside_depth"] == []
    assert any("edge" in s for s in record["review"])
