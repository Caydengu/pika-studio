"""Receipts for a local conform. These fingerprints detect drift, not authorship."""

from json import JSONDecodeError
from pathlib import Path
import re

from . import titles, look, frame_manifest
from .style import role_hashes
from .graphics import track
from .project import ROOT, digest, fingerprint, need, read, write
from .renderer import recipe, sequence
from .sound import checked_master


# (burned captions, editorial graphics)
LAYERS = {
    "captioned": (True, True),
    "clean": (False, False),
    "graphics-only": (False, True),
    "captions-only": (True, False),
}
RELEASES = ("captioned", "clean", "graphics-only")
SCHEMA = "pika-cut-v1"


def default_movie(ep, shots, mode, scale, samples, native, crf, audio):
    """Reserve the three short delivery names for the default, complete house cuts."""
    parts = [ep.name]
    if ep.variant:
        parts.append("edit-" + fingerprint(ep.variant)[:12])
    if shots != ep.shots:
        parts.append(f"frames-{shots[0].start}-{shots[-1].end}")
    if mode != "captioned":
        parts.append(mode)
    if scale != 100:
        parts.append(f"{scale}pct")
    if samples is not None:
        parts.append(f"{samples}spp")
    if native:
        parts.append("native")
    if crf != 16:
        parts.append(f"crf{crf}")
    if audio["kind"] == "silent":
        parts.append("silent")
    elif audio["kind"] == "external":
        parts.append("external-" + audio["sha256"][:12])
    return ep.path("-".join(parts) + ".mp4")


def audio_input(ep, silent=False, external=None):
    if silent:
        return {"kind": "silent"}
    try:
        path = checked_master(ep, external)
    except (JSONDecodeError, AttributeError) as exc:
        raise ValueError("Malformed master receipt. Run mix again") from exc
    if external is not None:
        return dict(kind="external", sha256=digest(path))
    return dict(kind="house", sha256=digest(path), receipt_sha256=digest(path.with_suffix(".json")))


def cut_inputs(ep, shots, mode, scale, samples, native, crf, audio):
    captions, graphics = LAYERS[mode]
    engine = ["finish.py", "look.py", "provenance.py", "project.py", "renderer.py", "frame_manifest.py"]
    if any(shot.kind == "archive" for shot in shots):
        engine.append("records.py")
        need(read(ep.claims_path) == ep.sources, "Reload the archive record before using this source")
        need(
            ep.data.get("context_rules", {}).get("archive"),
            "Add an archive context rule and a matching label",
        )
    if captions or graphics:
        engine.extend(["titles.py", "graphics.py", "style.py"])
    if captions:
        engine.append("cuecheck.py")
    source = {}
    if ep.parent:
        path = ep.parent.home / "episode.json"
        need(
            read(path) == ep.parent.data
            and read(ep.home / "episode.json") == ep.data
            and read(ep.claims_path) == ep.sources,
            "Reload the edit and its source",
        )
        source = dict(source_episode=ep.parent.name, source_episode_file_sha256=digest(path))
    timeline = []
    for shot in shots:
        spec = recipe(ep, shot, scale, samples)
        timeline.append(
            dict(
                id=shot.id,
                start=shot.start,
                end=shot.end,
                samples=spec["samples"],
                recipe_sha256=fingerprint(spec),
            )
        )
        if ep.parent:
            _, offset = ep.take(shot)
            timeline[-1].update(source_in=offset, source_out=offset + shot.count)
    return dict(
        **source,
        episode=ep.name,
        variant=ep.variant,
        title=ep.data["title"],
        edit_sha256=fingerprint(ep.data),
        claims_sha256=digest(ep.claims_path),
        style=role_hashes(captions, graphics),
        plate_look=look.for_timeline(ep),
        episode_file_sha256=digest(ep.home / "episode.json"),
        fps=ep.fps,
        sample_rate=ep.sr,
        frames=ep.total,
        mode=mode,
        captions=captions,
        graphics=graphics,
        captions_sha256=digest(ep.home / "edit/captions.json") if captions else None,
        font_sha256=digest(titles.FACE) if captions or graphics else None,
        engine={name: digest(ROOT / "studio" / name) for name in engine},
        scale=scale,
        samples_override=samples,
        shots=timeline,
        native=native,
        size=list(ep.size(scale if native else min(scale, 100))),
        crf=crf,
        audio=audio,
    )


def check_stages(inputs, paths):
    """Check cache addresses and any stored recipe against the full recipe hashes."""
    approved = []
    start = inputs["shots"][0]["start"]
    for saved in inputs["shots"]:
        stage = paths[saved["start"] - start].parent
        need(stage.name == saved["recipe_sha256"][:16], "Shot inputs changed during cache lookup")
        recipe_file = stage / "recipe.json"
        rows = frame_manifest.load(stage, saved["recipe_sha256"])
        if rows or recipe_file.exists():
            spec = read(recipe_file) if recipe_file.is_file() else None
            need(
                spec is not None and fingerprint(spec) == saved["recipe_sha256"],
                f"Render recipe mismatch for {saved['id']}. Rerender this shot",
            )

        projected = bool(spec["shot"]["locators"]) if rows else False
        offset = saved.get("source_in", 0)
        for i in range(saved["end"] - saved["start"]):
            n = offset + i + 1
            path = paths[saved["start"] - start + i]
            need(path == stage / f"{n:04d}.png", "Source frame number mismatch")
            row = rows.get(str(n))
            if row is not None:
                need(
                    isinstance(row, list)
                    and len(row) == 3
                    and _sha(row[0])
                    and (_sha(row[1]) if projected else row[1] is None)
                    and row[2] in {"approved", "rendered"},
                    "Invalid source frame entry",
                )
                if row[1] is not None:
                    need(
                        digest(path.with_suffix(".projection.json")) == row[1],
                        f"Projected graphics sidecar changed at {path}",
                    )
            approved.append(row)
    return approved


