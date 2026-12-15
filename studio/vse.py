"""Blender 4.2 Video Sequencer writer and separate read-back process for studio.timeline."""

import json
import os
from pathlib import Path
import sys
import bpy


def check(flag, message):
    if not flag:
        raise ValueError(message)


def title_for(i, label):
    # Blender 4.2 stores names in fixed byte fields. Leave room for the line
    # prefix on live text strips and keep the index even when truncating.
    name = f"{i:02d} · " + label.replace("\n", " ")
    return name.encode("utf8")[:59].decode("utf8", errors="ignore")


def frame_title(cue, i):
    return title_for(i, cue["text"])


def name_shot(row, i):
    return title_for(i, row["shot"])


def view(scene):
    """Make the edit and its preview the first thing visible on opening the file."""
    spaces = {
        a.spaces.active.view_type: a for a in bpy.context.screen.areas if a.type == "SEQUENCE_EDITOR"
    }
    area = spaces["SEQUENCER"]
    spaces["PREVIEW"].spaces.active.use_zoom_to_fit = True
    space = area.spaces.active
    space.show_region_ui = False
    space.show_region_channels = True
    space.show_frames = False
    space.show_seconds = True
    with bpy.context.temp_override(
        window=bpy.context.window, area=area, region=next(x for x in area.regions if x.type == "WINDOW")
    ):
        check("FINISHED" in bpy.ops.sequencer.view_all(), "Frame the edit")
    for screen in bpy.data.screens:
        for editor in screen.areas:
            if editor.type == "TEXT_EDITOR":
                editor.spaces.active.text = bpy.data.texts["00 · Read me"]
                editor.spaces.active.show_word_wrap = True
    scene.frame_set(1)


def words(ed, cue, row, title, font, ch, layout):
    # VSE multiline text uses a different line height. Separate lines preserve
    # the intended baselines. The image channel holds the final typesetting.
    body = cue["text"].splitlines()[::-1][row]
    t = ed.sequences.new_effect(
        ("L " if row == 0 else "U ") + title, "TEXT", ch, cue["start"] + 1, frame_end=cue["end"] + 1
    )
    t.font = font
    t.text = body
    t.font_size = layout["size"] + 1
    t.use_bold = True
    t.location = (layout["center"], 1 - (layout["base"] - row * layout["step"] - 25) / 1920)
    t.color = layout["ink"]
    t.use_shadow = True
    t.shadow_color = (0.032, 0.047, 0.065, 0.96)
    t.shadow_offset = 0.035
    t.shadow_blur = 0.16
    t.use_outline = True
    t.outline_color = t.color
    t.outline_width = 0.022
    t.color_tag = "COLOR_08"
    return t


