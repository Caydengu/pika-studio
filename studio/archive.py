"""Make a portable ZIP from an artist delivery or the reviewed audio stems."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import uuid
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, BadZipFile

from .backends import ocean_backend
from .frame_guide import table
from .package_motion import validate, _writer
from .project import digest, Episode, fingerprint, need, read
from .renderer import folder, recipe, package_inputs, package_ok
from .sound import checked_master, levels_for

LIST = "SHA256SUMS"


def _valid(key):
    need(isinstance(key, str) and key and not any(ord(c) < 32 for c in key), "Invalid archive name")
    name = PurePosixPath(key)
    need(
        key.casefold() != LIST.casefold()
        and name.parts
        and not name.is_absolute()
        and ".." not in name.parts
        and name.as_posix() == key
        and "\\" not in key
        and ":" not in key,
        f"Invalid archive name {key!r}",
    )


def inspect_archive(path):
    """Check every stream without extracting it. Compare the external SHA separately."""
    with ZipFile(path) as z:
        keys = z.namelist()
        need(
            len(keys) == len(set(k.casefold() for k in keys)) and LIST in keys,
            "Missing or duplicate archive members",
        )
        listed = {}
        for row in z.read(LIST).decode("utf8").splitlines():
            checksum, _, name = row.partition("  ")
            _valid(name)
            need(re.fullmatch(r"[0-9a-f]{64}", checksum) and name not in listed, "Bad checksum row")
            listed[name] = checksum
        need(listed and set(keys) == set(listed) | {LIST}, "Unlisted or missing archive files")
        for name, checksum in listed.items():
            with z.open(name) as f:
                need(
                    hashlib.file_digest(f, "sha256").hexdigest() == checksum,
                    f"Bad archive checksum for {name}",
                )
    return listed


def publish(target, files):
    """Never publish a partial archive, overwrite a prior cut or include unchecked files."""
    target = Path(target)
    need(files, "Supply inputs to archive")
    need(
        target.suffix.lower() == ".zip" and not target.exists() and not target.is_symlink(),
        f"{target} already exists or needs a .zip extension",
    )
    for key, value in files.items():
        _valid(key)
        need(
            isinstance(value, bytes)
            or (isinstance(value, Path) and value.is_file() and not value.is_symlink()),
            "Expected regular files or in-memory bytes",
        )
    expected = {
        k: hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else digest(v) for k, v in files.items()
    }
    target.parent.mkdir(exist_ok=True, parents=True)
    stage = target.with_name(f".{uuid.uuid4().hex}.zip")
    try:
        with ZipFile(stage, "x", ZIP_DEFLATED, compresslevel=4, allowZip64=True) as z:
            for name, value in sorted(files.items()):
                if isinstance(value, bytes):
                    z.writestr(name, value)
                else:
                    z.write(
                        value,
                        arcname=name,
                        compress_type=ZIP_STORED if name.endswith(".blend") else ZIP_DEFLATED,
                    )
            z.writestr(LIST, "".join(f"{h}  {k}\n" for k, h in sorted(expected.items())))
        need(inspect_archive(stage) == expected, "Archive differs from the source payload")
        os.link(stage, target)
    finally:
        stage.unlink(missing_ok=True)
    return target


def _credits(ep, audio=False):
    return {
        "Credits/" + p.parent.name + ".md": p
        for p in sorted((ep.home / "assets").glob("*/CREDITS.md"))
        if (p.parent.name == "sound") == audio
    }


def _notes(ep, body):
    return (
        f"# {ep.data['title']}\n\n"
        + body.strip()
        + "\n\nRead the production notes at [Pika Studio](https://github.com/Caydengu/pika-studio).\n"
        "The file SHA256SUMS covers the contents of this archive. Compare its external archive digest before opening.\n"
    ).encode("utf8")


def motion(ep, name, *, also=()):
    ep.require_source()
    shot = ep.select(name)[0]
    need(shot.id == name and ocean_backend(shot), "Choose one animated ocean shot")
    root = ep.path("motion", name)
    scene, record = validate(root)
    need(
        record["recipe_sha256"] == fingerprint(recipe(ep, shot, 200)) and record["writer"] == _writer(),
        "Bake the changed animation before packaging it",
    )
    files = {name + "/" + rel: root / rel for rel in [*record["files"], "manifest.json"]}
    files.update(_credits(ep))
    files["README.md"] = motion_notes(ep, shot, scene.name, also)
    return files


def motion_notes(ep, shot, filename, also=()):
    if shot in ep.pickups:
        interval = f"This pickup has {shot.count} local frames at {ep.fps} fps."
    else:
        interval = f"Local frames 1 through {shot.count} correspond to frames {shot.start} through {shot.end - 1} of the **{ep.seconds:.2f}-second source cut only** at {ep.fps} fps."
    return _notes(
        ep,
        f"""
