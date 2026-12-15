"""Revise the Habakkuk print set or the three exterior views of a camera recording."""

import argparse
import os
from pathlib import Path
import shutil
import tempfile
from . import angles
from .project import ROOT, digest, executable, fingerprint, need, read, write
from .renderer import run_blender

WORKER = Path(__file__).with_name("surface_blender.py")
ART = ROOT / "episodes/habakkuk/art/shore.py"
EXTERIOR = ("waterline", "wash", "at_sea")


def writers():
    return {p.name: digest(p) for p in (WORKER, ART)}


def _run(source, dest, temp, mode, kind, original, links):
    path = temp / "request.json"
    out = temp / (mode + ".json")
    write(
        path,
        dict(
            source=str(source),
            destination=str(dest),
            report=str(out),
            mode=mode,
            type=kind,
            original=original,
            writers=links,
        ),
    )
    cmd = [
        executable("blender"),
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        "5",
        "--python-exit-code",
        "11",
        "-P",
        str(WORKER),
        "--",
        str(path),
    ]
    run_blender(cmd, dict(os.environ), temp / (mode + ".log"), [])
    return read(out)


def evidence(files, receipt):
    """Identify the pair consisting of a saved scene and the report embedded in it."""
    return fingerprint(dict(scene_sha256=files["Views.blend"], receipt=receipt))


def inspect_blend(source, variant):
    """Reopen the actual scene without running embedded code and measure the material field."""
    check_revision(variant)
    path = Path(source) / "Views.blend"
    rev = variant["revision"]
    wanted = rev["receipt"]
    with tempfile.TemporaryDirectory(prefix="pika-shore-check-") as d:
        actual = _run(path, path, Path(d), "verify", "motion", wanted["source"], writers())
    need(
        actual == wanted and digest(path) == variant["files"]["Views.blend"],
        "Exterior file and saved material data differ",
    )


def check_revision(variant):
    """Reconstruct the base manifest from an exterior archive and its declared edit."""
    if "revision" not in variant:
        return
    ref = variant["revision"]
    need(
        isinstance(ref, dict) and set(ref) == {"parent", "receipt", "cameras", "evidence_sha256"},
        "Missing surface revision",
    )
    receipt = ref["receipt"]
    need(
        isinstance(receipt, dict)
        and set(receipt) == {"record", "ice", "source", "writers"}
        and isinstance(receipt["record"], dict),
        "Check the exterior revision receipt",
    )
    field = receipt["record"]

    def valid(value):
        return (
            isinstance(value, str) and len(value) == 64 and all(v in "0123456789abcdef" for v in value)
        )

    need(
        valid(receipt["ice"])
        and valid(receipt["source"])
        and valid(field.get("field_sha256"))
        and type(field.get("points")) is int
        and type(field.get("exposed")) is int
        and 0 < field["exposed"] < field["points"],
        "Check the ice field",
    )
    need(
        ref["evidence_sha256"] == evidence(variant["files"], receipt), "Exterior file and receipt differ"
    )
    base = {k: v for k, v in variant.items() if k != "revision"}
    base["files"] = {**base["files"], "Views.blend": receipt["source"]}
    check_parent(base, variant)


def check_parent(primary, variant):
    """The only differences allowed in a secondary unit are the scene and its declared finish."""
    variant_id = variant.get("revision", {})
    need(
        isinstance(variant_id, dict)
        and variant_id.get("parent") == fingerprint(primary)
        and "revision" not in primary
        and primary["plan"]["preset"] == "wet_deck"
        and variant_id.get("cameras") == list(EXTERIOR)
        and set(EXTERIOR) <= {item["id"] for item in primary["plan"]["angles"]},
        "Use the original camera unit and its matched exterior revision",
    )
    need(
        isinstance(variant_id.get("receipt"), dict)
        and variant_id["receipt"].get("source") == primary["files"]["Views.blend"]
        and variant_id["receipt"].get("writers") == writers(),
        "Check exterior sources",
    )
    need(
        {k: v for k, v in variant.items() if k not in ("revision", "files")}
        == {k: v for k, v in primary.items() if k != "files"},
        "Recording, writers or lenses changed",
    )

    def cached(unit):
        return {k: v for k, v in unit["files"].items() if k != "Views.blend"}

    need(
        cached(primary) == cached(variant)
        and primary["files"]["Views.blend"] != variant["files"]["Views.blend"],
        "Keep the same cache and revise the scene",
    )
    return frozenset(EXTERIOR)


def _copy(src, output):
    shutil.copytree(src, output, copy_function=shutil.copy2)


def prepare(source, dest):
    source, dest = angles._direct(source), angles._direct(dest)
    need(
        not dest.exists() and not dest.is_relative_to(source), "Choose an unused path outside the source"
    )
    still = source.is_file()
    if still:
        need(source.suffix == dest.suffix == ".blend", "Choose two .blend paths")
        original = source
    else:
        stock = angles.verify(source)
        need(
            "revision" not in stock
            and stock["plan"]["preset"] == "wet_deck"
            and stock.get("writers") == angles.writers(stock["plan"]),
            "Use a current wet deck recording",
        )
        original = source / "Views.blend"
    sha = digest(original)
    links = writers()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="surfacing-") as folder:
        home = Path(folder)
        unit = home / "unit"
        output = home / "Still.blend" if still else unit / "Views.blend"
        if not still:
            _copy(source / "cache", unit / "cache")
        kind = "print" if still else "motion"
        info = _run(original, output, home, "prepare", kind, sha, links)
        need(
            _run(original, output, home, "verify", kind, sha, links) == info, "Blender inspection failed"
        )
        if not still:
            revision = dict(parent=fingerprint(stock), cameras=list(EXTERIOR), receipt=info)
            data = dict(stock, revision=revision, files=angles._files(unit))
            revision["evidence_sha256"] = evidence(data["files"], info)
            check_parent(stock, data)
            check_revision(data)
            write(unit / "manifest.json", data)
            need(
                angles.verify(unit) == data and angles.source_data(source) == stock,
                "Changed camera package",
            )
        need(
            digest(original) == sha
            and writers() == links
            and not dest.exists()
            and not dest.is_symlink(),
            "Changed input or output",
        )
        if still:
            os.link(output, dest)
        else:
            unit.rename(dest)
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    try:
        print(prepare(a.source, a.output))
    except (KeyError, OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