def create(folder, plan):
    # Import only short relative names. Blender saves fixed-size path fields, and
    # replacing a long path afterwards can leave part of the old directory in the file.
    os.chdir(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from scene_delivery import _paths

    _paths()
    s = bpy.context.scene
    for obj in list(s.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    s.name = plan["episode"]
    s.render.fps = plan["fps"]
    s.render.fps_base = 1.0
    s.render.resolution_x, s.render.resolution_y = plan["size"]
    s.render.resolution_percentage = 100
    s.frame_start = 1
    s.frame_end = plan["frames"]
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.render.use_sequencer = True
    s.render.dither_intensity = 0.0
    s.sync_mode = "AUDIO_SYNC"
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format = "MPEG4"
    s.render.ffmpeg.codec = "H264"
    s.render.ffmpeg.constant_rate_factor = "HIGH"
    s.render.ffmpeg.audio_codec = "AAC"
    s.render.ffmpeg.audio_mixrate = plan["rate"]
    s.render.ffmpeg.audio_bitrate = 256
    s.render.ffmpeg.audio_channels = "STEREO"
    s.render.filepath = "//renders/Revision-"
    s.render.use_file_extension = True
    s["film_sha256"] = plan["captioned_sha256"]
    guide = bpy.data.texts.new("00 · Read me")
    guide.write((folder / "README.md").read_text(encoding="utf8"))
    guide.use_module = False
    bpy.context.preferences.filepaths.save_version = 0
    file = str(folder / "Edit.blend")
    # Establish a blend-relative base before opening or modifying the media.
    bpy.ops.wm.save_as_mainfile(filepath=file, compress=False, relative_remap=False)
    ed = s.sequence_editor_create()
    for i, stem in enumerate(plan["stems"], 1):
        rel = "Sound/" + stem + ".wav"
        a = ed.sequences.new_sound(stem, "//" + rel, i, 1)
        a.sound.filepath = "//" + rel
        a.show_waveform = True
        a.volume = 1
        a.color_tag = "COLOR_04" if stem == "dialogue" else "COLOR_05"
        ed.channels[i].name = stem.capitalize()
    picture = len(plan["stems"]) + 1
    for i, name in enumerate(["Picture", "Captions", "Live · lower", "Live · upper"], picture):
        ed.channels[i].name = name
        ed.channels[i].mute = i >= picture + 2
    for i, row in enumerate(plan["shots"], 1):
        title = name_shot(row, i)
        a = ed.sequences.new_movie(title, "//Picture.mp4", picture, 1)
        check(a.frame_duration == s.frame_end, "Wrong video length")
        a.frame_offset_start = row["start"]
        a.frame_offset_end = s.frame_end - row["end"]
        a.channel = picture
        a.filepath = "//Picture.mp4"
        a.color_tag = "COLOR_03" if row["kind"] == "archive" else "COLOR_06"
        s.timeline_markers.new(title, frame=1 + row["start"])
    font = bpy.data.fonts.load("//Typeface/SourceSans3.ttf")
    font.filepath = "//Typeface/SourceSans3.ttf"
    for i, c in enumerate(plan["captions"], 1):
        name = frame_title(c, i)
        a = ed.sequences.new_image(name, f"//Captions/{i:03d}.png", picture + 1, c["start"] + 1)
        a.frame_final_duration = c["end"] - c["start"]
        a.directory = "//Captions/"
        a.color_tag = "COLOR_02"
        for line in range(len(c["text"].splitlines())):
            words(ed, c, line, name, font, picture + 2 + line, plan["layout"])
    for strip in ed.sequences:
        strip.select = False
    ed.active_strip = ed.sequences[name_shot(plan["shots"][0], 1)]
    ed.active_strip.select = True
    view(s)
    bpy.ops.wm.save_as_mainfile(filepath=file, compress=False, relative_remap=False)


def verify(folder, plan, probe):
    """Fresh process, new directory, automatic execution off. Never change the artist file."""
    bpy.ops.wm.open_mainfile(filepath=str(folder / "Edit.blend"), load_ui=True, use_scripts=False)
    s = bpy.context.scene
    ed = s.sequence_editor
    check(
        (s.frame_start, s.frame_end, s.frame_current) == (1, plan["frames"], 1)
        and [s.render.resolution_x, s.render.resolution_y] == plan["size"]
        and s.render.fps == plan["fps"]
        and s.render.fps_base == 1
        and s.render.ffmpeg.audio_mixrate == plan["rate"]
        and s["film_sha256"] == plan["captioned_sha256"],
        "Wrong saved film clock or source",
    )
    check(not any(t.use_module for t in bpy.data.texts), "Unexpected script")
    check(
        {"SEQUENCER", "PREVIEW"}.issubset(
            {a.spaces.active.view_type for a in bpy.context.screen.areas if a.type == "SEQUENCE_EDITOR"}
        ),
        "Open the timeline on load",
    )
    found = []

    def strip(name, kind, ch, a, b):
        t = ed.sequences[name]
        check(
            (t.type, t.channel, t.frame_final_start, t.frame_final_end, t.mute)
            == (kind, ch, a + 1, b + 1, False),
            f"Changed strip {name}",
        )
        found.append(t.name)
        return t

    for i, k in enumerate(plan["stems"], 1):
        t = strip(k, "SOUND", i, 0, s.frame_end)
        check(
            t.sound.filepath == "//Sound/" + k + ".wav" and t.volume == 1 and not ed.channels[i].mute,
            "Check sound routing",
        )
    picture = len(plan["stems"]) + 1
    check(
        [ed.channels[i].mute for i in range(picture, picture + 4)] == [False, False, True, True],
        "Check the printed and editable tracks",
    )
    for i, row in enumerate(plan["shots"], 1):
        name = name_shot(row, i)
        t = strip(name, "MOVIE", picture, row["start"], row["end"])
        check(
            t.filepath == "//Picture.mp4"
            and t.frame_start == 1
            and s.timeline_markers[name].frame == row["start"] + 1,
            "Movie slipped",
        )
    for i, c in enumerate(plan["captions"], 1):
        name = frame_title(c, i)
        t = strip(name, "IMAGE", picture + 1, c["start"], c["end"])
        check(t.directory == "//Captions/" and t.elements[0].filename == f"{i:03d}.png", "Wrong card")
        for j, line in enumerate(reversed(c["text"].splitlines())):
            text = strip(
                ("L " if j == 0 else "U ") + name, "TEXT", picture + 2 + j, c["start"], c["end"]
            )
            check(text.text == line and text.font.filepath == "//Typeface/SourceSans3.ttf", "Wrong text")
    check(len(ed.sequences) == len(set(found)) == len(found), "Unexpected or duplicate strips")
    check(len(s.timeline_markers) == len(plan["shots"]), "Unexpected marker")
    check(
        "FINISHED"
        in bpy.ops.sound.mixdown(
            filepath=str(probe / "Play.wav"), container="WAV", codec="PCM", format="F32", accuracy=256
        ),
        "Could not mix the timeline",
    )
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.compression = 5

    def grab(n, label):
        s.frame_set(n + 1)
        s.render.filepath = str(probe / f"{label}{n:05d}.png")
        check("FINISHED" in bpy.ops.render.render(write_still=True), "Preview failed")

    for n in plan["probes"]:
        grab(n, "frame")
    for i in range(picture + 1, picture + 4):
        ed.channels[i].mute = not ed.channels[i].mute
    for n in plan["text_probes"]:
        grab(n, "live")
    (probe / "readback.json").write_text(
        json.dumps(
            dict(
                blender=bpy.app.version_string,
                strips=len(found),
                markers=len(s.timeline_markers),
                graphics=plan["probes"],
                live=plan["text_probes"],
            )
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    mode, folder, probe = sys.argv[sys.argv.index("--") + 1 :]
    base = Path(folder).resolve()
    cfg = json.loads((base / "Timeline.json").read_text(encoding="utf8"))
    if mode == "write":
        create(base, cfg)
    elif mode == "read":
        verify(base, cfg, Path(probe).resolve())
    else:
        raise ValueError("Choose write or read")
