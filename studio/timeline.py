"""Create an editable HD Blender timeline from a checked master and its matching picture track."""

import argparse
from dataclasses import asdict
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image
import cv2
import numpy as np
import soundfile as sf

from . import archive, caption_delivery, caption_parity, compare_edits, provenance, sizes, style, titles
from .null_test import _residual
from .project import ROOT, Episode, need, read, digest, write, executable
from .records import record_for

WRITER = Path(__file__).with_name("vse.py")


def caption_image(text, target):
    """Unpremultiply the delivery plate once. Blender composites the straight-alpha PNG."""
    y, remain, bgr = titles.plate(text, 1080, 1920)
    alpha = 1 - remain
    rgba = np.zeros((1920, 1080, 4), np.uint8)
    region = rgba[y : y + len(alpha)]
    rgb = np.divide(bgr[:, :, ::-1], alpha, out=np.zeros_like(bgr), where=alpha > 0)
    region[:, :, :3] = (rgb + 0.5).clip(0, 255).astype(np.uint8)
    region[:, :, 3] = (alpha[:, :, 0] * 255 + 0.5).astype(np.uint8)
    Image.fromarray(rgba).save(target, compress_level=3)


def _clean_pair(ep, movie, picture):
    """Use the caption audit and a verified clean release without relying on the render cache."""
    cuts = [p.with_suffix(".cut.json") for p in (movie, picture)]
    hashes = [digest(path) for path in cuts]
    film_hash = caption_delivery.check_inputs(ep, movie)
    audit = read(movie.with_suffix(".picture.json"))
    need(
        audit["schema"] == "pika-caption-picture-v1"
        and audit["episode"] == ep.name
        and audit["status"] == "pass"
        and audit["flags"] == []
        and audit["movie_sha256"] == film_hash
        and audit["cut_sha256"] == hashes[0]
        and audit["frames"] == ep.total
        and audit["captions"] == len(titles.load(ep)),
        "Run studio.caption_delivery on this captions-only movie and cut",
    )
    checks = read(movie.with_suffix(".checks.json"))
    need(
        checks["scope"] == "technical"
        and checks["kind"] == "master"
        and checks["sha256"] == film_hash
        and checks["bytes"] == movie.stat().st_size
        and checks["decoded_frames"] == ep.total
        and checks["duration"] == ep.seconds
        and checks["fps"] == ep.fps
        and (checks["width"], checks["height"]) == ep.size(100)
        and checks["rate"] == ep.sr
        and checks["samples_per_channel"] == ep.mix_samples,
        "Expected technical checks for the same HD master",
    )
    compare_edits._checked(picture)
    clean_hash = provenance.check_release(ep, picture, "clean", ep.size(100))
    film, clean = map(read, cuts)
    # Font, style and compositor inputs differ by design. Both receipts above
    # were checked separately against the current checkout for their own mode.
    shared = ("shots", "audio", "scale", "samples_override", "native", "crf", "size")
    need(
        clean_hash != film_hash
        and all(film["inputs"][k] == clean["inputs"][k] for k in shared)
        and film["png_sha256"] == clean["png_sha256"]
        and film["source_frames"] == clean["source_frames"],
        "Use matched source frames, approvals, mix and encoding settings",
    )
    need(sizes._audio(movie) == sizes._audio(picture), "Different decoded sound on the clean copy")
    need(hashes == [digest(path) for path in cuts], "Cut receipt changed during the check")


