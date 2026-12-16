"""The seven-shot pitch and the one-shot exercise use different clocks."""

import os
import shutil
import subprocess
from textwrap import dedent

import pytest
from studio import evidence, project, start

SAMPLE = project.ROOT / "examples" / "hatteras"


@pytest.fixture
def episode(tmp_path, monkeypatch):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    home = start.create("hatteras", project.read(SAMPLE / "brief.json"))
    shutil.copy(SAMPLE / "tableau.py", home / "scenes")
    return project.Episode("hatteras")


def test_pick_the_camera_and_its_sources(episode):
    assert [s.id for s in episode.shots] == [
        "roller",
        "stripe",
        "distance",
        "tower",
        "roof",
        "neighbours",
        "evening",
    ]
    assert "first" in [line["id"] for line in episode.lines]
    close = episode.shots[-1]
    assert (close.start, close.end, close.module) == (960, 1056, "tableau")
    assert episode.local(close, 960) == 1 and episode.local(close, 1055) == 96
    page = evidence.build(episode, story=True)
    assert "evening" in page["review"]["move"]["shots"]
    assert page["review"]["beacon"]["shots"] == ["evening"]
    assert (432, 1056, "Reconstruction") in project.label_schedule(episode)


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Needs Blender 4.2")
def test_turn_the_head_without_pulsing_the_light(episode, tmp_path):
    inspector = tmp_path / "inspect_evening.py"
    inspector.write_text(
        dedent("""
        import sys,math
        sys.path.insert(0,sys.argv[-1])
        import bpy,tableau
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Vector
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc=bpy.context.scene
        sc.render.resolution_x,sc.render.resolution_y,sc.render.fps=324,576,24
        sc.frame_start,sc.frame_end=1,96
        try: tableau.build("first")
        except ValueError: pass
        else: raise AssertionError("Rehearsal accidentally accepted the narration ID")
        tableau.build("evening")
        lights=[o for o in sc.objects if o.type=="LIGHT" and o.data.type=="POINT"]
        assert len(lights)==2
        rotor=lights[0].parent
        assert rotor is not None and rotor==lights[1].parent
        power=[o.data.energy for o in lights]
        assert min(power)>0
        tip=sc.objects["Rod"]
        for f in range(1,97):
            sc.frame_set(f)
            a=rotor.rotation_euler.z
            if f==1:
                angle=a
                eye=sc.camera.matrix_world.copy()
            assert abs(a-angle-(f-1)*math.tau/(15*24))<1e-5
            assert [o.data.energy for o in lights]==power
            projected=[world_to_camera_view(sc,sc.camera,tip.matrix_world@Vector(v)) for v in tip.bound_box]
            assert all(p.z>0 and 0.4<p.x<0.6 and p.y<0.85 for p in projected),f
        assert sc.camera.matrix_world!=eye
        print("evening camera and lighting checked")
    """)
    )
    result = subprocess.run(
        [
            project.executable("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "2",
            "--python-exit-code",
            "1",
            "-P",
            str(inspector),
            "--",
            str(episode.home / "scenes"),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0 and "evening camera and lighting checked" in result.stdout, (
        result.stdout + result.stderr
    )
