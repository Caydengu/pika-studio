"""Cut a 2:1 camera study using checked frames and a sample-accurate stereo mix."""

import argparse
import contextlib
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2
import numpy as np
import soundfile as sf

from . import angles, look
from .project import digest, executable, fingerprint, need, read, write
from .verify import verify


@dataclass(frozen=True)
class Range:
    id: str
    start: int
    end: int
    first: int

    def local(self):
        """Blender numbers start at one and include both end frames."""
        return range(self.first, self.first + self.end - self.start)


class Study:
    sr = 48000

    def __init__(self, cameras, edit, width, samples=None, *, revised=None, revised_samples=None):
        need(
            "revision" not in cameras,
            "Supply the original cameras first and use --revised for the exterior",
        )
        if revised is None:
            need(revised_samples is None, "Supply a revised unit for its samples")
            updated = frozenset()
        else:
            from .surfacing import check_parent, check_revision

            check_revision(revised)

            updated = check_parent(cameras, revised)
        keys = {"title", "description", "fps", "shots"}
        need(
            isinstance(edit, dict) and keys <= edit.keys() <= keys | {"look", "reframes"},
            "Check edit keys",
        )
        for tag in ("title", "description"):
            need(
                isinstance(edit[tag], str) and edit[tag].strip() and "\x00" not in edit[tag],
                "Add a title and description",
            )
        self.writers = cameras.get("writers", {})
        plan = angles.check_plan(cameras["plan"])
        self.fps = edit["fps"]
        need(
            type(self.fps) is int and self.fps == plan["fps"] and self.sr % self.fps == 0,
            "Match the recording and use a whole sample count per frame",
        )
        need(isinstance(edit["shots"], list) and edit["shots"], "List the camera ranges")
        self.data = {k: v for k, v in edit.items() if k != "shots"}
        self.total = 0
        self.width = width
        self.shots = []
        self.sources = {}
        reframes = edit.get("reframes", {})
        need(
            type(reframes) is dict and all(type(row) is dict for row in reframes.values()),
            "Check replacement cameras",
        )
        for row in edit["shots"]:
            need(
                isinstance(row, dict) and row.keys() == {"camera", "first", "last"},
                "Use camera, first and last",
            )
            name = row["camera"]
            need(isinstance(name, str) and name not in self.sources, "Use distinct cameras")
            if name in updated:
                budget = revised_samples if revised_samples is not None else samples
                spec = angles.spec(revised, name, width, budget, reframe=reframes.get(name))
            else:
                spec = angles.spec(cameras, name, width, samples, reframe=reframes.get(name))
            a, b = row["first"], row["last"]
            need(
                type(a) is int and type(b) is int and 1 <= a <= b <= plan["frames"], "Check camera range"
            )
            stop = self.total + b - a + 1
            self.shots.append(Range(name, self.total, stop, a))
            self.sources[name] = spec
            self.total = stop
        need(reframes.keys() <= self.sources.keys(), "Unused replacement camera")
        need(not updated or updated.intersection(self.sources), "No revised camera in the cut")
        self.mix_samples = self.total * (self.sr // self.fps)
        self.seconds = self.total / self.fps
        self.grade = look.for_timeline(self)

    def size(self, percent):
        need(percent == 100, "Camera studies use their rendered size")
        return self.width, self.width // 2

    @staticmethod
    def output(path):
        return Path(path)


def _check_sync(study, sync):
    """Bind optional Foley cues to the exact camera script and edit sample."""
    need(isinstance(sync, dict) and set(sync) == {"writers", "actions"}, "Check the sync receipt")
    writers = sync["writers"]
    need(
        isinstance(writers, dict)
        and writers
        and all(
            isinstance(v, str) and len(v) == 64 and study.writers.get(k) == v for k, v in writers.items()
        ),
        "Remix for the recorded animation source",
    )
    actions = sync["actions"]
    need(isinstance(actions, list) and actions, "Supply the recorded actions")
    shots = {s.id: s for s in study.shots}
    for a in actions:
        need(
            isinstance(a, dict)
            and set(a) == {"camera", "frame", "sample"}
            and isinstance(a["camera"], str)
            and a["camera"] in shots,
            "Unknown action or view",
        )
        shot = shots[a["camera"]]
        f = a["frame"]
        need(
            type(f) in (int, float) and shot.first <= f < shot.first + shot.end - shot.start,
            "Action outside the camera trim",
        )
        sample = round((shot.start + f - shot.first) * (study.sr // study.fps))
        need(
            type(a["sample"]) is int and a["sample"] == sample and 0 <= sample < study.mix_samples,
            "Action moved relative to the master sample clock",
        )


def _mix_hash(audio):
    info = audio.parent / "mix.json"
    need(not info.is_symlink(), "Use a direct sound receipt")
    return digest(info) if info.exists() else None


def check_sound(episode, edit, audio):
    need(audio.is_file() and not audio.is_symlink(), "Choose a local PCM mix")
    info = sf.info(audio)
    need(
        info.format == "WAV"
        and info.channels == 2
        and info.samplerate == episode.sr
        and info.frames == episode.mix_samples,
        "The WAV must match the picture to the sample at 48 kHz stereo",
    )
    value = digest(audio)
    mix = audio.parent / "mix.json"
    if mix.exists():
        reference = read(mix)
        need(reference["tracks"]["master"]["sha256"] == value, "Master differs from mix.json")
        need(reference["plan"] == digest(edit), "Remix the edited camera plan")
        if "sync" in reference:
            _check_sync(episode, reference["sync"])
    return value


def plates(study, root):
    """Hold the expected digest from the frame sidecar. Recheck bytes at decode."""
    for shot in study.shots:
        spec = study.sources[shot.id]
        folder = angles.stage_path(root, spec)
        recipe = folder / "recipe.json"
        need(
            recipe.is_file() and not recipe.is_symlink() and read(recipe) == spec,
            "Check recipe for " + shot.id,
        )
        for n in shot.local():
            need(
                angles.frame_good(folder, n, study.width, fingerprint(spec)),
                f"Missing or changed {shot.id} frame {n}",
            )
            name = folder / f"{n:04d}.png"
            meta = read(name.with_suffix(".json"))
            yield name, dict(camera=shot.id, local=n, sha256=meta["sha256"])


def decode(study, index, path, row):
    data = path.read_bytes()
    need(sha256(data).hexdigest() == row["sha256"], f"Frame changed after check at {index}")
    pixels = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    need(pixels is not None and pixels.shape[1::-1] == study.size(100), f"Invalid image at {index}")
    return look.process(pixels, index, study.grade[row["camera"]])


def command(study, audio, movie, crf):
    need(type(crf) is int and 0 <= crf <= 35, "Choose a CRF from 0 to 35")
    vf = "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    args = [
        executable("ffmpeg"),
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{study.width}x{study.width // 2}",
        "-framerate",
        str(study.fps),
        "-i",
        "pipe:0",
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
    ]
    args += "-threads 6 -filter_threads 2 -c:a aac -b:a 384k -ar 48000 -vf".split() + [vf]
    args += (
        "-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:v libx264 -preset".split()
        + ["slow" if study.width >= 1920 else "fast"]
    )
    args += [
        "-crf",
        str(crf),
        "-g",
        str(study.fps * 2),
        "-fps_mode",
        "cfr",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=" + study.data["title"],
        "-metadata",
        "comment=" + study.data["description"],
        str(movie),
    ]
    return args


def conform(
    source, edit, root, audio, output, width, samples=None, crf=14, *, revised=None, revised_samples=None
):
    """Publish one bundle. A failed render or check leaves the previous cut intact."""
    source, root, output = map(angles._direct, (source, root, output))
    need(
        not output.exists() and not output.is_relative_to(source) and not output.is_relative_to(root),
        "Choose an unused output folder outside the recording and frames",
    )
    pack = angles.source_data(source)
    plan = read(edit)
    extra = None
    if revised is not None:
        revised = angles._direct(revised)
        need(not output.is_relative_to(revised), "Keep the movie outside its camera packages")
        extra = angles.source_data(revised)
    study = Study(pack, plan, width, samples, revised=extra, revised_samples=revised_samples)
    mix_receipt = _mix_hash(audio)
    mix = check_sound(study, edit, audio)
    frames = list(plates(study, root))
    need(len(frames) == study.total, "Check source ranges")
    output.parent.mkdir(exist_ok=True, parents=True)
    cv2.setNumThreads(2)
    with tempfile.TemporaryDirectory(prefix="study-", dir=output.parent) as scratch:
        stage = Path(scratch) / "export"
        stage.mkdir()
        movie = stage / "film.mp4"
        with subprocess.Popen(command(study, audio, movie, crf), stdin=subprocess.PIPE) as child:
            for i, (path, row) in enumerate(frames):
                pixels = decode(study, i, path, row)
                child.stdin.write(np.ascontiguousarray(pixels))
        need(child.returncode == 0, "FFmpeg failed to encode the study")
        with contextlib.redirect_stdout(sys.stderr):
            result = verify(study, movie)
        need(
            angles.source_data(source) == pack
            and (extra is None or angles.source_data(revised) == extra)
            and read(edit) == plan
            and digest(audio) == mix
            and _mix_hash(audio) == mix_receipt,
            "An input changed during the edit",
        )
        need(not result["near_static"], "Check duplicate frames in camera motion")
        data = dict(
            schema="pika-study-v1",
            purpose="Standalone camera study. Review the cut and sound before sharing.",
            unit=fingerprint(pack),
            edit=plan,
            recipes=study.sources,
            frames=[row for _, row in frames],
            audio_sha256=mix,
            mix_receipt_sha256=mix_receipt,
            crf=crf,
            movie_sha256=result["sha256"],
            checks_sha256=digest(stage / "film.checks.json"),
        )
        if extra is not None:
            data["revision"] = dict(unit=fingerprint(extra), **extra["revision"])
        write(stage / "film.study.json", data)
        need(not output.exists(), "Output folder already exists")
        stage.rename(output)
    return output / "film.mp4"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("source", "edit", "frames", "audio", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--width", type=int, required=True)
    p.add_argument("--samples", type=int)
    p.add_argument("--crf", type=int, default=14)
    p.add_argument("--revised", type=Path, help="Matched unit for the Habakkuk exterior shots")
    p.add_argument("--revised-samples", type=int, help="Sample override for the revised shots")
    a = p.parse_args()
    print(
        conform(
            a.source,
            a.edit,
            a.frames,
            a.audio,
            a.output,
            a.width,
            a.samples,
            a.crf,
            revised=a.revised,
            revised_samples=a.revised_samples,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, RuntimeError) as exc:
        sys.exit(f"Pika · {exc}")
