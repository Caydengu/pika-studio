"""Rehearse headroom with numerical signals only. No scene or video is rendered."""

import json
import os
from pathlib import Path
import struct

import pytest

from studio import linear
from studio.project import Episode, read


def test_plan_accounts_for_rgba_half_and_never_touches_the_render_cache(tmp_path, monkeypatch):
    ep = Episode("habakkuk", build_root=tmp_path)
    monkeypatch.setattr(linear.renderer, "run_blender", lambda *args: pytest.fail("plan rendered"))
    plan = linear.plan(ep, "threshold")
    assert plan["frames"] == [1, 27, 54]
    assert plan["rgba_half_bytes"] == 2160 * 3840 * 8 * 3
    assert plan["recipe"]["size"] == [2160, 3840] and plan["recipe"]["samples"] == 108
    assert plan["recipe"]["shot"]["id"] == "threshold"
    assert plan["bracket_ev"] == -3
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "kw",
    [
        {"frames": "0"},
        {"frames": "55"},
        {"scale": True},
        {"scale": 201},
        {"samples": 0},
        {"samples": True},
        {"device": "nope"},
        {"bracket": True},
        {"bracket": 0},
        {"bracket": -14},
        {"bracket": float("nan")},
        {"bracket": float("-inf")},
    ],
)
def test_bad_plans_fail_before_launch(kw):
    with pytest.raises(ValueError):
        linear.plan(Episode("habakkuk"), "threshold", **kw)


def test_ranges_come_from_the_artist_episode():
    with pytest.raises(ValueError, match="source episode"):
        linear.plan(Episode("habakkuk@breath"), "threshold")
    with pytest.raises(ValueError, match="one shot"):
        linear.plan(Episode("habakkuk"), "all")


def test_plan_tracks_changed_renderer_inputs(monkeypatch):
    ep = Episode("habakkuk")
    original = linear.plan(ep, "threshold", scale=100, frames="2,9", samples=128)
    assert original["frames"] == [2, 9]
    assert original["recipe"]["samples"] == 128
    get = linear.renderer.recipe
    monkeypatch.setattr(linear.renderer, "recipe", lambda *args: get(*args) | {"shader": "revised"})
    with pytest.raises(ValueError, match="changed"):
        linear.current(ep, original)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"corrupt",
        b"\x76\x2f\x31\x01" + struct.pack("<I", 2) + b"name\0string\0" + struct.pack("<I", 2**31),
    ],
)
def test_malformed_or_oversized_header(tmp_path, data):
    p = tmp_path / "test.exr"
    p.write_bytes(data)
    with pytest.raises(ValueError, match="EXR"):
        linear.inspect_header(p, [16, 16])


def test_cli_defaults_to_a_plan(monkeypatch, capsys):
    monkeypatch.setattr(linear.renderer, "run_blender", lambda *args: pytest.fail("should not launch"))
    linear.main(["--episode", "habakkuk", "--shot", "threshold", "--frames", "all"])
    data = json.loads(capsys.readouterr().out)
    assert (
        data["selected"] == 54 and data["status"] == "planned" and data["rgba_half_bytes"] == 3583180800
    )


BLENDER = pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="opt-in Blender I/O only")


@BLENDER
def test_linear_io_distinguishes_values_lost_in_the_display_copy():
    result = linear.calibrate()
    assert result["status"] == "calibrated"
    assert result["render_calls"] == 0
    assert result["opaque_result"]
    assert result["input_values"] == result["reloaded_values"]
    assert result["reloaded_values"][-1] >= 256
    assert result["changed_display_values"] >= 5
    assert len(set(result["display"][-4:])) < 4
    assert result["display"] != result["bracket"]
    assert len(result["runtime"]["config_sha256"]) == 64
    assert result["header"] == dict(channels=["A", "B", "G", "R"], storage="half", compression="ZIP")


@BLENDER
def test_calibrated_store_detects_changes_to_any_of_the_three_files(tmp_path):
    summary = linear.calibrate(retain=tmp_path / "study")
    stage = tmp_path / "study"
    record = read(stage / "receipt.json")
    assert record["schema"] == "pika-linear-v1" and record["plan"]["operation"] == "calibrate"
    assert linear.verify(stage)["status"] == "verified"
    assert summary["render_calls"] == 0
    for path in sorted(stage.glob("0001.*")):
        saved = path.read_bytes()
        path.write_bytes(saved[:-1])
        with pytest.raises(ValueError):
            linear.verify(stage)
        path.write_bytes(saved)
    assert len(list(stage.glob("0001.*"))) == 3
    with pytest.raises((ValueError, FileExistsError)):
        linear.calibrate(retain=stage)