Extract the complete archive. Open `{shot.id}/{filename}` in Blender 4.2 with automatic script execution disabled. Keep the `cache` directory next to the Blender file. Change the render device for your machine before rendering.

**{shot.kind.capitalize()}** · {shot.purpose}

{interval} This file contains the scene before the film’s optical treatment, lettering and sound.

The camera, materials and lighting are editable. The water has been recorded in Geometry Nodes. Scrub freely. The shutter settings for each mesh are in `motion.json`. Camera and transform blur stay active. Deformation blur follows the source scene. Interpolation between frames can differ from the continuous solver on fast spray. To change the waves, regenerate from the source. The recorded geometry and verification results are listed alongside the scene.

{table(ep, also, {shot.id})}
""",
    )


def views(ep, source):
    """Share the verified lenses, Blender scene and cache as a single unit."""
    from .angles import verify, writers
    from .surfacing import check_revision

    ep.require_source()
    source = Path(source)
    record = verify(source)
    plan = record["plan"]
    name = plan["source"]
    shot = ep.select(name)[0]
    need(
        name == shot.id
        and record.get("recipe") == fingerprint(recipe(ep, shot, 200))
        and record.get("writers") == writers(plan)
        and ep.fps == plan["fps"]
        and shot.count == plan["frames"],
        "Rebuild these cameras from the selected episode and recording",
    )
    check_revision(record)
    note = plan.get("note", "")
    if "revision" in record:
        note += "\n\nThis copy includes the revised ice and horizon. Use the waterline, wash and at_sea cameras from this file for the exterior sequence. Keep the base archive separate when extracting."
    files = {"Views/" + key: source / key for key in [*record["files"], "manifest.json"]}
    files.update(_credits(ep))
    cameras = "\n".join(f"* **{c['title']}** · `{c['id']}` · {c['lens']} mm" for c in plan["angles"])
    files["README.md"] = _notes(
        ep,
        f"""
## {plan["title"]}

{note}

Extract everything before opening `Views/Views.blend` in Blender 4.2.9 LTS. Leave automatic script execution off. Choose your render device, then change Resolution Percentage to 25 for a quick preview. Keep an untouched copy of the extracted directory for verification.

Expand **Moving cameras** in the Outliner. Select a camera and press **Ctrl Numpad 0** over the 3D Viewport. Press **F12** to render that camera. All angles cover the same {plan["frames"]} local frames of the {name} take at {ep.fps} fps. They show simultaneous action. The ocean is baked. Move the whole Views folder whenever you copy the file.

{cameras}