def sources(ep, movie, *, captions_only=False):
    need(ep.size(100) == (1080, 1920) and ep.sr == 48000, "Use an HD portrait edit at 48 kHz")
    if captions_only:
        picture = movie.with_name(movie.stem + "-clean.mp4")
        _clean_pair(ep, movie, picture)
    else:
        picture = movie.with_name(movie.stem + "-graphics.mp4")
        for p in (movie, picture):
            compare_edits._checked(p)
        caption_parity._release_pair(ep, [movie, picture], ep.size(100))
    sounds = archive.stems(ep)
    tracks = [p.stem for k, p in sounds.items() if k.endswith(".wav") and k != "master.wav"]
    order = ["dialogue", "score", "wire", "foley"]
    tracks = sorted(tracks, key=lambda k: (order.index(k) if k in order else len(order), k))
    need(
        0 < len(tracks) <= 24
        and len({k.lower() for k in tracks}) == len(tracks)
        and all(len(k.encode("utf8")) <= 48 for k in tracks),
        "Use short distinct audio names",
    )
    files = {
        "Picture.mp4": picture,
        "Typeface/SourceSans3.ttf": titles.FACE,
        "Typeface/OFL.txt": titles.FACE.with_name("OFL.txt"),
        **{"Sound/" + k + ".wav": sounds[k + ".wav"] for k in tracks},
        **{"Sound/" + k: p for k, p in sounds.items() if k.endswith(".md") and k != "README.md"},
        **{"Picture/" + k: v for k, v in archive._credits(ep.parent or ep).items()},
        "Sound/master.json": sounds["master.json"],
    }
    cue = titles.load(ep)
    need(
        cue and all(len(line.encode("utf8")) <= 240 for c in cue for line in c.text.splitlines()),
        "Use concise caption lines",
    )
    shots = [
        dict(
            shot=s.id,
            kind=s.kind,
            start=s.start,
            end=s.end,
            first_blender_frame=ep.local(s, s.start),
            last_blender_frame=ep.local(s, s.end - 1),
        )
        for s in ep.shots
    ]
    records = {}
    for s in ep.shots:
        if record := record_for(ep, s):
            ref = ep.sources["references"][record["reference"]]
            records[s.id] = dict(record=record, catalogue=ref["url"], locator=ref["locator"])
    sample = {s.start for s in ep.shots} | {s.end - 1 for s in ep.shots}
    mid = [(c.start + c.end - 1) // 2 for c in cue]
    live = {mid[0], mid[-1], mid[max(range(len(cue)), key=lambda n: len(cue[n].text))]}
    plate = style.CAPTION
    layout = dict(
        size=plate["size"],
        step=plate["line_step"],
        center=plate["center"],
        base=round(1920 * plate["baseline"]),
        ink=[v / 255 for v in style.colour(plate["ink"])[::-1]] + [1],
    )
    plan = dict(
        schema="pika-sequencer-v1",
        episode=ep.name,
        title=ep.data["title"],
        captioned_sha256=digest(movie),
        picture_mode="clean" if captions_only else "graphics-only",
        frames=ep.total,
        fps=ep.fps,
        rate=ep.sr,
        size=list(ep.size(100)),
        stems=tracks,
        shots=shots,
        archives=records,
        captions=[asdict(c) for c in cue],
        layout=layout,
        probes=sorted(sample | set(mid)),
        text_probes=sorted(live),
        sha256={k: digest(v) for k, v in files.items()},
        writer_sha256=digest(WRITER),
        path_cleaner_sha256=digest(WRITER.with_name("scene_delivery.py")),
        exporter_sha256=digest(Path(__file__)),
    )
    return plan, files


def guide(plan):
    if plan["picture_mode"] == "clean":
        picture = (
            "uses the clean movie without captions, source labels or a measurement line. "
            "Keep the archive credit and reconstruction details in the description."
        )
    else:
        picture = "uses the graphics movie with source labels and any measurement line."
    records = ""
    if plan["archives"]:
        records = "## Archive material\n\n"
        for name, info in plan["archives"].items():
            row = info["record"]
            records += (
                f"**{name}** · {row['date']} · {row['credit']}\n\n"
                f"{row['subject']} {row['treatment']}\n\n"
                f"Catalogue · {info['catalogue']}\n\n"
                f"Check Picture/Records/{name}.json for the source identity, terms and approved use. "
                "Only the edited picture is included. Review any new use separately.\n\n"
            )
    return f"""# {plan["title"]}

Open Edit.blend in Blender 4.2.9 with automatic script execution off. Keep this entire folder together. Save a working copy before experimenting. Space plays the edit. The markers identify the first frame of each shot.

## Choose a track

- **Picture** {picture} The {len(plan["shots"])} strips use different ranges of the same file. Its audio is not routed. A trim beyond a cut reveals the neighbouring shot. Use the original scenes to make new frames.
- **Captions** shows the finished transparent artwork. Move each card as one strip or switch that channel off.
- **Live · lower** and **Live · upper** are muted. To rewrite words, mute Captions, enable both Live channels, select a text strip, press N and edit Text under Strip. Each line is separate. A single line uses the lower channel. Blender approximates the studio lettering. Check line breaks and contrast again. Use the repository for a final typeset pass.
- **Sound** runs from frame 1 at unity. Each stem is stereo at {plan["rate"]:,} Hz and includes the original level moves. The approved mix is available separately. Do not add the sound from Picture.mp4 to these tracks.

{records}## Locate the source

Timeline.json lists zero-based half-open film ranges and the corresponding one-based frames in each source Blender scene. In the sequencer, add one to a film frame. There are {plan["frames"]:,} frames at {plan["fps"]} fps. Captions.srt describes the original timing. It will not update after you move a strip.

The project is for editorial changes and preview. If playback drops frames, switch the preview to half size. Pausing on the cut gives the most reliable view. Use the supplied master for the approved film. This project plays already encoded images. A new Blender render changes the compression. Check the end sample of a new audio export before muxing it. The check in Playback.json covers the included version.

Made with synthetic narration. See the included credits and https://github.com/Caydengu/pika-studio for the historical sources and editable 3D scenes.
"""


def stage(folder, plan, files):
    folder.mkdir()
    for k, src in files.items():
        dest = folder / k
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        need(digest(dest) == plan["sha256"][k], f"Changed input {k}")
    for name, info in plan["archives"].items():
        write(folder / "Picture" / "Records" / (name + ".json"), info)
    (folder / "Captions").mkdir()
    srt = []
    for i, c in enumerate(plan["captions"], 1):
        caption_image(c["text"], folder / "Captions" / f"{i:03d}.png")
        a, b = [titles.timestamp(c[k], plan["fps"]) for k in ("start", "end")]
        srt.append(f"{i}\n{a} --> {b}\n{c['text']}\n\n")
    (folder / "Captions.srt").write_text("".join(srt), encoding="utf8")
    (folder / "README.md").write_text(guide(plan), encoding="utf8")
    write(folder / "Timeline.json", plan)


def blender(mode, folder, scratch):
    cmd = [
        executable("blender"),
        "--factory-startup",
        "--app-template",
        "Video_Editing",
        "--disable-autoexec",
        "-b",
        "-t",
        "4",
        "--python-exit-code",
        "11",
        "-P",
        str(WRITER),
        "--",
        mode,
        str(folder),
        str(scratch),
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=scratch)
    log = result.stdout.decode("utf8", errors="replace")
    if result.returncode or any(
        k in log
        for k in ("anim file doesn't exist", "Can't find font", "Traceback (most recent call last)")
    ):
        raise RuntimeError("Blender " + mode + " failed. " + log[-2200:])


def check_audio(folder, scratch, plan):
    data, rate = sf.read(scratch / "Play.wav")
    frames = plan["frames"] * plan["rate"] // plan["fps"]
    need(
        data.ndim == 2
        and rate == plan["rate"]
        and data.shape[1] == 2
        and 0 <= len(data) - frames <= 256
        and np.isfinite(data).all(),
        "Short or changed editor mix",
    )
    mix = np.zeros((frames, 2))
    for k in plan["stems"]:
        audio, sr = sf.read(folder / "Sound" / (k + ".wav"))
        need(sr == rate and audio.shape == mix.shape and np.isfinite(audio).all(), "Bad stem " + k)
        mix += audio
    residual = _residual(data[:frames], mix, rate)
    need(residual["peak_24bit_steps"] <= 4, "Editor routing or timing changed")
    return dict(rate=rate, compared_per_channel=frames, trailing_samples=len(data) - frames, **residual)


def compare_frames(folder, scratch, plan):
    targets = set(plan["probes"])
    live = set(plan["text_probes"])
    result = []
    source = cv2.VideoCapture(str(folder / "Picture.mp4"), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    try:
        need(source.isOpened(), "Cannot decode picture track")
        for n in range(plan["frames"]):
            need(source.grab(), f"Missing picture {n}")
            if n not in targets:
                continue
            ok, expected = source.retrieve()
            need(ok and expected.shape == (1920, 1080, 3), "Wrong picture grid")
            cue = next((c for c in plan["captions"] if c["start"] <= n < c["end"]), None)
            if n in live:
                draft = _preview(scratch / f"live{n:05d}.png")
                need(
                    cue and np.count_nonzero(cv2.absdiff(draft, expected)[1180:1540] > 50) > 200,
                    f"No live text at frame {n}",
                )
            if cue:
                titles.burn(expected, cue["text"])
            actual = _preview(scratch / f"frame{n:05d}.png")
            loss = cv2.absdiff(actual, expected)
            peak = int(loss.max())
            mean = float(loss.mean())
            need(peak <= 5 and mean < 0.2, f"Check frame {n}. Peak {peak}, average {mean:.5f}")
            result.append(dict(frame=n, mean=round(mean, 6), peak=peak))
        need(not source.grab() and len(result) == len(targets), "Unexpected frame count")
    finally:
        source.release()
    return result


def _preview(file):
    with Image.open(file) as image:
        need(image.size == (1080, 1920) and image.mode == "RGB", "Wrong Blender output")
        return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def export(ep, movie, target, *, captions_only=False):
    target = Path(target).absolute()
    need(
        target.suffix.lower() == ".zip"
        and not target.exists()
        and not target.is_symlink()
        and target.resolve() == target
        and (target.is_relative_to(ROOT / "build") or not target.is_relative_to(ROOT)),
        "Choose a new ZIP in build or outside the checkout",
    )
    ep.output(target)
    plan, files = sources(ep, Path(movie), captions_only=captions_only)
    target.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="sequence-", dir=target.parent) as temp:
        scratch = Path(temp).resolve()
        folder = scratch / "Original"
        stage(folder, plan, files)
        print("Writing the timeline", flush=True)
        blender("write", folder, scratch)
        saved = (folder / "Edit.blend").read_bytes()
        need(
            saved.startswith(b"BLENDER")
            and not any(
                x.encode() in saved for x in {str(folder), scratch.name, str(Path.home())} if len(x) > 2
            ),
            "Unexpected absolute path in the project",
        )
        moved = scratch / "A relocated edit"
        folder.rename(moved)
        print("Opening in a fresh Blender process", flush=True)
        blender("read", moved, scratch)
        result = read(scratch / "readback.json")
        need(
            result["graphics"] == plan["probes"] and result["live"] == plan["text_probes"],
            "Incomplete readback",
        )
        result["sound"] = check_audio(moved, scratch, plan)
        print("Checking picture and lettering", flush=True)
        result["comparison"] = compare_frames(moved, scratch, plan)
        result["blend_sha256"] = digest(moved / "Edit.blend")
        write(moved / "Playback.json", result)
        need(
            plan == sources(ep, Path(movie), captions_only=captions_only)[0],
            "Source changed during export",
        )
        need(all(digest(moved / k) == v for k, v in plan["sha256"].items()), "Changed media")
        members = {p.relative_to(moved).as_posix(): p for p in moved.rglob("*") if p.is_file()}
        return archive.publish(target, members)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path, help="HD master beside its matching picture track and receipts")
    p.add_argument(
        "--captions-only",
        action="store_true",
        help="Use the audited captions-only master and -clean.mp4 instead of the labelled pair with -graphics.mp4",
    )
    p.add_argument("--episode", required=True)
    p.add_argument("--build-root", type=Path)
    p.add_argument("--variant")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    ep = Episode(a.episode, a.variant, a.build_root)
    path = export(ep, a.movie, a.out, captions_only=a.captions_only)
    print(digest(path), path)


if __name__ == "__main__":
    main()
