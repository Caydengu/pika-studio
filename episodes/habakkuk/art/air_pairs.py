"""Recreate the two phone proofs for each material and the last act of the released film."""

from argparse import ArgumentParser
import json
from pathlib import Path
from hashlib import sha256
import subprocess as sp

import cv2
import numpy as np

from studio import graphics, look, titles, glints, context_test, excerpt
from studio.line_test import _load
from studio.project import Episode, digest, read, write, need, executable

CODES = {"original": "N5", "thin": "C8", "light": "D2", "clear": "P7"}
SIZE = (360, 640)


def context(ep, movie, start, stop, out):
    need(
        not any(q.start < start < q.end or q.start < stop < q.end for q in titles.load(ep)),
        "Avoid partial captions",
    )
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        excerpt._speech(ep, Path(tmp), start, stop - start, 0)
    sp.run(
        [
            executable("ffmpeg"),
            "-loglevel",
            "error",
            "-xerror",
            "-nostdin",
            "-n",
            "-threads",
            "4",
            "-i",
            str(movie),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-filter_threads",
            "2",
            "-vf",
            f"trim=start_frame={start}:end_frame={stop},setpts=PTS-STARTPTS,scale=360:640:flags=lanczos+accurate_rnd,setsar=1,format=yuv420p",
            "-af",
            f"atrim=start_sample={start * 2000}:end_sample={stop * 2000},asetpts=PTS-STARTPTS",
            "-movie_timescale",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-crf",
            "15",
            "-preset",
            "medium",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-g",
            "24",
            "-fps_mode",
            "cfr",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )
    row = context_test.measure(out, True)
    need(row["frames"] == stop - start, "Context lost pictures")
    return row


def pair(ep, movie, receipt, sc, base, views, key):
    s = ep.select("pipes")[0]
    take, offset = ep.take(s)
    config = look.for_timeline(ep)["pipes"]
    letter = CODES[key]
    source = base / ("view" + key)
    data = read(source / "study.json")
    need(
        data["source"] == digest(sc)
        and data["script"] == digest(Path(__file__).with_name("air_study.py")),
        "Study belongs to another scene or script",
    )
    need(
        (data["width"], data["height"], data["samples"], data["mode"]) == (360, 640, 16, key),
        "Use matching 16-sample proofs",
    )
    need([r["frame"] for r in data["frames"]] == list(range(51, 129)), "Check the cutaway range")
    first, last = 858, 944
    caps = {i: c.text for c in titles.load(ep) for i in range(c.start, c.end)}
    need(
        first not in caps
        and last not in caps
        and s.start == 820
        and s.end == 948
        and ep.local(s, 870) == 51,
        "Check the start, cutaway and final word",
    )
    cv2.setNumThreads(2)
    base_cmd = [
        executable("ffmpeg"),
        "-loglevel",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "360x640",
        "-framerate",
        "24",
        "-i",
        "pipe:0",
    ]

    def make(arr, audio):
        p = views / (letter + ("-second" if audio else "-first") + ".mp4")
        cmd = base_cmd.copy()
        if audio:
            cmd += [
                "-i",
                str(ep.path("audio", "master.wav")),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-af",
                f"atrim=start_sample={first * 2000}:end_sample={last * 2000},asetpts=PTS-STARTPTS",
                "-movie_timescale",
                "48000",
                "-c:a",
                "aac",
                "-b:a",
                "320k",
            ]
        else:
            cmd += ["-an"]
        cmd += [
            "-threads",
            "3",
            "-filter_threads",
            "1",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "12",
            "-g",
            "24",
            "-fps_mode",
            "cfr",
            "-movflags",
            "+faststart",
            str(p),
        ]
        with sp.Popen(cmd, stdin=sp.PIPE) as proc:
            for img in arr:
                proc.stdin.write(memoryview(img))
            proc.stdin.close()
            need(proc.wait() == 0, "Proof encode failed")
        meta = json.loads(
            sp.check_output(
                [executable("ffprobe"), "-v", "error", "-of", "json", "-show_streams", str(p)]
            )
        )["streams"]
        need(
            int(meta[0]["nb_frames"]) == len(arr)
            and meta[0]["r_frame_rate"] == "24/1"
            and len(meta) == 1 + int(audio),
            "Match proof timing",
        )
        aud = None
        if audio:
            need(
                int(meta[1]["duration_ts"]) == (last - first) * 2000
                and meta[1]["time_base"] == "1/48000",
                "Match sample count",
            )
            aud = sha256(
                sp.check_output(
                    [executable("ffmpeg"), "-v", "error", "-i", str(p), "-vn", "-f", "f32le", "-"]
                )
            ).hexdigest()
        return dict(movie=p.name, sha256=digest(p), frames=len(arr), audio=aud)

    bare = []
    cut = []
    inks = []
    for n in range(first, 948):
        x = ep.local(s, n)
        expected = receipt["source_frames"][n][0] if n < 870 else data["frames"][x - 51]["sha256"]
        path = (sc.parent if n < 870 else source) / f"{x:04d}.png"
        buf = path.read_bytes()
        need(sha256(buf).hexdigest() == expected, "Source frame changed")
        raw = cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
        if n < 870:
            raw = cv2.resize(raw, (360, 640), interpolation=cv2.INTER_AREA)
        need(raw is not None and raw.shape == (640, 360, 3), "Check RGB size")
        plate = look.process(raw, take.start + offset + n - s.start, config)
        if n >= 870:
            bare.append(plate.copy())
        if n < last:
            graphics.labels(ep, n, plate)
            if n in caps:
                titles.burn(plate, caps[n])
            cut.append(plate.copy())
        if n < 870:
            inks.append(sha256(plate.tobytes()).hexdigest())
    need(len(cut) == 86 and len(bare) == 78, "Incomplete plates")
    r, pack = glints.one_section(
        iter(bare), dict(start=870, end=948, shot="pipes", source_in=50), (360, 640)
    )
    result = dict(
        code=letter,
        mode=key,
        captioned_frames=[first, last],
        bare_frames=[870, 948],
        source=digest(sc),
        study=digest(source / "study.json"),
        movie=digest(movie),
        handles=inks,
        bare=make(bare, False),
        captioned=make(cut, True),
        glint=r["best"],
        tested=len(r["probes"]),
    )
    return result


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path)
    p.add_argument("scene", type=Path)
    p.add_argument("study", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--only", choices=(*CODES, "context"))
    a = p.parse_args()
    ep = Episode("habakkuk@feature")
    need(ep.fps == 24 and ep.sr == 48000, "Use the feature edit")
    receipt = _load(a.movie, ep)
    a.folder.mkdir(exist_ok=True, parents=True)
    for key, code in CODES.items():
        if a.only and a.only != key:
            continue
        report = a.folder / (code + ".json")
        need(not report.exists() and not report.is_symlink(), "Choose a new folder")
        data = pair(ep, a.movie, receipt, a.scene, a.study, a.folder, key)
        need(_load(a.movie, ep) == receipt, "Release changed")
        write(report, data)
        print(key, data["bare"]["sha256"], data["captioned"]["sha256"])
    if a.only in (None, "context"):
        report = a.folder / "context.json"
        need(not report.exists() and not report.is_symlink(), "Choose a new folder")
        clip = context(ep, a.movie, 617, ep.total, a.folder / "scene.mp4")
        need(_load(a.movie, ep) == receipt, "Release changed")
        write(report, dict(movie=receipt["movie_sha256"], frames=[617, ep.total], clip=clip))
        print("scene", clip)
    if a.only is None:
        rows = [read(a.folder / (code + ".json")) for code in CODES.values()]
        need(all(q["handles"] == rows[0]["handles"] for q in rows), "Match the opening handles")
        context_test.build(
            [
                (v, a.folder / (v + "-first.mp4"), a.folder / (v + "-second.mp4"))
                for v in sorted(CODES.values())
            ],
            a.folder / "scene.mp4",
            a.folder / "Habakkuk-Air.html",
        )


if __name__ == "__main__":
    main()
