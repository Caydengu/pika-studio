"""Find the closest projected mesh to an editorial label on one or more verified cuts."""

import argparse
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

from .compare_edits import _checked
from .graphics import _label_bounds
from .project import Episode, digest, executable, fingerprint, label_schedule, need, read, write
from .provenance import audio_input, cut_inputs
from . import renderer

WORKER = Path(__file__).with_name("clearance_geometry.py")


def _prepare(paths, label, match, siblings):
    need(match.strip() and label.strip() and paths, "Specify a label, matching geometry and a movie")
    jobs = {}
    films = []
    for movie in paths:
        _, identity, _, _ = _checked(movie)
        record = read(movie.with_suffix(".cut.json"))
        data = record["inputs"]
        ep = Episode(data["episode"], data["variant"])
        need(
            data["graphics"] and identity["sha256"] == record["movie_sha256"],
            "Choose an edition with the overlay",
        )
        now = cut_inputs(
            ep,
            ep.shots,
            data["mode"],
            data["scale"],
            data["samples_override"],
            data["native"],
            data["crf"],
            audio_input(ep),
        )
        need(now == data, "Use the source revision that made the film")
        frames = {n for start, stop, t in label_schedule(ep) if t == label for n in range(start, stop)}
        need(frames, "No frames carry this label")
        w, h = data["size"]
        measure = [w, h, list(_label_bounds(label, w, h))]
        film = dict(
            episode=ep.name,
            sha256=identity["sha256"],
            fps=ep.fps,
            frames=len(frames),
            size=[w, h],
            box=measure[-1],
            intervals=[],
        )
        for s, r in zip(ep.shots, data["shots"], strict=True):
            selected = [i for i in range(s.start, s.end) if i in frames]
            if not selected:
                continue
            key = r["recipe_sha256"]
            if key not in jobs:
                recipe = renderer.recipe(ep, s, data["scale"], data["samples_override"])
                root = renderer.folder(ep, s, data["scale"], data["samples_override"])
                path = root / (s.id + ".blend")
                need(
                    fingerprint(recipe) == key
                    and renderer.package_ok(path, renderer.package_inputs(recipe)),
                    f"Rebuild a checked packed scene for {s.id} with --blend",
                )
                jobs[key] = dict(
                    file=str(path),
                    shot=s.id,
                    match=match,
                    siblings=siblings,
                    recipe=key,
                    sha256=digest(path),
                    sizes=[],
                    frames=set(),
                )
            job = jobs[key]
            if measure not in job["sizes"]:
                job["sizes"].append(measure)
            idx = job["sizes"].index(measure)
            positions = [[i, ep.local(s, i)] for i in selected]
            job["frames"].update(n for i, n in positions)
            film["intervals"].append(dict(shot=s.id, recipe=key, positions=positions, result_index=idx))
        need(
            sum(len(x["positions"]) for x in film["intervals"]) == len(frames),
            "Missing frames from the cut",
        )
        films.append(film)
    for job in jobs.values():
        job["frames"] = sorted(job["frames"])
    return list(jobs.values()), films


def _collect(jobs, films, results):
    index = {}
    for job, batch in zip(jobs, results, strict=True):
        need(
            batch["scene"] == job["sha256"]
            and batch["shot"] == job["shot"]
            and batch["recipe"] == job["recipe"],
            "Wrong projected scene",
        )
        half = batch["shutter"] * 0.5
        positions = [(n, t) for n in job["frames"] for t in ((-half, 0.0, half) if half else (0.0,))]
        need(
            positions == [(x["local"], x["offset"]) for x in batch["rows"]],
            "Incomplete shutter sampling",
        )
        batch["sizes"] = job["sizes"]
        frames = {}
        for r in batch["rows"]:
            need(r["vertices"] > 0 and len(r["results"]) == len(job["sizes"]), "Incomplete mesh sample")
            frames.setdefault(r["local"], []).append(r)
        index[job["recipe"]] = frames
    for film in films:
        for interval in film["intervals"]:
            candidates = []
            empty = []
            overlaps = set()
            for frame, n in interval["positions"]:
                for row in index[interval["recipe"]][n]:
                    result = row["results"][interval["result_index"]]
                    if result is None:
                        empty.append((frame, row["offset"]))
                        continue
                    candidates.append(dict(frame=frame, local=n, offset=row["offset"], **result))
                    if result["gap"] == 0:
                        overlaps.add(frame)
            interval["absent_samples"] = empty
            interval["closest"] = min(candidates, key=lambda c: c["gap"], default=None)
            interval["intersections"] = sorted(overlaps)
    return films


def survey(paths, label, match, *, siblings=False):
    jobs, films = _prepare(paths, label, match, siblings)
    with TemporaryDirectory() as d:
        job = Path(d) / "jobs.json"
        out = Path(d) / "result.json"
        write(job, jobs)
        subprocess.run(
            [
                executable("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "3",
                "--python-exit-code",
                "1",
                "-P",
                str(WORKER),
                "--",
                str(job),
                str(out),
            ],
            check=True,
            env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"),
        )
        results = read(out)
    need(_prepare(paths, label, match, siblings) == (jobs, films), "Inputs changed during projection")
    return dict(
        schema="pika-clearance-v1",
        match=match,
        siblings=siblings,
        label=label,
        geometry_sha256=digest(WORKER),
        movies=_collect(jobs, films, results),
        scenes=results,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movies", nargs="+", type=Path)
    p.add_argument("--text", required=True, help="Exact label from the episode")
    p.add_argument(
        "--match", required=True, help="Case-sensitive substring of Blender mesh object names"
    )
    p.add_argument(
        "--siblings", action="store_true", help="Also include mesh children with the same direct parent"
    )
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    try:
        need(
            args.out.suffix == ".json" and not args.out.exists() and not args.out.is_symlink(),
            "Choose a new JSON report",
        )
        result = survey(args.movies, args.text, args.match, siblings=args.siblings)
        write(args.out, result)
        for movie in result["movies"]:
            print(movie["episode"], movie["size"], movie["frames"], "label frames")
            for part in movie["intervals"]:
                hit = part["closest"]
                if hit:
                    print(
                        part["shot"],
                        "closest frame",
                        hit["frame"],
                        "gap in pixels",
                        hit["gap"],
                        "overlaps",
                        len(part["intersections"]),
                    )
                else:
                    print(part["shot"], "outside camera depth range")
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
