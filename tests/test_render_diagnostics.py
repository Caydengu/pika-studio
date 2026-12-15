"""Control for the silent black material observed in the first convoy proof."""

import os
import sys

import pytest

from studio.renderer import fatal_render_message, run_blender


@pytest.mark.parametrize(
    "line",
    [
        b'Cycles: out of SVM stack space, shader "Atlantic | white water" too big.',
        b"Traceback (most recent call last):",
        b"CUDA error: invalid value",
        b"Error: Missing image texture",
    ],
)
def test_detects_fatal_diagnostic(line):
    assert fatal_render_message(line)
    assert not fatal_render_message(b"Fra:30 | Time:00:01.22 | Finishing")


def test_valid_file_with_shader_error_cannot_survive(tmp_path):
    log = tmp_path / "blender.log"
    frame = tmp_path / "0002.png"
    control = tmp_path / "0001.png"
    control.touch()
    cmd = [
        sys.executable,
        "-c",
        "from pathlib import Path;import sys;Path(sys.argv[1]).write_bytes(b'pixels');"
        "print('Cycles: out of SVM stack space',file=sys.stderr,flush=True)",
        str(frame),
    ]
    with pytest.raises(RuntimeError, match="SVM stack"):
        run_blender(cmd, os.environ.copy(), log, [frame])
    assert not frame.exists()
    assert next(tmp_path.glob("rejected-*/0002.png")).read_bytes() == b"pixels"
    assert control.exists()
    assert "SVM stack" in log.read_text()


def test_render_success_and_failure_modes(tmp_path):
    good = tmp_path / "good.log"
    run_blender([sys.executable, "-c", "print('Time: 00:00.54')"], os.environ.copy(), good, [])
    assert good.read_text().strip() == "Time: 00:00.54"
    with pytest.raises(RuntimeError, match="exited 9"):
        run_blender(
            [sys.executable, "-c", "raise SystemExit(9)"], os.environ.copy(), tmp_path / "bad.log", []
        )


def test_traceback_keeps_the_cause_before_quarantine(tmp_path):
    log = tmp_path / "scene.log"
    frame = tmp_path / "0001.png"
    frame.touch()
    # Blender can write a valid frame even when a frame change handler dies.
    # Leave a gap after the header so an immediate terminate loses the cause.
    script = """
import time
print('Traceback (most recent call last):', flush=True)
time.sleep(.06)
print('  File "hero.py", line 451, in mesh')
print('UnboundLocalError: local variable rim was referenced before assignment', flush=True)
"""
    with pytest.raises(RuntimeError, match="UnboundLocalError"):
        run_blender([sys.executable, "-c", script], os.environ.copy(), log, [frame])
    message = next(tmp_path.glob("rejected-*/error.txt")).read_text()
    assert "hero.py" in message and "variable rim" in message
    assert not frame.exists()
    assert "UnboundLocalError" in log.read_text()