@BLENDER
def test_bad_report_and_unsupported_format_are_detected(tmp_path):
    stage = tmp_path / "study"
    linear.calibrate(retain=stage)
    exr = stage / "0001.exr"
    with pytest.raises(ValueError, match="EXR"):
        linear.inspect_header(exr, [123, 432])
    raw = bytearray(exr.read_bytes())
    offset = raw.index(b"chlist\0") + len(b"chlist\0") + 4 + 2
    raw[offset : offset + 4] = struct.pack("<i", 2)
    exr.write_bytes(raw)
    with pytest.raises(ValueError, match="EXR"):
        linear.inspect_header(exr, linear.calibration_size())
    Path(stage / "receipt.json").write_text("{}")
    with pytest.raises(ValueError, match="receipt"):
        linear.verify(stage)


@BLENDER
def test_reject_true_transparency_but_accept_fully_composited_image(tmp_path):
    stage = tmp_path / "test"
    linear.calibrate(retain=stage)
    checked = read(stage / "receipt.json")
    row = checked["report"]["frames"][0]
    assert row["stats"]["alpha_range"] == [1.0, 1.0]
    assert row["colour"]["transparent_pass"] is True
    row["stats"]["alpha_range"] = [0.5, 1.0]
    with pytest.raises(ValueError, match="opaque"):
        linear._check_run(checked["report"], checked["plan"])


def test_a_failed_capture_has_no_receipt_or_pending_job_and_keeps_progress_off_stdout(
    tmp_path, monkeypatch, capsys
):
    ep = Episode("habakkuk", build_root=tmp_path)
    folder = tmp_path / "study"
    binary = tmp_path / "fake"
    binary.write_bytes(b"test fixture, never executed")
    monkeypatch.delenv("OCIO", raising=False)
    monkeypatch.setattr(linear, "executable", lambda *args: str(binary))
    monkeypatch.setattr(linear.renderer, "preflight_swell", lambda *args: None)
    plan = linear.plan(ep, "threshold")

    def fake_launch(cmd, env, log, affected):
        assert read(Path(cmd[-1]))["plan"] == plan
        assert log == folder / "study.log"
        assert affected == []
        assert "SWELL_CACHE" in env
        print("PIKA linear threshold 1", flush=True)
        raise RuntimeError("interrupted")

    monkeypatch.setattr(linear.renderer, "run_blender", fake_launch)
    with pytest.raises(RuntimeError, match="interrupted"):
        linear._run(folder, plan, ep)
    assert not (folder / "receipt.json").exists()
    assert not (folder / "job.json").exists()
    output = capsys.readouterr()
    assert output.out == ""
    assert "PIKA linear" in output.err


def test_no_capture_for_other_colour_management_config(tmp_path, monkeypatch):
    ep = Episode("habakkuk", build_root=tmp_path)
    monkeypatch.setenv("OCIO", "different-config")
    monkeypatch.setattr(linear.renderer, "run_blender", lambda *args: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError, match="bundled"):
        linear._run(tmp_path / "study", linear.plan(ep, "threshold"), ep)
    assert not (tmp_path / "study").exists()


@BLENDER
def test_failed_bracket_cannot_leave_a_good_receipt_or_pass_verification(tmp_path, monkeypatch):
    import shutil
    from studio import project

    stage = tmp_path / "calibration"
    linear.calibrate(retain=stage)
    shutil.copyfile(stage / "0001.png", stage / "0001.low.png")
    record = read(stage / "receipt.json")
    record["files"]["0001.low.png"] = record["files"]["0001.png"]
    record.pop("receipt_sha256")
    project.write(stage / "receipt.json", record | {"receipt_sha256": project.fingerprint(record)})
    with pytest.raises(ValueError, match="display response"):
        linear.verify(stage)

    original = linear.renderer.run_blender
    other = tmp_path / "repeat"

    def flatten(*args):
        original(*args)
        shutil.copyfile(other / "0001.png", other / "0001.low.png")

    monkeypatch.setattr(linear.renderer, "run_blender", flatten)
    with pytest.raises(ValueError, match="display response"):
        linear.calibrate(retain=other)
    assert not (other / "receipt.json").exists()