def projection_hash(marks):
    """Hash the exact ordered screen coordinates and animation supplied to stroke()."""
    return fingerprint(
        [[n, uv.tolist(), amount, opacity] for n, (uv, amount, opacity) in sorted(marks.items())]
    )


def publish(movie, tmp, inputs, png_hashes, marks, approved=None):
    record = dict(
        schema=SCHEMA,
        inputs=inputs,
        png_sha256=png_hashes,
        source_frames=approved,
        projections_sha256=projection_hash(marks) if inputs["graphics"] else None,
        movie_sha256=digest(tmp),
    )
    record["receipt_sha256"] = fingerprint(record)
    # A crash between replacements must leave no apparent success for the new movie.
    movie.with_suffix(".checks.json").unlink(missing_ok=True)
    movie.with_suffix(".cut.json").unlink(missing_ok=True)
    tmp.replace(movie)
    write(movie.with_suffix(".cut.json"), record)


def _sha(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def check_release(ep, movie, mode, expected_size, check_frames=False):
    """Check the receipt against this checkout. Reopen the render cache only on request."""
    movie = Path(movie)
    path = movie.with_suffix(".cut.json")
    need(mode in RELEASES, f"Choose a release from {', '.join(RELEASES)}")
    need(path.is_file(), f"Missing cut receipt {path}. Assemble the release again")
    try:
        record = read(path)
        need(record["schema"] == SCHEMA, "Unknown cut receipt version. Assemble again")
        need(record.pop("receipt_sha256") == fingerprint(record), "Cut receipt checksum mismatch")
        data = record["inputs"]
        need(data["mode"] == mode, f"Expected {mode} cut, found {data['mode']}")
        need(data["audio"]["kind"] == "house", "Release requires the current house mix")
        scale, samples, native, crf = (data[k] for k in ("scale", "samples_override", "native", "crf"))
        need(type(scale) is int and 100 <= scale <= 200, "Release needs at least 100% source renders")
        need(samples is None or type(samples) is int and samples > 0, "Invalid sample override")
        need(type(native) is bool and type(crf) is int and 0 <= crf <= 40, "Invalid encoder settings")
        need(data["size"] == list(expected_size), "Wrong release dimensions. Check --uhd")
        need(
            [s["id"] for s in data["shots"]] == [s.id for s in ep.shots],
            "Release requires the full timeline in order",
        )
        for shot, saved in zip(ep.shots, data["shots"], strict=True):
            need(
                type(saved["samples"]) is int and saved["samples"] >= shot.samples,
                f"{shot.id} is below its {shot.samples} sample budget",
            )
        hashes = record["png_sha256"]
        need(
            isinstance(hashes, list) and len(hashes) == ep.total and all(map(_sha, hashes)),
            "Incomplete frame hashes in cut receipt",
        )
        approved = record.get("source_frames")
        projected_frames = (bool(shot.locators) for shot in ep.shots for _ in range(shot.count))
        need(
            isinstance(approved, list)
            and len(approved) == len(hashes)
            and all(
                isinstance(row, list)
                and len(row) == 3
                and row[0] == png
                and (_sha(row[1]) if has_points else row[1] is None)
                and row[2] in {"approved", "rendered"}
                for row, png, has_points in zip(approved, hashes, projected_frames, strict=True)
            ),
            "Unapproved source frames. Review parent stages with studio.frame_manifest --approve-existing and recut",
        )
        projected = record["projections_sha256"]
        need(_sha(projected) if LAYERS[mode][1] else projected is None, "Invalid projection receipt")
        need(record["movie_sha256"] == digest(movie), "Movie bytes differ from the cut receipt")
    except (JSONDecodeError, KeyError, AttributeError, TypeError, IndexError) as exc:
        raise ValueError(f"Malformed cut receipt {path}. Assemble the release again") from exc

    current = cut_inputs(ep, ep.shots, mode, scale, samples, native, crf, audio_input(ep))
    for key, value in current.items():
        need(
            key in data and fingerprint(data[key]) == fingerprint(value),
            f"Cut input changed ({key}). Assemble the release again",
        )
    if current["captions"]:
        titles.load(ep)
    if check_frames:
        paths = sequence(ep, scale, samples)
        for n, (file, saved) in enumerate(zip(paths, hashes, strict=True)):
            need(digest(file) == saved, f"Source PNG changed at frame {n}")
        need(check_stages(current, paths) == approved, "Source frame manifest changed")
        if current["graphics"]:
            need(
                projection_hash(track(ep, ep.shots, paths)) == projected,
                "Projected graphics changed since assembly",
            )
    return record["movie_sha256"]