Camera poses, focus, lenses, recorded file hashes and the original recipe are in `Views/manifest.json`. [Camera and playback guide](https://github.com/Caydengu/pika-studio/blob/main/docs/ANGLES.md).
""",
    )
    return files


def scene_list(ep, pickups=False):
    for i, shot in enumerate(ep.shots, 1):
        if not ocean_backend(shot):
            yield f"{i:02d}-{shot.id}", shot, f"{shot.start}–{shot.end - 1}"
    if pickups:
        need(ep.pickups, "This episode has no pickup shots")
        for shot in ep.pickups:
            if ocean_backend(shot):
                continue
            yield f"pickup-{shot.id}", shot, f"Local 1–{shot.count}"


def native(ep, *, pickups=False, also=()):
    from .records import record_for

    ep.require_source()
    files = _credits(ep)
    entries = []
    for key, shot, timing in scene_list(ep, pickups):
        if record := record_for(ep, shot, distribute=True):
            files[f"Sources/{shot.id}.json"] = (
                json.dumps(record, ensure_ascii=False, indent=2) + "\n"
            ).encode()

        stage = folder(ep, shot, 200)
        spec = recipe(ep, shot, 200)
        file = stage / (shot.id + ".blend")
        need(package_ok(file, package_inputs(spec)), f"Missing or stale scene for {shot.id}")
        files[key + ".blend"] = file
        files["Receipts/" + key + ".json"] = file.with_suffix(".blend.json")
        entries.append(f"| {key}.blend | {timing} | {shot.kind} | {shot.purpose} |")
    need(entries, "No native scenes to package")
    files["README.md"] = _notes(
        ep,
        f"""
These scenes use native Blender animation. Scenes with a recorded ocean have separate downloads. Open with Blender 4.2 and automatic script execution disabled. The project files contain the cameras, materials and lighting. Text, optical treatment and sound are added at assembly.

Each Blender timeline starts at one. The first table gives inclusive frames in the **{ep.seconds:.2f}-second source cut** at {ep.fps} fps, counted from zero. Rows marked Local are additional shots on their own Blender clocks. Source records for archive material are in Sources/ when present.

| File | Source cut or local | Status | Action |
|---|---|---|---|
"""
        + "\n".join(entries)
        + "\n\n"
        + table(ep, also, {s.id for _, s, _ in scene_list(ep, pickups)}),
    )
    return files


def stems(ep):
    master = checked_master(ep)
    metadata = master.with_suffix(".json")
    receipt = read(metadata)
    names = {"dialogue", "master", *levels_for(ep)}
    files = {name + ".wav": master.with_name(name + ".wav") for name in names}
    need(
        {k: digest(v) for k, v in files.items()} == receipt["hashes"],
        "The mix stems changed. Remix first.",
    )
    files.update(_credits(ep, True))
    if ep.parent and ep.data.get("parent_stems"):
        for key, credit in _credits(ep.parent, True).items():
            files["Source/" + key] = credit
    files["master.json"] = metadata
    files["README.md"] = _notes(
        ep,
        f"""
All WAV files are stereo at {ep.sr} Hz, starting at sample zero. The film has {ep.mix_samples:,} samples per channel. Align every stem at the start, leave the faders at unity and mute master.wav. Use master.wav alone to hear the printed mix.

Check the episode’s sound credits before reusing the dialogue, music or effects. The mix receipt records the sources, timing and levels used to print the stems.
""",
    )
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", default="habakkuk")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--variant")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--motion", metavar="SHOT")
    selection.add_argument(
        "--views", type=Path, metavar="FOLDER", help="Reopen and pack an installed camera set"
    )
    selection.add_argument("--stems", action="store_true")
    selection.add_argument("--native", action="store_true")
    selection.add_argument("--check", type=Path)
    parser.add_argument(
        "--also",
        action="append",
        default=[],
        metavar="EPISODE@EDIT",
        help="Include edition frame ranges in a scene guide",
    )
    parser.add_argument("--pickups", action="store_true", help="Include the optional native shots")
    parser.add_argument(
        "--current", action="store_true", help="Compare checked ZIP contents with this episode's sources"
    )
    parser.add_argument("--camera-plan", type=Path, help="Alternative camera plan for --check --current")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    need(not args.also or args.native or args.motion, "Use --also with --native or --motion")
    need(not args.pickups or args.native, "Use --pickups with --native")
    need(not args.current or args.check, "--current requires an archive to check")
    need(not args.camera_plan or args.current, "--camera-plan requires --check --current")
    if args.check:
        files = inspect_archive(args.check)
        print(f"Read and verified {len(files)} files")
        if args.current:
            from .package_check import current

            source = Episode(args.episode, args.variant, args.build_root)
            role = current(source, args.check, files, args.camera_plan)
            print(f"Matched {role} receipts against {args.episode} sources")
        return
    need(args.out, "Set --out to a new ZIP path")
    ep = Episode(args.episode, args.variant, args.build_root)
    if args.motion or args.native:
        ep.require_source()
    ep.output(args.out)
    if args.views:
        need(
            not args.out.resolve().is_relative_to(args.views.resolve()),
            "Export outside the camera folder",
        )
        payload = views(ep, args.views)
    else:
        payload = (
            motion(ep, args.motion, also=args.also)
            if args.motion
            else native(ep, pickups=args.pickups, also=args.also)
            if args.native
            else stems(ep)
        )
    path = publish(args.out, payload)
    print(f"{digest(path)}  {path.name}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, BadZipFile, RuntimeError) as exc:
        sys.exit(f"Pika · {exc}")