@BLENDER
def test_worker_binds_measurements_before_any_later_frames_can_replace_them(tmp_path, monkeypatch):
    from studio import project

    folder = tmp_path / "control"
    original = linear.renderer.run_blender

    def truncate(*args):
        original(*args)
        path = folder / "0001.exr"
        path.write_bytes(path.read_bytes()[:-12])

    monkeypatch.setattr(linear.renderer, "run_blender", truncate)
    with pytest.raises(ValueError, match="worker"):
        linear.calibrate(retain=folder)
    assert not (folder / "receipt.json").exists()
    monkeypatch.setattr(linear.renderer, "run_blender", original)
    folder = tmp_path / "retained"
    linear.calibrate(retain=folder)
    receipt = read(folder / "receipt.json")
    assert receipt["report"]["frames"][0]["sha256"] == {
        k: v["sha256"] for k, v in receipt["files"].items()
    }
    receipt["report"]["frames"][0]["sha256"]["0001.exr"] = "a" * 64
    receipt.pop("receipt_sha256")
    project.write(folder / "receipt.json", receipt | {"receipt_sha256": project.fingerprint(receipt)})
    with pytest.raises(ValueError, match="worker"):
        linear.verify(folder)


@BLENDER
def test_an_all_black_bracket_or_wrong_exposure_fails_even_if_the_codes_all_drop(tmp_path):
    from PIL import Image

    folder = tmp_path / "test"
    linear.calibrate(retain=folder)
    low = folder / "0001.low.png"
    with Image.open(low) as image:
        for transform in [lambda x: 0, lambda x: x // 2]:
            image.point(transform).save(low)
            with pytest.raises(ValueError, match="display response"):
                linear._display_response(folder)


def _measured_run():
    control = linear._control()
    row = dict(
        frame=1,
        colour=dict(bracket=-3, linear="Linear Rec.709", view="AgX", display="sRGB"),
        stats=dict(alpha_range=[1.0, 1.0], at_half_limit=False, reloaded_values=control["signal"]),
    )
    runtime = read(Path(__file__).resolve().parents[1] / "research/audit/calibration.json")["runtime"]
    return control, dict(runtime=runtime, frames=[row], render_calls=0)


@pytest.mark.parametrize(
    "key,invalid",
    [
        ("compute", "METAL"),
        ("compute", "cpu"),
        ("blender", ""),
        ("build", "   "),
        ("config_sha256", "ef" * 31),
        ("colour_folder_sha256", "g" * 64),
        ("executable_sha256", None),
    ],
)
def test_reject_contradictory_device_and_missing_runtime_fields(key, invalid):
    spec, data = _measured_run()
    linear._check_run(data, spec)
    data["runtime"][key] = invalid
    with pytest.raises(ValueError, match="runtime"):
        linear._check_run(data, spec)


def test_auto_record_cannot_leave_an_unknown_backend():
    spec, data = _measured_run()
    spec["device"] = "auto"
    data["runtime"]["compute"] = "OPTIX"
    linear._check_run(data, spec)
    for bad in [{}, data["runtime"] | {"compute": "AUTO"}, None]:
        with pytest.raises(ValueError, match="runtime"):
            linear._check_run(data | dict(runtime=bad), spec)


def test_per_frame_guard_checks_render_settings_even_after_scene_setup(monkeypatch):
    from types import SimpleNamespace as NS
    import sys
    import runpy

    scene = NS(render=NS(engine="CYCLES"), cycles=NS(samples=16, device="CPU"))
    prefs = NS(compute_device_type="OPTIX", devices=[NS(type="OPTIX", use=True)])
    ctx = NS(scene=scene, preferences=NS(addons={"cycles": NS(preferences=prefs)}))
    monkeypatch.setitem(sys.modules, "bpy", NS(context=ctx))
    guard = runpy.run_path(str(linear.DRIVER))["check_settings"]
    guard(scene, "CPU", 16)
    for target, key, value in [
        (scene.cycles, "samples", 1),
        (scene.cycles, "device", "GPU"),
        (scene.render, "engine", "OTHER"),
    ]:
        original = getattr(target, key)
        setattr(target, key, value)
        with pytest.raises(ValueError):
            guard(scene, "CPU", 16)
        setattr(target, key, original)
    scene.cycles.device = "GPU"
    guard(scene, "OPTIX", 16)
    prefs.devices[0].use = False
    with pytest.raises(ValueError):
        guard(scene, "OPTIX", 16)
    prefs.devices[0].use = True
    prefs.compute_device_type = "CUDA"
    with pytest.raises(ValueError):
        guard(scene, "OPTIX", 16)
