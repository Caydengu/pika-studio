"""A separate clock, source ledger, set of instruments and voice through the same editor."""

import os
from pathlib import Path
import subprocess
import textwrap

import pytest
import soundfile as sf

from studio import archive, dialogue, evidence, events, renderer, sound, titles
from studio.cuecheck import check_guards
from studio.project import Episode, executable, read, write
from studio.scriptcheck import check_transcript


def test_second_episode_keeps_illustrations_separate_from_speech(tmp_path):
    ep = Episode("greenwich", build_root=tmp_path)
    check_transcript(ep)
    assert ep.seconds == 16 and ep.total == 384
    assert [s.start for s in ep.shots] == [0, 56, 181, 291]
    check_guards(ep, titles.load(ep))
    for s in ep.shots:
        assert renderer.recipe(ep, s, 30)["size"] == [324, 576]
    facts = evidence.build(ep)
    assert facts["review"]["gpo"]["lines"] == []
    assert facts["review"]["gpo"]["shots"] == ["dial"]
    assert "Picture reference only." in evidence.markdown(facts, "gpo")
    assert "rival" in facts["review"]["bt"]["lines"]
    assert facts["review"]["rsm"]["lines"] == ["use"]
    assert events.marks(ep)["dial_stop"]["local"] == 25
    stamp = events.marks(ep)["noon"]
    assert (stamp["frame"], stamp["local"]) == (361, 71)
    voice = dialogue.lock(ep)
    clip = read(voice.with_suffix(".words.json"))
    assert len(clip) == 36
    assert clip[-1]["start"] < stamp["time"] < clip[-1]["end"]


def test_single_effect_and_voice_only_print(tmp_path):
    ep = Episode("greenwich", build_root=tmp_path)
    sound.mix(ep)
    initial = sound.checked_master(ep)
    assert sf.info(initial).frames == 768000
    package = archive.stems(ep)
    assert set(x for x in package if x.endswith(".wav")) == {"foley.wav", "dialogue.wav", "master.wav"}
    assert "Credits/sound.md" in package
    ep.data["mix"] = {}
    with pytest.raises(ValueError, match="changed"):
        sound.checked_master(ep)
    sound.mix(ep)
    assert "foley.wav" not in archive.stems(ep)


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Needs Blender 4.2")
def test_local_takes_share_a_mechanical_clock(tmp_path):
    ep = Episode("greenwich", build_root=tmp_path)
    spec = tmp_path / "clock.json"
    write(
        spec,
        dict(
            noon=ep.data["events"]["noon"],
            path=str(ep.home / "scenes"),
            fps=ep.fps,
            shots=[renderer.recipe(ep, sh, 30) for sh in ep.shots],
        ),
    )
    inspector = tmp_path / "desk.py"
    inspector.write_text(
        textwrap.dedent("""
        import bpy,json,sys,math
        from pathlib import Path
        data=json.loads(Path(sys.argv[-1]).read_text())
        sys.path.insert(0,data["path"])
        sys.path.insert(0,sys.argv[-2])
        from blender import prepare
        import desk
        for recipe in data["shots"]:
            sc,_=prepare(recipe,"cpu")
            sh=recipe["shot"]
            desk.build(sh["id"])
            assert sc.camera.data.lens>0
            if sh["id"]=="dial":
                wheel=sc.objects["Finger plate • at rest"]
                tray=[]
                for frame in range(1,sc["beat_dial_stop"]+3):
                    sc.frame_set(frame)
                    tray.append(math.degrees(wheel.rotation_euler.z))
                assert abs(tray[0]+263)<0.01
                assert all(after>before for before,after in zip(tray[:24],tray[1:25]))
                assert max(abs(a) for a in tray[24:])<0.01
                assert sc.objects["Handset"].location.x<-140
            for local in (1,sc.frame_end//2,sc.frame_end):
                sc.frame_set(local)
                elapsed=(sh["start"]+local-1-data["noon"])/data["fps"]
                for name,period in [("Hours | spade",43200),("Minutes | lance",3600),("Seconds | counterpoised",60)]:
                    angle=sc.objects[name].rotation_euler.z
                    assert abs(angle+math.tau*elapsed/period)<1e-5
                assert sc.camera.data.dof.focus_distance>sc.camera.data.clip_start
                assert not bpy.app.handlers.frame_change_pre
        print("Four cameras, one clock")
    """)
    )
    result = subprocess.run(
        [
            executable("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "3",
            "--python-exit-code",
            "11",
            "-P",
            str(inspector),
            "--",
            str(Path(renderer.DRIVER).parent),
            str(spec),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0 and "Four cameras, one clock" in result.stdout, (
        result.stdout + result.stderr
    )
