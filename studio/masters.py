"""Assemble a checked master, matching overlay exports and the editor's review files."""

import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from . import caption_parity, evidence, finish, holds, provenance, retention, titles, typeproof, verify
from .project import ROOT, Episode, digest, fingerprint, need, read, write
from .renderer import sequence

SCHEMA = "pika-masters-v1"
STEM = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,70}\Z")
SUFFIX = {"captioned": "", "graphics-only": "-graphics", "clean": "-clean"}


def _plan(ep, label, scale, native, crf, clean):
    need(STEM.fullmatch(label), "Use a short filename with letters, digits, hyphens or underscores")
    need(type(scale) is int and scale in (100, 200), "Render sources at 100 or 200 percent")
    need(type(crf) is int and 0 <= crf <= 40, "Invalid CRF")
    need(type(native) is bool and (not native or scale == 200), "Use native for double resolution")
    need(type(clean) is bool, "Check the clean switch")
    audio = provenance.audio_input(ep)
    current = {
        mode: provenance.cut_inputs(ep, ep.shots, mode, scale, None, native, crf, audio)
        for mode in SUFFIX
        if clean or mode != "clean"
    }
    paths = sequence(ep, scale)
    approvals = provenance.check_stages(current["captioned"], paths)
    need(
        len(approvals) == ep.total and None not in approvals,
        "Review and approve all source frames first",
    )
    index = evidence.build(ep)
    plan = dict(
        schema=SCHEMA,
        stem=label,
        inputs={k: fingerprint(v) for k, v in current.items()},
        frames=fingerprint(approvals),
        evidence=fingerprint(index),
    )
    timing = holds.report(ep)
    if timing is not None:
        plan["holds"] = fingerprint(timing)
    return plan


def _folder(ep, stem):
    base = ep.path("masters")
    need(
        base.resolve() == base and not ep.build_root.is_relative_to(ROOT / "episodes"),
        "Keep the export outside the source tree and use a direct path",
    )
    return base / stem


def _ready(path, expected):
    """Only accept ordinary files. Readbacks include every byte sent to the editor."""
    files = {}
    for p in sorted(path.iterdir()):
        need(
            p.name in expected and p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1,
            f"Check unexpected or linked item {p.name}",
        )
        files[p.name] = digest(p)
    need(set(files) == set(expected), "Incomplete master set")
    return files


def _srt(ep):
    return "".join(
        f"{i}\n{titles.timestamp(c.start, ep.fps)} --> {titles.timestamp(c.end, ep.fps)}\n{c.text}\n\n"
        for i, c in enumerate(titles.load(ep), 1)
    )


def _movies(folder, plan):
    return {mode: folder / (plan["stem"] + SUFFIX[mode] + ".mp4") for mode in plan["inputs"]}


def _finished(ep, file, mode, plan, native):
    """Perform full verification, including for an interrupted set that we reopen."""
    receipt = file.with_suffix(".cut.json")
    need(receipt.is_file() and file.is_file(), "Movie and its cut receipt must both be present")
    record = read(receipt)
    need(
        fingerprint(record["inputs"]) == plan["inputs"][mode]
        and fingerprint(record["source_frames"]) == plan["frames"],
        "Different master settings or source frames",
    )
    with redirect_stdout(StringIO()):
        report = verify.verify(ep, file, uhd=native, release=mode, check_frames=True)
    need(
        report["delivery_verified"] is True and report["frames_rechecked"] is True,
        "Missing release check",
    )
    return {
        file.name: report["sha256"],
        receipt.name: report["cut_receipt_sha256"],
        file.with_suffix(".checks.json").name: digest(file.with_suffix(".checks.json")),
    }


def _review(ep, stage, plan, movies):
    print("Comparing every caption with the graphics-only pass", flush=True)
    a, b = movies["captioned"], movies["graphics-only"]
    parity = caption_parity.check(ep, a, b, require_receipts=True)
    need(
        parity["status"] == "pass",
        f"Inspect the caption comparison. Failures {parity['failure_frames'][:10]}. Reviews {parity['review_frames'][:10]}",
    )
    name = plan["stem"]
    write(stage / (name + "-parity.json"), parity)
    print("Building phone proofs and audience map", flush=True)
    typeproof.report(
        ep, a, stage / (name + "-type.html"), width=min(270, ep.width), require_receipts=True
    )
    retention.export(a, stage / (name + "-retention.html"))
    index = evidence.build(ep)
    need(fingerprint(index) == plan["evidence"], "Source index changed during export")
    (stage / (name + "-sources.md")).write_text(evidence.markdown(index), encoding="utf8")
    write(stage / (name + "-sources.json"), index)
    (stage / (name + ".srt")).write_bytes(_srt(ep).encode())
    names = {
        name + s
        for s in (
            ".srt",
            "-sources.json",
            "-sources.md",
            "-parity.json",
            "-type.html",
            "-retention.html",
        )
    }

    if "holds" in plan:
        timing = holds.report(ep)
        need(fingerprint(timing) == plan["holds"], "Speech timing changed during export")
        report = name + "-holds.json"
        write(stage / report, timing)
        names.add(report)
    return names


