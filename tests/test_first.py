"""Regress the copy-and-edit route for the four-second lighthouse exercise."""

import os
import shutil
import subprocess
import textwrap

import pytest

from studio import evidence, project, start, titles


EXAMPLE = project.ROOT / "examples" / "first"


@pytest.fixture
def newfilm(tmp_path, monkeypatch):
    (tmp_path / "episodes").mkdir()
    monkeypatch.setattr(project, "ROOT", tmp_path)
    home = start.create("newfilm", project.read(EXAMPLE / "brief.json"))
    shutil.copy(EXAMPLE / "tableau.py", home / "scenes")
    return project.Episode("newfilm")


def test_source_then_optional_captions_without_a_recording(newfilm):
    assert [(s.id, s.module, s.count) for s in newfilm.shots] == [("first", "tableau", 96)]
    assert project.label_schedule(newfilm) == [(0, 96, "Reconstruction")]
    assert evidence.build(newfilm, story=True)["review"]["record"]["shots"] == ["first"]
    shutil.copy(EXAMPLE / "captions.json", newfilm.home / "edit")
    assert [(c.start, c.end) for c in titles.load(newfilm)] == [(0, 48), (48, 96)]
    assert evidence.build(newfilm)["review"]["record"]["shots"] == ["first"]
    assert not (newfilm.home / "voice").exists()


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Needs Blender 4.2")
def test_cottage_clears_the_tower_and_the_two_caption_lines(newfilm, tmp_path):
    inspector = tmp_path / "inspect_first.py"
    inspector.write_text(
        textwrap.dedent("""
    import sys
    sys.path.insert(0,sys.argv[-1])
    import bpy, tableau
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.resolution_x,sc.render.resolution_y=324,576
    sc.frame_start,sc.frame_end=1,96
    tableau.build("first")
    tower=next(o for o in sc.objects if o.name.startswith("Cape Hatteras"))
    cottage=next(o for o in sc.objects if o.name.startswith("Keeper"))
    def screen(root):
        return [world_to_camera_view(sc,sc.camera,obj.matrix_world @ Vector(corner))
            for obj in root.children for corner in obj.bound_box]
    previous=1
    for f in range(1,97):
        sc.frame_set(f)
        if f==1:
            fixed=tower.matrix_world.copy()
        assert tower.matrix_world==fixed
        assert cottage.location.x <= previous + 1e-6
        previous=cottage.location.x
        for corner in sc.camera.data.view_frame(scene=sc):
            ray=sc.camera.matrix_world.to_quaternion() @ corner
            assert ray.z<0
            hit=sc.camera.location-ray*(sc.camera.location.z/ray.z)
            assert max(abs(hit.x),abs(hit.y))<200
            assert (hit-sc.camera.location).length<sc.camera.data.clip_end
        h,t=screen(cottage),screen(tower)
        assert min(p.y for p in h+t)>.343,(f,min(p.y for p in h+t))
        assert max(p.y for p in h+t)<.85,(f,max(p.y for p in h+t))
        assert min(p.x for p in h+t)>.07,(f,min(p.x for p in h+t))
        assert max(p.x for p in h+t)<.83,(f,max(p.x for p in h+t))
        if f>=49:
            assert max(p.x for p in h)<min(p.x for p in t),f
    print("clear at the change of card")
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
            "2",
            "-P",
            str(inspector),
            "--",
            str(newfilm.home / "scenes"),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0 and "clear at the change of card" in result.stdout, (
        result.stdout + result.stderr
    )