def _review_copy(plan, stage, proofs, wanted, proof_hashes):
    """Prepare the download before moving anything into the handoff folder."""
    from .archive import publish

    texts = {name: stage / name for name in wanted if not name.endswith(".mp4")}
    texts.update({name: proofs / name for name in proof_hashes})
    hashes = {**wanted, **proof_hashes}
    files = {name: f.read_bytes() for name, f in texts.items()}
    need(
        all(sha256(data).hexdigest() == hashes[name] for name, data in files.items()),
        "Check changed reporting files",
    )
    titles = sorted(n for n in wanted if n.endswith(".mp4"))
    files["MOVIES.sha256"] = "".join(f"{wanted[n]}  {n}\n" for n in titles).encode("ascii")
    files["README.md"] = (
        "# Review files for " + plan["stem"] + "\n\n"
        "Download the movies separately and put them beside their matching receipts. "
        "In this directory verify reports with `sha256sum -c SHA256SUMS` "
        "and movies with `sha256sum -c MOVIES.sha256`. "
        "Use `shasum -a 256 -c` on macOS.\n\n"
        "Open the sources file to trace each spoken assertion. The type page contains crops "
        "from the captioned movie. The retention page includes no viewing figures. "
        "It can accept a report for the exact captioned export. "
        "Use the SRT with the graphics version to avoid duplicate captions.\n\n"
        "Technical checks leave sourcing, visual accuracy, delivery rights and final listening "
        "to editorial review.\n"
    ).encode("utf8")
    name = plan["stem"] + "-review.zip"
    return publish(proofs / name, files)


def build(ep, stem, *, scale=100, native=False, crf=16, clean=False, resume=False):
    """Keep unfinished movies separate. No completed directory is ever replaced."""
    plan = _plan(ep, stem, scale, native, crf, clean)
    target = _folder(ep, stem)
    stage = target.with_name("." + stem + ".working")
    need(not target.exists() and not target.is_symlink(), "Choose an unused master name")
    plan_file = stage / "plan.json"
    movies = _movies(stage, plan)
    artifacts = {
        f.with_suffix(ext).name for f in movies.values() for ext in (".mp4", ".cut.json", ".checks.json")
    }
    if resume:
        need(stage.is_dir() and not stage.is_symlink(), "No direct working directory to resume")
        for p in stage.iterdir():
            need(
                (p.name in artifacts or p == plan_file)
                and p.is_file()
                and not p.is_symlink()
                and p.stat().st_nlink == 1,
                f"Inspect leftover {p.name}",
            )
        need(read(plan_file) == plan, "Settings or inputs changed. Start with a fresh name")
    else:
        stage.mkdir(parents=True)
        write(plan_file, plan)
    wanted = {plan_file.name: digest(plan_file)}
    for mode, file in movies.items():
        if (
            file.exists()
            or file.with_suffix(".cut.json").exists()
            or file.with_suffix(".checks.json").exists()
        ):
            need(resume, "Unexpected previous movie")
            print(f"Rechecking {file.name}", flush=True)
        else:
            print(f"Assembling {file.name}", flush=True)
            finish.cut(
                ep,
                ep.shots,
                scale,
                None,
                output=file,
                clean=mode == "clean",
                crf=crf,
                graphics_only=mode == "graphics-only",
                native=native,
            )
        wanted.update(_finished(ep, file, mode, plan, native))
    with TemporaryDirectory(dir=stage.parent, prefix=".review-") as d:
        proofs = Path(d)
        names = _review(ep, proofs, plan, movies)
        proof_hashes = _ready(proofs, names)
        need(plan == _plan(ep, stem, scale, native, crf, clean), "Inputs changed during assembly")
        need(_ready(stage, wanted) == wanted and read(plan_file) == plan, "A verified file changed")
        copy = _review_copy(plan, stage, proofs, wanted, proof_hashes)
        names.add(copy.name)
        proof_hashes[copy.name] = digest(copy)
        for filename in names:
            (proofs / filename).rename(stage / filename)
        wanted.update(proof_hashes)
    need(_ready(stage, wanted) == wanted, "Mismatched handoff")
    with (stage / "SHA256SUMS").open("x", encoding="ascii", newline="\n") as f:
        f.writelines(f"{sha}  {name}\n" for name, sha in sorted(wanted.items()))
    need(not target.exists() and not target.is_symlink(), "Destination changed during assembly")
    stage.rename(target)
    return target


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "name", help="New directory name and filename stem under the episode's masters folder"
    )
    p.add_argument("--episode", required=True)
    p.add_argument("--variant")
    p.add_argument("--scale", type=int, choices=(100, 200), default=100, help="Source render scale")
    p.add_argument(
        "--native", action="store_true", help="Keep double dimensions from a 200 percent render"
    )
    p.add_argument("--crf", type=int, default=16)
    p.add_argument(
        "--clean", action="store_true", help="Also encode a clean plate with the same soundtrack"
    )
    p.add_argument(
        "--resume", action="store_true", help="Validate the matching unfinished set before reuse"
    )
    a = p.parse_args(argv)
    try:
        print(
            build(
                Episode(a.episode, a.variant),
                a.name,
                scale=a.scale,
                native=a.native,
                crf=a.crf,
                clean=a.clean,
                resume=a.resume,
            )
        )
    except (
        OSError,
        KeyError,
        ValueError,
        IndexError,
        TypeError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
